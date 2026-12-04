import { syntheticIfc } from "./synthetic_ifc.mjs";

const encoderBytes=text=>new TextEncoder().encode(text);

export async function extendedRoute(request, env, actor, path, id, member, h) {
  const { deny, response, sql, json, hash, newId, assertText, requireRole, ID, SHA } = h;
  const [, , , route, recordId, action] = path;
  const get = (statement,...args) => sql(env,statement,id,...args).first();
  const run = (statement,...args) => sql(env,statement,id,...args).run();
  const all = async (statement,...args) => response((await sql(env,statement,id,...args).all()).results);
  const post = request.method === "POST";
  const read = request.method === "GET";
  const time = () => new Date().toISOString();
  const manager = () => requireRole(member,"project_manager");
  const invalid = (value) => typeof value !== "string" || !ID.test(value);
  const digestMissing = (value) => typeof value !== "string" || !SHA.test(value);
  const lifecycleStage = (value) => Number.isInteger(value) && value >= 0 && value <= 7;
  const roles = (statement,subject) => get(statement,subject);

  if (route === "requests") {
    if (path.length === 4 && read) {
      if (member.role === "project_manager") return all("SELECT * FROM change_request WHERE project_id=? ORDER BY created_utc,id");
      if (member.role === "client") return all("SELECT * FROM change_request WHERE project_id=? AND actor=? ORDER BY created_utc,id",actor.subject);
      return all("SELECT r.* FROM change_request r JOIN assignment a ON a.project_id=r.project_id AND a.request_id=r.id WHERE r.project_id=? AND a.subject=?",actor.subject);
    }
    if (path.length === 4 && post) {
      requireRole(member,"client");
      const d = await json(request);
      if (invalid(d.revision_id) || !await get("SELECT id FROM revision WHERE project_id=? AND id=?",d.revision_id)) deny(404,"revision_missing");
      const rid = newId();
      await run("INSERT INTO change_request VALUES (?,?,?,?,?,'pending',?)",rid,d.revision_id,actor.subject,assertText(d.rationale,1024),time());
      return response({request_id:rid,status:"pending"},201);
    }
    if (path.length === 6 && action === "decision" && post) {
      manager();
      if (invalid(recordId) || !await get("SELECT id FROM change_request WHERE project_id=? AND id=?",recordId)) deny(404,"request_missing");
      const d = await json(request), did = newId();
      if (!["authorize","decline"].includes(d.decision)) deny(422,"invalid_decision");
      const nextState = d.decision === "authorize" ? "authorized" : "declined";
      const outcome = await env.DB.batch([
        sql(env,"INSERT INTO request_decision SELECT project_id,id,?,?,?,?,? FROM change_request WHERE project_id=? AND id=? AND status='pending'",
            did,d.decision,assertText(d.rationale,1024),actor.subject,time(),id,recordId),
        sql(env,"UPDATE change_request SET status=? WHERE project_id=? AND id=? AND EXISTS (SELECT 1 FROM request_decision WHERE project_id=? AND request_id=? AND id=?)",
            nextState,id,recordId,id,recordId,did),
      ]);
      if (!outcome[0].meta.changes) deny(409,"decision_already_recorded");
      return response({decision_id:did,request_id:recordId,status:nextState,engineering_approval:false},201);
    }
    if (path.length === 6 && action === "decisions" && read) {
      if (member.role === "client" && !await get("SELECT id FROM change_request WHERE project_id=? AND id=? AND actor=?",recordId,actor.subject)) deny(404,"request_missing");
      if (member.role === "professional" && !await get("SELECT request_id FROM assignment WHERE project_id=? AND request_id=? AND subject=?",recordId,actor.subject)) deny(404,"request_missing");
      return all("SELECT * FROM request_decision WHERE project_id=? AND request_id=?",recordId);
    }
    if (path.length === 6 && action === "assignment" && post) {
      manager();
      const d = await json(request);
      if (invalid(d.subject)) deny(422,"invalid_assignee");
      const written = await sql(env,"INSERT INTO assignment SELECT r.project_id,r.id,m.subject,?,? FROM change_request r JOIN membership m ON r.project_id=m.project_id AND m.subject=? AND m.role='professional' WHERE r.project_id=? AND r.id=? AND r.status='authorized' ON CONFLICT DO NOTHING",
                              actor.subject,time(),d.subject,id,recordId).run();
      if (!written.meta.changes) deny(409,"assignment_not_available");
      return response({request_id:recordId,subject:d.subject},201);
    }
  }

  if (route === "raci" && path.length === 4) {
    if (read) return all("SELECT * FROM raci WHERE project_id=? ORDER BY stage,subject,responsibility");
    if (post) {
      manager();
      const d = await json(request);
      if (!lifecycleStage(d.stage) || invalid(d.subject) || !["R","A","C","I"].includes(d.responsibility) ||
          !await roles("SELECT subject FROM membership WHERE project_id=? AND subject=?",d.subject)) deny(422,"invalid_raci");
      const out = await run("INSERT INTO raci VALUES (?,?,?,?,?) ON CONFLICT DO NOTHING",d.stage,d.subject,d.responsibility,actor.subject);
      if (!out.meta.changes) deny(409,"raci_exists");
      return response({stage:d.stage,subject:d.subject,responsibility:d.responsibility},201);
    }
  }

  if (route === "lifecycle" && path.length === 4) {
    if (read) return all("SELECT * FROM lifecycle_event WHERE project_id=? ORDER BY at_utc,id");
    if (post) {
      manager();
      const d = await json(request);
      function dateOk(v) {
        if (v === null) return true;
        if (typeof v !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(v)) return false;
        const t = new Date(v);
        return !Number.isNaN(t.valueOf()) && t.toISOString().slice(0,10) === v;
      }
      if (!lifecycleStage(d.stage) || !["not_started","in_progress","completed","on_hold"].includes(d.status) ||
          !dateOk(d.target_start) || !dateOk(d.target_finish) ||
          (d.target_start && d.target_finish && d.target_start > d.target_finish)) deny(422,"invalid_lifecycle_declaration");
      const event = newId();
      await run("INSERT INTO lifecycle_event VALUES (?,?,?,?,?,?,?,?,?)",event,d.stage,d.status,d.target_start,d.target_finish,assertText(d.rationale,1024),actor.subject,time());
      return response({event_id:event,stage:d.stage,status:d.status,engineering_approval:false},201);
    }
  }

  if (route === "uploads") {
    requireRole(member,"project_manager","professional");
    if (path.length === 4 && post) {
      const d = await json(request);
      if (digestMissing(d.source_sha256) || (d.stage !== null && !lifecycleStage(d.stage)) ||
          (d.parent_id !== null && (invalid(d.parent_id) || !await get("SELECT id FROM revision WHERE project_id=? AND id=?",d.parent_id)))) deny(422,"invalid_upload_intent");
      const u = newId();
      await run("INSERT INTO upload_intent VALUES (?,?,?,?,?,?,?)",u,d.parent_id,d.stage,d.source_sha256,actor.subject,time());
      return response({upload_id:u},201);
    }
    if (path.length === 6 && !invalid(recordId) && post && ["stage","finalize"].includes(action)) {
      const intent = await get("SELECT * FROM upload_intent WHERE project_id=? AND id=? AND actor=?",recordId,actor.subject);
      if (!intent) deny(404,"upload_missing");
      const fileKey = "staging/"+id+"/"+recordId;
      if (action === "stage") {
        const d = await json(request), bytes = syntheticIfc(d.token);
        if (!bytes || await hash(bytes) !== intent.source_sha256) deny(422,"synthetic_fixture_digest_mismatch");
        const stored = await env.IFC.put(fileKey,bytes,{onlyIf:new Headers({"If-None-Match":"*"})});
        if (!stored) {
          const prior = await env.IFC.get(fileKey);
          if (!prior || await hash(await prior.arrayBuffer()) !== intent.source_sha256) deny(409,"staging_conflict");
        }
        return response({upload_id:recordId,staged:true});
      }
      if (await get("SELECT id FROM revision WHERE project_id=? AND id=?",recordId)) return response({revision_id:recordId,replayed:true});
      const staged=await env.IFC.get(fileKey);
      if (!staged) deny(409,"upload_incomplete");
      const bytes=await staged.arrayBuffer();
      if (await hash(bytes) !== intent.source_sha256) deny(409,"staging_corrupt");
      const finalKey="synthetic/"+id+"/"+intent.source_sha256;
      const saved=await env.IFC.put(finalKey,bytes,{onlyIf:new Headers({"If-None-Match":"*"})});
      if (!saved) {
        const prior=await env.IFC.get(finalKey);
        if (!prior || await hash(await prior.arrayBuffer()) !== intent.source_sha256) deny(409,"object_conflict");
      }
      // The UNIQUE parent index enforces one successor even across simultaneous requests.
      // No check-then-update project pointer exists that could race.
      let inserted;
      try {
        inserted = await run("INSERT INTO revision SELECT ?,?,?,?,?,?,?,?,? WHERE NOT EXISTS (SELECT 1 FROM revision WHERE project_id=? AND parent_id IS ?) ON CONFLICT DO NOTHING",
                             recordId,intent.parent_id,intent.stage,intent.source_sha256,bytes.byteLength,finalKey,actor.subject,time(),id,intent.parent_id);
      } catch (e) {
        if (!String(e).includes("immutable revision conflict")) throw e;
      }
      if (!inserted?.meta.changes) {
        if (await get("SELECT id FROM revision WHERE project_id=? AND id=?",recordId)) return response({revision_id:recordId,replayed:true});
        deny(409,"revision_head_conflict");
      }
      return response({revision_id:recordId,source_sha256:intent.source_sha256},201);
    }
  }

  if (route === "jobs") {
    if (path.length === 4 && post) {
      requireRole(member,"project_manager","professional");
      const d=await json(request);
      if (invalid(d.revision_id) || digestMissing(d.engine_sha256) || d.kind !== "verify_synthetic_bytes") deny(422,"invalid_job");
      const revision=await get("SELECT source_sha256 FROM revision WHERE project_id=? AND id=?",d.revision_id);
      if (!revision) deny(404,"revision_missing");
      const job=newId(),lease=newId();
      await run("INSERT INTO native_job VALUES (?,?,?,?,?,?,?,?,'queued',NULL,NULL)",job,d.revision_id,revision.source_sha256,d.engine_sha256,d.kind,lease,actor.subject);
      return response({job_id:job,state:"queued"},201);
    }
    if (path.length === 5 && read && !invalid(recordId)) {
      requireRole(member,"project_manager","professional");
      const record=await get("SELECT * FROM native_job WHERE project_id=? AND id=?",recordId);
      if (!record) deny(404,"job_missing");
      const {lease_id,...job}=record;
      return response(actor.service === true ? record : job);
    }
    if (path.length === 6 && action === "artifact" && read && !invalid(recordId)) {
      requireRole(member,"project_manager","professional");
      const record=await get("SELECT artifact_sha256 FROM native_job WHERE project_id=? AND id=? AND state='completed'",recordId);
      if (!record) deny(404,"artifact_missing");
      const object=await env.IFC.get("results/"+id+"/"+recordId+"/"+record.artifact_sha256);
      if (!object) deny(503,"artifact_unavailable");
      const bytes=await object.arrayBuffer();
      if (await hash(bytes)!==record.artifact_sha256) deny(503,"artifact_binding");
      return new Response(bytes,{headers:{"content-type":"application/json","cache-control":"private,no-store"}});
    }
    if (path.length === 6 && action === "complete" && post && !invalid(recordId)) {
      if (actor.service !== true || member.role !== "professional") deny(403,"service_required");
      const d=await json(request);
      if (digestMissing(d.artifact_sha256) || digestMissing(d.source_sha256) || digestMissing(d.engine_sha256) ||
          invalid(d.revision_id) || invalid(d.lease_id)) deny(422,"invalid_result_receipt");
      const current=await get("SELECT * FROM native_job WHERE project_id=? AND id=? AND state='queued'",recordId);
      if (!current || ["revision_id","source_sha256","engine_sha256","lease_id"].some(k=>current[k]!==d[k])) deny(409,"job_receipt_binding");
      if (typeof d.artifact!=="string" || d.artifact.length>4096 || await hash(encoderBytes(d.artifact))!==d.artifact_sha256) deny(422,"job_artifact_digest");
      let artifact;
      try {artifact=JSON.parse(d.artifact);} catch {deny(422,"job_artifact_format");}
      if (!artifact || artifact.contract!=="pmi-native-synthetic/1" ||
          artifact.scope!=="hypothetical_fixture_only" || artifact.project_id!==id ||
          ["revision_id","source_sha256","engine_sha256"].some(k=>artifact[k]!==d[k])) deny(422,"job_artifact_binding");
      const artifactKey="results/"+id+"/"+recordId+"/"+d.artifact_sha256;
      const saved=await env.IFC.put(artifactKey,encoderBytes(d.artifact),{onlyIf:new Headers({"If-None-Match":"*"})});
      if (!saved) {
        const prior=await env.IFC.get(artifactKey);
        if (!prior || await hash(await prior.arrayBuffer())!==d.artifact_sha256) deny(409,"job_artifact_conflict");
      }
      const out=await sql(env,"UPDATE native_job SET state='completed',artifact_sha256=?,completed_by=? WHERE project_id=? AND id=? AND state='queued' AND source_sha256=? AND engine_sha256=? AND lease_id=? AND revision_id=?",
        d.artifact_sha256,actor.subject,id,recordId,d.source_sha256,d.engine_sha256,d.lease_id,d.revision_id).run();
      if (!out.meta.changes) deny(409,"job_receipt_binding");
      return response({job_id:recordId,state:"completed",artifact_sha256:d.artifact_sha256});
    }
  }

  return null;
}
