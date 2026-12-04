import assert from "node:assert/strict";
import { createHash, randomUUID } from "node:crypto";
import { mkdtemp, readFile, cp } from "node:fs/promises";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { execFileSync } from "node:child_process";
import { Miniflare } from "miniflare";
import { syntheticIfc } from "./synthetic_ifc.mjs";

const here=dirname(fileURLToPath(import.meta.url));
const root=await mkdtemp(join(tmpdir(),"pmi-emulator-checkpoint-"));
const state=join(root,"live"), restore=join(root,"restored");
const key=randomUUID();
const pm="fixture-manager", client="fixture-client", pro="fixture-professional", outsider="fixture-outsider", service="fixture-native";
const sha=bytes=>createHash("sha256").update(bytes).digest("hex");
let active;
const checks=[];
function ok(test,label){assert.ok(test,label);checks.push(label);}
const sourceModules = Object.fromEntries(await Promise.all(
  ["emulator_entry.mjs","worker.mjs","workflow.mjs","synthetic_ifc.mjs"].map(
    async name => [name,{type:"esm",contents:await readFile(join(here,name),"utf8")}]
  )));
function runtime(directory) {
  return new Miniflare({host:"127.0.0.1",port:0,resourcePersistencePath:directory,
     enableDevRegistry:false,telemetry:{enabled:false},cf:false,
     workers:[{config:{name:"pmi-offline-test",compatibilityDate:"2026-11-29",
       manifest:{mainModule:"emulator_entry.mjs",modulesRoot:here,modules:sourceModules},
       env:{PMI_LOCAL_FIXTURES:{type:"text",value:"enabled"},PMI_TEST_KEY:{type:"text",value:key},
         DB:{type:"d1",id:"pmi-checkpoint"},IFC:{type:"r2",name:"pmi-checkpoint"}}},
       dev:{unsafeRegisterWorker:false}}]});
}
async function install(db) {
  for (const migration of ["0001_local.sql","0002_workflow.sql"]) {
    const script=await readFile(join(here,"migrations",migration),"utf8");
    const statements=script.split(/(?=^CREATE )/m).map(s=>s.trim()).filter(Boolean);
    await db.batch(statements.map(text=>db.prepare(text)));
  }
}
async function call(actor,path,body,code=200,method=body===undefined?"GET":"POST"){
  const headers={"content-type":"application/json"};
  if(actor) Object.assign(headers,{"x-pmi-fixture-subject":actor,"x-pmi-fixture-key":key});
  const response=await active.dispatchFetch("http://pmi.local/v1/projects"+path,
                           {method,headers,body:body===undefined?undefined:JSON.stringify(body)});
  const text=await response.text();
  assert.equal(response.status,code,method+" "+path+" "+text);
  return response.headers.get("content-type").includes("application/json") ? JSON.parse(text) : text;
}
async function init(scope,actor,parent,stage,token){
  const digest=sha(syntheticIfc(token));
  const {upload_id:u}=await call(actor,scope+"/uploads",{parent_id:parent,stage,source_sha256:digest},201);
  return {path:scope+"/uploads/"+u,u,digest,token};
}
async function stage(actor,upload) {
  return call(actor,upload.path+"/stage",{token:upload.token});
}

