CREATE TABLE project (
    id TEXT PRIMARY KEY NOT NULL,
    name TEXT NOT NULL,
    registered_by TEXT NOT NULL,
    created_utc TEXT NOT NULL
);
CREATE TABLE membership (
    project_id TEXT NOT NULL REFERENCES project(id),
    subject TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('project_manager','client','professional')),
    PRIMARY KEY(project_id, subject)
);
CREATE TABLE revision (
    project_id TEXT NOT NULL REFERENCES project(id),
    id TEXT NOT NULL,
    parent_id TEXT,
    stage INTEGER CHECK(stage BETWEEN 0 AND 7),
    source_sha256 TEXT NOT NULL CHECK(length(source_sha256)=64 AND source_sha256 NOT GLOB '*[^0-9a-f]*'),
    byte_count INTEGER NOT NULL CHECK(byte_count > 0),
    object_key TEXT NOT NULL,
    actor TEXT NOT NULL,
    created_utc TEXT NOT NULL,
    PRIMARY KEY(project_id,id),
    FOREIGN KEY(project_id,parent_id) REFERENCES revision(project_id,id),
    FOREIGN KEY(project_id,actor) REFERENCES membership(project_id,subject)
);
CREATE UNIQUE INDEX one_baseline_per_project ON revision(project_id) WHERE parent_id IS NULL;
CREATE TABLE decision (
    project_id TEXT NOT NULL REFERENCES project(id),
    id TEXT NOT NULL,
    revision_id TEXT NOT NULL,
    kind TEXT NOT NULL CHECK(kind IN ('request_changes','approve_scope','decline_scope')),
    rationale TEXT NOT NULL CHECK(length(trim(rationale)) > 0),
    actor TEXT NOT NULL,
    created_utc TEXT NOT NULL,
    PRIMARY KEY(project_id,id),
    FOREIGN KEY(project_id,revision_id) REFERENCES revision(project_id,id),
    FOREIGN KEY(project_id,actor) REFERENCES membership(project_id,subject)
);
CREATE TRIGGER revision_immutable_update BEFORE UPDATE ON revision
BEGIN SELECT RAISE(ABORT,'immutable revision'); END;
CREATE TRIGGER revision_immutable_delete BEFORE DELETE ON revision
BEGIN SELECT RAISE(ABORT,'immutable revision'); END;
CREATE TRIGGER decision_append_update BEFORE UPDATE ON decision
BEGIN SELECT RAISE(ABORT,'append-only decision'); END;
CREATE TRIGGER decision_append_delete BEFORE DELETE ON decision
BEGIN SELECT RAISE(ABORT,'append-only decision'); END;
CREATE TRIGGER decision_authority BEFORE INSERT ON decision
WHEN NOT EXISTS (
    SELECT 1 FROM membership WHERE project_id=NEW.project_id AND subject=NEW.actor
    AND ((NEW.kind='request_changes' AND role='client')
      OR (NEW.kind IN ('approve_scope','decline_scope') AND role='project_manager'))
)
BEGIN SELECT RAISE(ABORT,'decision role denied'); END;

CREATE TRIGGER revision_immutable_replacement BEFORE INSERT ON revision
WHEN EXISTS (
    SELECT 1 FROM revision WHERE project_id=NEW.project_id
    AND (id=NEW.id OR (NEW.parent_id IS NULL AND parent_id IS NULL))
)
BEGIN SELECT RAISE(ABORT,'immutable revision conflict'); END;
CREATE TRIGGER decision_append_replacement BEFORE INSERT ON decision
WHEN EXISTS (SELECT 1 FROM decision WHERE project_id=NEW.project_id AND id=NEW.id)
BEGIN SELECT RAISE(ABORT,'immutable decision conflict'); END;
