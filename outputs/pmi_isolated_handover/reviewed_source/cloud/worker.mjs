import { extendedRoute } from "./workflow.mjs";
const MAX_BODY = 32768;
const ID = /^[a-z0-9][a-z0-9-]{0,62}$/;
const SHA = /^[a-f0-9]{64}$/;
const roles = new Set(["project_manager", "client", "professional"]);

class Problem extends Error {
  constructor(status, code) { super(code); this.status = status; }
}

const deny = (status, code) => { throw new Problem(status, code); };
const response = (body, status = 200) =>
  Response.json(body, { status, headers: { "cache-control": "no-store" } });
const sql = (env, statement, ...params) => env.DB.prepare(statement).bind(...params);

async function json(request) {
  if (!request.headers.get("content-type")?.startsWith("application/json")) {
    deny(415, "expected_json");
  }
  const reader = request.body?.getReader();
  if (!reader) deny(400, "invalid_body");
  const chunks = [];
  let size = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > MAX_BODY) {
        await reader.cancel();
        deny(413, "body_too_large");
      }
      chunks.push(value);
    }
  } finally { reader.releaseLock(); }
  try {
    const data = JSON.parse(await new Blob(chunks).text());
    if (!data || typeof data !== "object" || Array.isArray(data)) deny(400, "invalid_json");
    return data;
  } catch { deny(400, "invalid_json"); }
}

async function hash(data) {
  return Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", data)),
                    byte => byte.toString(16).padStart(2, "0")).join("");
}

function newId() { return crypto.randomUUID(); }
function assertText(input, limit) {
  if (typeof input !== "string" || !input.trim() || input.length > limit) deny(422, "invalid_text");
  return input.trim();
}
function requireRole(member, ...allowed) {
  if (!allowed.includes(member.role)) deny(403, "role_denied");
}

async function projectRoute(request, env, actor, path) {
  if (path.length === 2 && request.method === "POST") {
    if (actor.registrar !== true) deny(403, "registration_denied");
    const { name } = await json(request);
    const id = newId(), created = new Date().toISOString();
    await env.DB.batch([
      sql(env, "INSERT INTO project VALUES (?,?,?,?)", id, assertText(name,128), actor.subject, created),
      sql(env, "INSERT INTO membership VALUES (?,?,?)", id, actor.subject, "project_manager"),
    ]);
    return response({ project_id: id }, 201);
  }
  const [, , id, route, recordId, action] = path;
  if (!ID.test(id ?? "")) deny(404, "not_found");
  const member = await sql(env,"SELECT role FROM membership WHERE project_id=? AND subject=?",id,actor.subject).first();
  if (!member) deny(404, "not_found");
  if (["requests","raci","lifecycle","uploads","jobs"].includes(route)) {
    const extended = await extendedRoute(request, env, actor, path, id, member,
        { deny, response, sql, json, hash, newId, assertText, requireRole, ID, SHA });
    if (extended) return extended;
    deny(404,"not_found");
  }
  if (path.length === 3 && request.method === "GET") {
    const row = await sql(env,"SELECT id,name,created_utc FROM project WHERE id=?",id).first();
    return response({ ...row, role: member.role });
  }
  if (route === "members" && path.length === 4 && request.method === "POST") {
    requireRole(member, "project_manager");
    const { subject, role } = await json(request);
    if (typeof subject !== "string" || !ID.test(subject) || !roles.has(role)) deny(422, "invalid_member");
    const inserted = await sql(env,"INSERT INTO membership VALUES (?,?,?) ON CONFLICT DO NOTHING",id,subject,role).run();
    if (!inserted.meta.changes) deny(409, "membership_exists");
    return response({ subject, role }, 201);
  }
  if (route === "revisions") {
    if (path.length === 4 && request.method === "GET") {
      const rows = await sql(env,"SELECT id,parent_id,stage,source_sha256,byte_count,actor,created_utc FROM revision WHERE project_id=? ORDER BY created_utc,id",id).all();
      return response(rows.results);
    }
    if (path.length === 6 && action === "bytes" && request.method === "GET") {
      const row = await sql(env,"SELECT source_sha256,object_key FROM revision WHERE id=? AND project_id=?",recordId,id).first();
      if (!row) deny(404,"not_found");
      const object = await env.IFC.get(row.object_key);
      if (!object) deny(503,"revision_payload_unavailable");
      const bytes=await object.arrayBuffer();
      if (await hash(bytes) !== row.source_sha256) deny(503,"revision_payload_mismatch");
      return new Response(bytes,{headers:{"content-type":"application/octet-stream","cache-control":"private, no-store"}});
    }
  }
  if (route === "decisions" && path.length === 4) {
    if (request.method === "POST") {
      const data = await json(request);
      if (data.kind === "request_changes") requireRole(member,"client");
      else if (["approve_scope","decline_scope"].includes(data.kind)) requireRole(member,"project_manager");
      else deny(422,"invalid_decision");
      if (typeof data.revision_id !== "string" || !ID.test(data.revision_id)) deny(422,"invalid_revision");
      if (!await sql(env,"SELECT id FROM revision WHERE project_id=? AND id=?",id,data.revision_id).first()) {
        deny(404,"not_found");
      }
      const decision = newId(), at = new Date().toISOString();
      await sql(env,"INSERT INTO decision VALUES (?,?,?,?,?,?,?)",id,decision,data.revision_id,
                data.kind,assertText(data.rationale,1024),actor.subject,at).run();
      return response({ decision_id:decision,revision_id:data.revision_id,kind:data.kind },201);
    }
    if (request.method === "GET") {
      const rows = await sql(env,"SELECT * FROM decision WHERE project_id=? ORDER BY created_utc,id",id).all();
      return response(rows.results);
    }
  }
  deny(404, "not_found");
}

export async function handleRequest(request, env, authenticate) {
  try {
    const actor = await authenticate(request);
    if (!actor || typeof actor.subject !== "string" || !ID.test(actor.subject)) deny(401, "identity_required");
    const path = new URL(request.url).pathname.split("/").filter(Boolean);
    if (path[0] !== "v1" || path[1] !== "projects") deny(404, "not_found");
    return await projectRoute(request,env,actor,path);
  } catch (error) {
    if (error instanceof Problem) return response({ error:error.message },error.status);
    return response({ error:"storage_operation_failed" },503);
  }
}

// The entry point refuses every request until an approved identity binding is integrated.
// Proof tests inject authenticated synthetic principals directly, without a listener.
export default { fetch(request, env) { return handleRequest(request,env,async () => null); } };