try {
  active=runtime(state);
  await install(await active.getD1Database("DB"));
  await call(null,"",undefined,401);
  const a=await call(pm,"",{name:"synthetic A"},201);
  const b=await call(pm,"",{name:"synthetic B"},201);
  const scope="/"+a.project_id;
  await call(pm,scope+"/members",{subject:client,role:"client"},201);
  await call(pm,scope+"/members",{subject:pro,role:"professional"},201);
  await call(pm,scope+"/members",{subject:service,role:"professional"},201);
  await call(outsider,scope,undefined,404);
  await call(client,"/"+b.project_id,undefined,404);
  ok((await call(client,scope)).role==="client","project membership and cross-project isolation");
  await call(pm,scope+"/revisions",{synthetic_text:"PMI_SYNTHETIC_BYPASS"},404);
  const baseline=await init(scope,pm,null,2,"BASELINE");
  ok((await call(pm,baseline.path+"/finalize",{},409)).error==="upload_incomplete","interrupted unstaged upload rejected");
  await stage(pm,baseline);
  await active.dispose();
  active=runtime(state);
  const r1=await call(pm,baseline.path+"/finalize",{},201);
  ok((await call(pm,baseline.path+"/finalize",{})).replayed,"staged upload recovered after restart and replayed idempotently");
  const byteRoute=scope+"/revisions/"+r1.revision_id+"/bytes";
  const fetched=await call(client,byteRoute);
  ok(Buffer.from(fetched).equals(Buffer.from(syntheticIfc("BASELINE"))),"private IFC bytes and matching digest");
  await call(outsider,byteRoute,undefined,404);
  await call(client,"/"+b.project_id+"/revisions/"+r1.revision_id+"/bytes",undefined,404);

  const req=await call(client,scope+"/requests",{revision_id:r1.revision_id,rationale:"Synthetic scope change"},201);
  const requestRoute=scope+"/requests/"+req.request_id;
  ok((await call(pm,scope+"/requests")).length===1,"PM receives and lists client request");
  await call(client,requestRoute+"/decision",{decision:"authorize",rationale:"Forbidden"},403);
  const decision=await call(pm,requestRoute+"/decision",{decision:"authorize",rationale:"Synthetic review"},201);
  ok(decision.engineering_approval===false,"PM authorized workflow scope without engineering release");
  await call(pm,requestRoute+"/decision",{decision:"decline",rationale:"Duplicate"},409);
  await call(pm,requestRoute+"/assignment",{subject:pro},201);
  ok((await call(pro,scope+"/requests"))[0].id===req.request_id,"professional assignment visibility");
  ok((await call(client,requestRoute+"/decisions"))[0].id===decision.decision_id,"client can retrieve append-only PM decision history");
  await call(pm,scope+"/raci",{stage:4,subject:pro,responsibility:"R"},201);
  ok((await call(client,scope+"/raci"))[0].responsibility==="R","project-specific RACI");
  const life={stage:4,status:"completed",target_start:"2026-01-02",target_finish:"2026-01-03",rationale:"Synthetic declaration"};
  await call(pm,scope+"/lifecycle",{...life,target_finish:"2026-01-01"},422);
  await call(pm,scope+"/lifecycle",life,201);
  ok((await call(client,scope+"/lifecycle"))[0].status==="completed","declared lifecycle and targets shared");

  const c1=await init(scope,pro,r1.revision_id,4,"SUCCESSOR_A");
  const c2=await init(scope,pro,r1.revision_id,5,"SUCCESSOR_B");
  await Promise.all([stage(pro,c1),stage(pro,c2)]);
  const concurrent=await Promise.allSettled([call(pro,c1.path+"/finalize",{},201),call(pro,c2.path+"/finalize",{},201)]);
  const won=concurrent.find(x=>x.status==="fulfilled");
  const lost=concurrent.find(x=>x.status==="rejected");
  ok(won && lost && /409|revision_head_conflict/.test(String(lost.reason)),"concurrent successors have exactly one winner");
  const db=await active.getD1Database("DB");
  await assert.rejects(db.prepare("UPDATE revision SET stage=6 WHERE project_id=? AND id=?").bind(a.project_id,r1.revision_id).run(),/immutable revision/);
  await assert.rejects(db.prepare("DELETE FROM request_decision WHERE project_id=?").bind(a.project_id).run(),/immutable request decision/);
  ok((await call(pm,scope+"/revisions")).length===2,"immutable baseline, selected successor and decision rows");

  const nativePath=join(here,"native_verify.py");
  const engine=sha(await readFile(nativePath));
  const j=await call(pro,scope+"/jobs",{revision_id:r1.revision_id,engine_sha256:engine,kind:"verify_synthetic_bytes"},201);
  const jpath=scope+"/jobs/"+j.job_id;
  const bound=await call(service,jpath);
  const native={project_id:a.project_id,revision_id:r1.revision_id,source_sha256:baseline.digest,
                engine_sha256:engine,lease_id:bound.lease_id};
  const python=process.env.PMI_CHECKPOINT_PYTHON;
  assert.ok(python,"Set the authorized installed Python path for the native smoke");
  const nativeResult=JSON.parse(execFileSync(python,["-B",nativePath],{input:JSON.stringify(native)+"\n"+Buffer.from(fetched).toString("hex")+"\n",encoding:"utf8"}));
  await call(pro,jpath+"/complete",nativeResult,403);
  await call(service,jpath+"/complete",{...nativeResult,lease_id:"wrong-lease"},409);
  await call(service,jpath+"/complete",{...nativeResult,artifact_sha256:"0".repeat(64)},422);
  await call(service,jpath+"/complete",nativeResult);
  ok((await call(pm,jpath+"/artifact")).source_sha256===baseline.digest,"stored result bytes retain source lineage");
  ok((await call(pm,jpath)).artifact_sha256===nativeResult.artifact_sha256,"native output provenance binds revision, source, engine and lease");

  await active.dispose();
  active=undefined;
  await cp(state,restore,{recursive:true,errorOnExist:true});
  active=runtime(restore);
  ok(Buffer.from(await call(client,byteRoute)).equals(Buffer.from(syntheticIfc("BASELINE"))),"paired D1/R2 image restored exact bytes");
  ok((await call(pm,jpath)).state==="completed" && (await call(pm,jpath+"/artifact")).source_sha256===baseline.digest &&
     (await call(pro,scope+"/requests")).length===1 &&
     (await call(client,scope+"/raci")).length===1 &&
     (await call(client,scope+"/lifecycle"))[0].stage===4,"backup restores jobs, requests, RACI and lifecycle");
  console.log(JSON.stringify({emulator:"Miniflare/workerd",checks,persistence_root:root},null,2));
} finally {
  if(active) await active.dispose();
}
