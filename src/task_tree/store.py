"""SQLite storage, schema migrations and transaction helpers.

The store knows nothing about MCP or domain workflows. It owns connection
configuration and schema setup; the domain kernel lives in ``core``.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .errors import ErrorCode, TaskTreeError
from .limits import DEFAULT_BUSY_TIMEOUT_MS

RUNTIME_DIR_NAME = ".task-tree"
DATABASE_FILE_NAME = "tree.db"


def workspace_db_path(workspace: str | Path) -> Path:
    """Return the canonical database path for a workspace."""

    return Path(workspace) / RUNTIME_DIR_NAME / DATABASE_FILE_NAME


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    statements: tuple[str, ...]


_MIGRATION_1 = Migration(
    version=1,
    name="initial_schema",
    statements=(
        """
        CREATE TABLE projects (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL CHECK (length(trim(name)) > 0),
            root_node_id TEXT NOT NULL UNIQUE
                REFERENCES nodes(id) DEFERRABLE INITIALLY DEFERRED,
            created_at TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE nodes (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL REFERENCES projects(id),
            parent_id TEXT REFERENCES nodes(id),
            kind TEXT NOT NULL CHECK (kind IN ('branch', 'leaf')),
            title TEXT NOT NULL CHECK (length(trim(title)) > 0),
            brief TEXT NOT NULL DEFAULT '',
            done_criteria TEXT,
            status TEXT CHECK (status IS NULL OR status IN ('open', 'blocked', 'done', 'dropped')),
            blocked_reason TEXT,
            origin TEXT CHECK (origin IS NULL OR origin IN ('adhoc', 'document')),
            source_doc_id TEXT REFERENCES documents(id),
            source_revision INTEGER CHECK (source_revision IS NULL OR source_revision >= 1),
            source_anchor TEXT,
            fence_seq INTEGER NOT NULL DEFAULT 0 CHECK (fence_seq >= 0),
            revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
            archived_at TEXT,
            promoted_at TEXT,
            created_by TEXT NOT NULL CHECK (length(trim(created_by)) > 0),
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            CHECK (parent_id IS NULL OR parent_id <> id),
            CHECK (kind = 'branch' OR parent_id IS NOT NULL),
            CHECK (kind = 'branch' OR archived_at IS NULL),
            CHECK (parent_id IS NOT NULL OR archived_at IS NULL),
            CHECK (kind = 'branch' OR promoted_at IS NULL),
            CHECK (
                (kind = 'leaf' AND status IS NOT NULL AND origin IS NOT NULL)
                OR
                (kind = 'branch' AND status IS NULL AND origin IS NULL
                    AND blocked_reason IS NULL AND done_criteria IS NULL
                    AND source_doc_id IS NULL AND source_revision IS NULL AND source_anchor IS NULL)
            ),
            CHECK (
                (status = 'blocked' AND blocked_reason IS NOT NULL AND length(trim(blocked_reason)) > 0)
                OR
                (status IS NOT 'blocked' AND blocked_reason IS NULL)
            ),
            CHECK (
                (origin = 'document' AND source_doc_id IS NOT NULL AND source_revision IS NOT NULL)
                OR
                (origin = 'adhoc' AND source_doc_id IS NULL AND source_revision IS NULL AND source_anchor IS NULL)
            )
        )
        """,
        """
        CREATE TABLE documents (
            id TEXT PRIMARY KEY,
            node_id TEXT NOT NULL REFERENCES nodes(id),
            role TEXT NOT NULL CHECK (role IN ('material', 'summary')),
            created_by TEXT NOT NULL CHECK (length(trim(created_by)) > 0),
            created_at TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE document_revisions (
            id TEXT PRIMARY KEY,
            document_id TEXT NOT NULL REFERENCES documents(id),
            revision_no INTEGER NOT NULL CHECK (revision_no >= 1),
            title TEXT NOT NULL CHECK (length(trim(title)) > 0),
            content TEXT NOT NULL,
            content_sha256 TEXT NOT NULL,
            note TEXT,
            created_by TEXT NOT NULL CHECK (length(trim(created_by)) > 0),
            created_at TEXT NOT NULL,
            UNIQUE (document_id, revision_no)
        )
        """,
        """
        CREATE TABLE claims (
            id TEXT PRIMARY KEY,
            leaf_id TEXT NOT NULL REFERENCES nodes(id),
            actor TEXT NOT NULL CHECK (length(trim(actor)) > 0),
            fence INTEGER NOT NULL CHECK (fence >= 1),
            lease_seconds INTEGER NOT NULL CHECK (lease_seconds >= 1),
            acquired_at TEXT NOT NULL,
            last_renewed_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            released_at TEXT,
            release_reason TEXT CHECK (
                release_reason IS NULL OR release_reason IN ('released', 'completed', 'dropped', 'expired')
            ),
            UNIQUE (leaf_id, fence),
            CHECK (
                (released_at IS NULL AND release_reason IS NULL)
                OR (released_at IS NOT NULL AND release_reason IS NOT NULL)
            )
        )
        """,
        """
        CREATE TABLE outputs (
            id TEXT PRIMARY KEY,
            node_id TEXT NOT NULL REFERENCES nodes(id),
            claim_id TEXT REFERENCES claims(id),
            kind TEXT NOT NULL CHECK (length(trim(kind)) > 0),
            title TEXT NOT NULL CHECK (length(trim(title)) > 0),
            summary TEXT NOT NULL DEFAULT '',
            ref TEXT,
            created_by TEXT NOT NULL CHECK (length(trim(created_by)) > 0),
            created_at TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE sediments (
            id TEXT PRIMARY KEY,
            target_node_id TEXT NOT NULL REFERENCES nodes(id),
            source_node_id TEXT NOT NULL REFERENCES nodes(id),
            source_output_id TEXT REFERENCES outputs(id),
            source_doc_revision_id TEXT REFERENCES document_revisions(id),
            summary TEXT NOT NULL CHECK (length(trim(summary)) > 0),
            created_by TEXT NOT NULL CHECK (length(trim(created_by)) > 0),
            created_at TEXT NOT NULL,
            CHECK (
                (source_output_id IS NOT NULL AND source_doc_revision_id IS NULL)
                OR (source_output_id IS NULL AND source_doc_revision_id IS NOT NULL)
            )
        )
        """,
        """
        CREATE TABLE events (
            seq INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id TEXT NOT NULL REFERENCES projects(id),
            type TEXT NOT NULL,
            actor TEXT NOT NULL CHECK (length(trim(actor)) > 0),
            entity_type TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """,
        "CREATE UNIQUE INDEX idx_nodes_one_root ON nodes(project_id) WHERE parent_id IS NULL",
        "CREATE INDEX idx_nodes_project ON nodes(project_id)",
        "CREATE INDEX idx_nodes_parent ON nodes(parent_id)",
        "CREATE UNIQUE INDEX idx_documents_one_summary ON documents(node_id) WHERE role = 'summary'",
        "CREATE INDEX idx_documents_node ON documents(node_id)",
        "CREATE INDEX idx_revisions_document ON document_revisions(document_id, revision_no)",
        "CREATE INDEX idx_claims_leaf ON claims(leaf_id, fence)",
        "CREATE UNIQUE INDEX idx_claims_one_open ON claims(leaf_id) WHERE released_at IS NULL",
        "CREATE INDEX idx_outputs_node ON outputs(node_id, created_at)",
        "CREATE INDEX idx_sediments_target ON sediments(target_node_id, created_at)",
        "CREATE INDEX idx_sediments_source ON sediments(source_node_id, created_at)",
        "CREATE INDEX idx_events_project ON events(project_id, seq)",
    ),
)


_MIGRATION_2 = Migration(
    version=2,
    name="integrity_guards",
    statements=(
        "CREATE TRIGGER projects_no_update BEFORE UPDATE ON projects BEGIN SELECT RAISE(ABORT, 'projects are immutable'); END",
        "CREATE TRIGGER projects_no_delete BEFORE DELETE ON projects BEGIN SELECT RAISE(ABORT, 'projects cannot be deleted'); END",
        "CREATE TRIGGER nodes_no_delete BEFORE DELETE ON nodes BEGIN SELECT RAISE(ABORT, 'nodes cannot be deleted'); END",
        """
        CREATE TRIGGER nodes_identity_immutable
        BEFORE UPDATE OF id, project_id, parent_id, created_at, created_by ON nodes
        BEGIN
            SELECT RAISE(ABORT, 'node identity is immutable');
        END
        """,
        """
        CREATE TRIGGER nodes_no_demote
        BEFORE UPDATE OF kind ON nodes
        WHEN OLD.kind = 'branch' AND NEW.kind <> 'branch'
        BEGIN
            SELECT RAISE(ABORT, 'a branch cannot become a leaf');
        END
        """,
        """
        CREATE TRIGGER nodes_promote_guard
        BEFORE UPDATE OF kind ON nodes
        WHEN OLD.kind = 'leaf' AND NEW.kind = 'branch'
             AND (NEW.promoted_at IS NULL OR NEW.status IS NOT NULL OR NEW.origin IS NOT NULL
                  OR NEW.archived_at IS NOT NULL)
        BEGIN
            SELECT RAISE(ABORT, 'invalid promotion state');
        END
        """,
        """
        CREATE TRIGGER nodes_parent_guard_insert
        BEFORE INSERT ON nodes
        WHEN NEW.parent_id IS NOT NULL
        BEGIN
            SELECT RAISE(ABORT, 'parent must be an unarchived branch in the same project')
            WHERE NOT EXISTS (
                SELECT 1 FROM nodes p
                WHERE p.id = NEW.parent_id
                  AND p.project_id = NEW.project_id
                  AND p.kind = 'branch'
                  AND p.archived_at IS NULL
            );
        END
        """,
        """
        CREATE TRIGGER nodes_leaf_shape_insert
        BEFORE INSERT ON nodes
        WHEN NEW.kind = 'leaf' AND NEW.fence_seq <> 0
        BEGIN
            SELECT RAISE(ABORT, 'new leaves must start with fence_seq 0');
        END
        """,
        "CREATE TRIGGER documents_no_update BEFORE UPDATE ON documents BEGIN SELECT RAISE(ABORT, 'documents are immutable'); END",
        "CREATE TRIGGER documents_no_delete BEFORE DELETE ON documents BEGIN SELECT RAISE(ABORT, 'documents cannot be deleted'); END",
        """
        CREATE TRIGGER documents_summary_role_guard
        BEFORE INSERT ON documents
        WHEN NEW.role = 'summary'
        BEGIN
            SELECT RAISE(ABORT, 'summary documents require a branch')
            WHERE NOT EXISTS (SELECT 1 FROM nodes n WHERE n.id = NEW.node_id AND n.kind = 'branch');
        END
        """,
        "CREATE TRIGGER document_revisions_no_update BEFORE UPDATE ON document_revisions BEGIN SELECT RAISE(ABORT, 'document revisions are immutable'); END",
        "CREATE TRIGGER document_revisions_no_delete BEFORE DELETE ON document_revisions BEGIN SELECT RAISE(ABORT, 'document revisions cannot be deleted'); END",
        """
        CREATE TRIGGER document_revisions_sequence_guard
        BEFORE INSERT ON document_revisions
        BEGIN
            SELECT RAISE(ABORT, 'revision_no must be consecutive')
            WHERE NEW.revision_no <> COALESCE(
                (SELECT MAX(revision_no) FROM document_revisions WHERE document_id = NEW.document_id), 0
            ) + 1;
        END
        """,
        "CREATE TRIGGER claims_no_delete BEFORE DELETE ON claims BEGIN SELECT RAISE(ABORT, 'claims cannot be deleted'); END",
        """
        CREATE TRIGGER claims_closed_immutable
        BEFORE UPDATE ON claims
        WHEN OLD.released_at IS NOT NULL
        BEGIN
            SELECT RAISE(ABORT, 'closed claims are immutable');
        END
        """,
        """
        CREATE TRIGGER claims_identity_immutable
        BEFORE UPDATE OF id, leaf_id, actor, fence, acquired_at ON claims
        BEGIN
            SELECT RAISE(ABORT, 'claim identity is immutable');
        END
        """,
        """
        CREATE TRIGGER claims_insert_guard
        BEFORE INSERT ON claims
        BEGIN
            SELECT RAISE(ABORT, 'claims require a leaf with the matching fence')
            WHERE NOT EXISTS (
                SELECT 1 FROM nodes n
                WHERE n.id = NEW.leaf_id AND n.kind = 'leaf' AND n.fence_seq = NEW.fence
            );
        END
        """,
        "CREATE TRIGGER outputs_no_update BEFORE UPDATE ON outputs BEGIN SELECT RAISE(ABORT, 'outputs are immutable'); END",
        "CREATE TRIGGER outputs_no_delete BEFORE DELETE ON outputs BEGIN SELECT RAISE(ABORT, 'outputs cannot be deleted'); END",
        """
        CREATE TRIGGER outputs_insert_guard
        BEFORE INSERT ON outputs
        BEGIN
            SELECT RAISE(ABORT, 'outputs require a leaf and a claim belonging to it')
            WHERE NOT EXISTS (SELECT 1 FROM nodes n WHERE n.id = NEW.node_id AND n.kind = 'leaf')
               OR (NEW.claim_id IS NOT NULL AND NOT EXISTS (
                   SELECT 1 FROM claims c WHERE c.id = NEW.claim_id AND c.leaf_id = NEW.node_id
               ));
        END
        """,
        "CREATE TRIGGER sediments_no_update BEFORE UPDATE ON sediments BEGIN SELECT RAISE(ABORT, 'sediments are immutable'); END",
        "CREATE TRIGGER sediments_no_delete BEFORE DELETE ON sediments BEGIN SELECT RAISE(ABORT, 'sediments cannot be deleted'); END",
        """
        CREATE TRIGGER sediments_insert_guard
        BEFORE INSERT ON sediments
        BEGIN
            SELECT RAISE(ABORT, 'sediment target must be a branch')
            WHERE NOT EXISTS (SELECT 1 FROM nodes n WHERE n.id = NEW.target_node_id AND n.kind = 'branch');
            SELECT RAISE(ABORT, 'sediment source output does not belong to the source node')
            WHERE NEW.source_output_id IS NOT NULL AND NOT EXISTS (
                SELECT 1 FROM outputs o WHERE o.id = NEW.source_output_id AND o.node_id = NEW.source_node_id
            );
            SELECT RAISE(ABORT, 'sediment source revision does not belong to the source node')
            WHERE NEW.source_doc_revision_id IS NOT NULL AND NOT EXISTS (
                SELECT 1
                FROM document_revisions r
                JOIN documents d ON d.id = r.document_id
                WHERE r.id = NEW.source_doc_revision_id AND d.node_id = NEW.source_node_id
            );
        END
        """,
        "CREATE TRIGGER events_no_update BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT, 'events are immutable'); END",
        "CREATE TRIGGER events_no_delete BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT, 'events cannot be deleted'); END",
        "CREATE TRIGGER schema_migrations_no_update BEFORE UPDATE ON schema_migrations BEGIN SELECT RAISE(ABORT, 'schema migrations are immutable'); END",
        "CREATE TRIGGER schema_migrations_no_delete BEFORE DELETE ON schema_migrations BEGIN SELECT RAISE(ABORT, 'schema migrations cannot be deleted'); END",
    ),
)

_MIGRATION_3 = Migration(
    version=3,
    name="idempotency_keys",
    statements=(
        """
        CREATE TABLE idempotency_keys (
            project_id TEXT NOT NULL REFERENCES projects(id),
            actor TEXT NOT NULL CHECK (length(trim(actor)) > 0),
            operation TEXT NOT NULL CHECK (operation IN ('output_add', 'sediment_add')),
            key TEXT NOT NULL CHECK (length(trim(key)) > 0),
            request_sha256 TEXT NOT NULL,
            result_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            PRIMARY KEY (project_id, actor, operation, key)
        )
        """,
        "CREATE TRIGGER idempotency_keys_no_update BEFORE UPDATE ON idempotency_keys BEGIN SELECT RAISE(ABORT, 'idempotency records are immutable'); END",
        "CREATE TRIGGER idempotency_keys_no_delete BEFORE DELETE ON idempotency_keys BEGIN SELECT RAISE(ABORT, 'idempotency records cannot be deleted'); END",
    ),
)

MIGRATIONS: tuple[Migration, ...] = (_MIGRATION_1, _MIGRATION_2, _MIGRATION_3)
SUPPORTED_SCHEMA_VERSION = MIGRATIONS[-1].version


def _map_sqlite_error(exc: BaseException) -> TaskTreeError:
    message = str(exc).lower()
    if isinstance(exc, sqlite3.OperationalError) and ("locked" in message or "busy" in message):
        return TaskTreeError(
            ErrorCode.STORE_BUSY,
            "The workspace database is busy; retry shortly.",
        )
    return TaskTreeError(
        ErrorCode.STORAGE_ERROR,
        "The workspace database could not complete the operation.",
    )


class Database:
    """One SQLite connection with explicit transaction boundaries."""

    def __init__(
        self, db_path: str | Path, *, busy_timeout_ms: int = DEFAULT_BUSY_TIMEOUT_MS
    ) -> None:
        self.db_path = Path(db_path)
        self.busy_timeout_ms = int(busy_timeout_ms)
        if self.busy_timeout_ms < 0:
            raise TaskTreeError(ErrorCode.INVALID_ARGUMENT, "busy_timeout_ms must not be negative.")
        try:
            self.conn = sqlite3.connect(
                str(self.db_path),
                timeout=self.busy_timeout_ms / 1000.0,
                isolation_level=None,
            )
        except sqlite3.Error as exc:
            raise _map_sqlite_error(exc) from exc
        self.conn.row_factory = sqlite3.Row
        self._closed = False
        try:
            self._configure()
        except BaseException:
            self.close()
            raise

    def _configure(self) -> None:
        try:
            self.conn.execute(f"PRAGMA busy_timeout = {int(self.busy_timeout_ms)}")
            self.conn.execute("PRAGMA foreign_keys = ON")
            self.conn.execute("PRAGMA journal_mode = WAL")
            self.conn.execute("PRAGMA synchronous = FULL")
        except sqlite3.Error as exc:
            raise _map_sqlite_error(exc) from exc

    @classmethod
    def open(
        cls,
        db_path: str | Path,
        *,
        now: str | None = None,
        busy_timeout_ms: int = DEFAULT_BUSY_TIMEOUT_MS,
    ) -> Database:
        db = cls(db_path, busy_timeout_ms=busy_timeout_ms)
        try:
            current = db.schema_version()
            if current > SUPPORTED_SCHEMA_VERSION:
                raise TaskTreeError(
                    ErrorCode.SCHEMA_TOO_NEW,
                    "The workspace database uses a newer schema than this task-tree version supports.",
                    details={
                        "database_version": current,
                        "supported_version": SUPPORTED_SCHEMA_VERSION,
                    },
                )
            if current < SUPPORTED_SCHEMA_VERSION:
                db.migrate(now=now)
        except BaseException:
            db.close()
            raise
        return db

    def close(self) -> None:
        if not getattr(self, "_closed", True):
            self._closed = True
            with suppress(sqlite3.Error):
                self.conn.close()

    def __enter__(self) -> Database:
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        self.close()

    def _rollback_quietly(self) -> None:
        try:
            if self.conn.in_transaction:
                self.conn.execute("ROLLBACK")
        except sqlite3.Error:
            pass

    @contextmanager
    def write_tx(self, *, integrity_code: str | None = None) -> Iterator[sqlite3.Connection]:
        """Run a write transaction under ``BEGIN IMMEDIATE``.

        ``integrity_code`` lets a bulk importer report constraint failures as
        its own stable error code without changing the normal write path.
        """

        try:
            self.conn.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as exc:
            self._rollback_quietly()
            raise _map_sqlite_error(exc) from exc
        try:
            yield self.conn
        except TaskTreeError:
            self._rollback_quietly()
            raise
        except sqlite3.Error as exc:
            self._rollback_quietly()
            if integrity_code is not None and isinstance(exc, sqlite3.IntegrityError):
                raise TaskTreeError(
                    integrity_code,
                    "Data violates task-tree integrity constraints.",
                ) from exc
            raise _map_sqlite_error(exc) from exc
        except BaseException:
            self._rollback_quietly()
            raise
        else:
            try:
                self.conn.execute("COMMIT")
            except sqlite3.Error as exc:
                self._rollback_quietly()
                raise _map_sqlite_error(exc) from exc

    @contextmanager
    def read_tx(self) -> Iterator[sqlite3.Connection]:
        """Run a consistent read transaction."""

        try:
            self.conn.execute("BEGIN")
        except sqlite3.Error as exc:
            self._rollback_quietly()
            raise _map_sqlite_error(exc) from exc
        try:
            yield self.conn
        except TaskTreeError:
            self._rollback_quietly()
            raise
        except sqlite3.Error as exc:
            self._rollback_quietly()
            raise _map_sqlite_error(exc) from exc
        except BaseException:
            self._rollback_quietly()
            raise
        else:
            try:
                self.conn.execute("COMMIT")
            except sqlite3.Error as exc:
                self._rollback_quietly()
                raise _map_sqlite_error(exc) from exc

    def schema_version(self) -> int:
        """Return the max applied schema version (0 when not migrated)."""

        try:
            row = self.conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'schema_migrations'"
            ).fetchone()
            if row is None:
                return 0
            version = self.conn.execute(
                "SELECT COALESCE(MAX(version), 0) FROM schema_migrations"
            ).fetchone()[0]
            return int(version)
        except sqlite3.Error as exc:
            raise _map_sqlite_error(exc) from exc

    def migrate(
        self,
        *,
        now: str | None = None,
        target_version: int | None = None,
    ) -> int:
        """Apply pending migrations atomically, refusing newer databases.

        ``target_version`` is intended for migration tests and controlled
        upgrades; production callers leave it at ``None``.
        """

        target = SUPPORTED_SCHEMA_VERSION if target_version is None else int(target_version)
        if target < 1 or target > SUPPORTED_SCHEMA_VERSION:
            raise TaskTreeError(
                ErrorCode.INVALID_ARGUMENT,
                f"target_version must be between 1 and {SUPPORTED_SCHEMA_VERSION}.",
            )
        applied_at = now or datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace(
            "+00:00", "Z"
        )
        with self.write_tx() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    applied_at TEXT NOT NULL
                )
                """
            )
            current = int(
                conn.execute("SELECT COALESCE(MAX(version), 0) FROM schema_migrations").fetchone()[
                    0
                ]
            )
            if current > SUPPORTED_SCHEMA_VERSION:
                raise TaskTreeError(
                    ErrorCode.SCHEMA_TOO_NEW,
                    "The workspace database uses a newer schema than this task-tree version supports.",
                    details={
                        "database_version": current,
                        "supported_version": SUPPORTED_SCHEMA_VERSION,
                    },
                )
            for migration in MIGRATIONS:
                if migration.version <= current or migration.version > target:
                    continue
                for statement in migration.statements:
                    conn.execute(statement)
                conn.execute(
                    "INSERT INTO schema_migrations(version, name, applied_at) VALUES (?, ?, ?)",
                    (migration.version, migration.name, applied_at),
                )
            return int(
                conn.execute("SELECT COALESCE(MAX(version), 0) FROM schema_migrations").fetchone()[
                    0
                ]
            )
