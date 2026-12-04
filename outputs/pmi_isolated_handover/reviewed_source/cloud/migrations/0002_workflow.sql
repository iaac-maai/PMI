CREATE UNIQUE INDEX revision_one_child ON revision(project_id,parent_id) WHERE parent_id IS NOT NULL;
CREATE TABLE change_request (
 project_id TEXT NOT NULL, id TEXT NOT NULL, revision_id TEXT NOT NULL, actor TEXT NOT NULL,
 rationale TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('pending','authorized','declined')), created_utc TEXT NOT NULL,
 PRIMARY KEY(project_id,id),
 FOREIGN KEY(project_id,revision_id) REFERENCES revision(project_id,id),
 FOREIGN KEY(project_id,actor) REFERENCES membership(project_id,subject)
);
CREATE TABLE request_decision (
 project_id TEXT NOT NULL, request_id TEXT NOT NULL, id TEXT NOT NULL,
 decision TEXT NOT NULL CHECK(decision IN ('authorize','decline')), rationale TEXT NOT NULL,
 actor TEXT NOT NULL, created_utc TEXT NOT NULL,
 PRIMARY KEY(project_id,id), UNIQUE(project_id,request_id),
 FOREIGN KEY(project_id,request_id) REFERENCES change_request(project_id,id),
 FOREIGN KEY(project_id,actor) REFERENCES membership(project_id,subject)
);
CREATE TRIGGER request_decision_no_update BEFORE UPDATE ON request_decision
BEGIN SELECT RAISE(ABORT,'immutable request decision'); END;
CREATE TRIGGER request_decision_no_delete BEFORE DELETE ON request_decision
BEGIN SELECT RAISE(ABORT,'immutable request decision'); END;
CREATE TRIGGER request_decision_no_replace BEFORE INSERT ON request_decision
WHEN EXISTS(SELECT 1 FROM request_decision WHERE project_id=NEW.project_id AND
             (id=NEW.id OR request_id=NEW.request_id))
BEGIN SELECT RAISE(ABORT,'immutable request decision'); END;
CREATE TABLE assignment (
 project_id TEXT NOT NULL, request_id TEXT NOT NULL, subject TEXT NOT NULL,
 assigned_by TEXT NOT NULL, created_utc TEXT NOT NULL, PRIMARY KEY(project_id,request_id),
 FOREIGN KEY(project_id,request_id) REFERENCES change_request(project_id,id),
 FOREIGN KEY(project_id,subject) REFERENCES membership(project_id,subject),
 FOREIGN KEY(project_id,assigned_by) REFERENCES membership(project_id,subject)
);
CREATE TABLE raci (
 project_id TEXT NOT NULL, stage INTEGER NOT NULL CHECK(stage BETWEEN 0 AND 7),
 subject TEXT NOT NULL, responsibility TEXT NOT NULL CHECK(responsibility IN ('R','A','C','I')),
 declared_by TEXT NOT NULL, PRIMARY KEY(project_id,stage,subject,responsibility),
 FOREIGN KEY(project_id,subject) REFERENCES membership(project_id,subject),
 FOREIGN KEY(project_id,declared_by) REFERENCES membership(project_id,subject)
);
CREATE TABLE lifecycle_event (
 project_id TEXT NOT NULL, id TEXT NOT NULL, stage INTEGER NOT NULL CHECK(stage BETWEEN 0 AND 7),
 status TEXT NOT NULL CHECK(status IN ('not_started','in_progress','completed','on_hold')),
 target_start TEXT, target_finish TEXT, rationale TEXT NOT NULL, actor TEXT NOT NULL, at_utc TEXT NOT NULL,
 PRIMARY KEY(project_id,id), FOREIGN KEY(project_id,actor) REFERENCES membership(project_id,subject)
);
CREATE TABLE upload_intent (
 project_id TEXT NOT NULL, id TEXT NOT NULL, parent_id TEXT, stage INTEGER,
 source_sha256 TEXT NOT NULL, actor TEXT NOT NULL, created_utc TEXT NOT NULL,
 PRIMARY KEY(project_id,id), FOREIGN KEY(project_id,parent_id) REFERENCES revision(project_id,id),
 FOREIGN KEY(project_id,actor) REFERENCES membership(project_id,subject)
);
CREATE TABLE native_job (
 project_id TEXT NOT NULL, id TEXT NOT NULL, revision_id TEXT NOT NULL, source_sha256 TEXT NOT NULL,
 engine_sha256 TEXT NOT NULL, job_kind TEXT NOT NULL, lease_id TEXT NOT NULL, submitted_by TEXT NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('queued','completed')), artifact_sha256 TEXT, completed_by TEXT,
 PRIMARY KEY(project_id,id), FOREIGN KEY(project_id,revision_id) REFERENCES revision(project_id,id),
 FOREIGN KEY(project_id,submitted_by) REFERENCES membership(project_id,subject),
 FOREIGN KEY(project_id,completed_by) REFERENCES membership(project_id,subject)
);
