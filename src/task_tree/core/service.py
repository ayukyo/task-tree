"""TaskTree domain kernel.

All state transitions go through this class. It deliberately has no MCP,
Git, or host-agent imports: adapters translate their transport into calls
here, and SQLite is the authority for every decision.
"""

from __future__ import annotations

import base64
import binascii
import contextlib
import difflib
import hashlib
import json
import os
import re
import sqlite3
import unicodedata
import uuid
from collections import defaultdict, deque
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from ..clock import Clock, SystemClock, format_time, normalize_utc, parse_time
from ..errors import ErrorCode, TaskTreeError
from ..limits import (
    DEFAULT_BUSY_TIMEOUT_MS,
    DEFAULT_CHILDREN_LIMIT,
    DEFAULT_DIFF_CONTEXT_LINES,
    DEFAULT_DIFF_MAX_LINES,
    DEFAULT_DOC_EXCERPT_LINES,
    DEFAULT_DOC_FIND_CONTEXT_LINES,
    DEFAULT_DOC_FIND_LIMIT,
    DEFAULT_DOC_OUTLINE_LIMIT,
    DEFAULT_DOCS_LIMIT,
    DEFAULT_DORMANT_AFTER_DAYS,
    DEFAULT_EVENT_LIST_LIMIT,
    DEFAULT_LEAF_LIST_LIMIT,
    DEFAULT_LEASE_SECONDS,
    DEFAULT_OUTPUTS_LIMIT,
    DEFAULT_OVERVIEW_DEPTH,
    DEFAULT_OVERVIEW_LIMIT,
    DEFAULT_REVISION_LIST_LIMIT,
    DEFAULT_SEARCH_LIMIT,
    DEFAULT_SEDIMENTS_LIMIT,
    MAX_ACTOR_LENGTH,
    MAX_BLOCKED_REASON_LENGTH,
    MAX_BRIEF_LENGTH,
    MAX_CLOSING_NOTE_LENGTH,
    MAX_DIFF_CONTEXT_LINES,
    MAX_DIFF_LINES,
    MAX_DOC_CONTENT_LENGTH,
    MAX_DOC_EXCERPT_LINES,
    MAX_DOC_FIND_CONTEXT_LINES,
    MAX_DOC_FIND_LIMIT,
    MAX_DOC_NOTE_LENGTH,
    MAX_DOC_OUTLINE_LIMIT,
    MAX_DONE_CRITERIA_LENGTH,
    MAX_DORMANT_AFTER_DAYS,
    MAX_EVENT_TYPE_LENGTH,
    MAX_ID_LENGTH,
    MAX_IDEMPOTENCY_KEY_LENGTH,
    MAX_LEAF_LIST_LIMIT,
    MAX_LEASE_SECONDS,
    MAX_LIST_LIMIT,
    MAX_OUTPUT_KIND_LENGTH,
    MAX_OUTPUT_REF_LENGTH,
    MAX_OUTPUT_SUMMARY_LENGTH,
    MAX_OVERVIEW_DEPTH,
    MAX_OVERVIEW_LIMIT,
    MAX_PROJECT_NAME_LENGTH,
    MAX_SEARCH_LIMIT,
    MAX_SEARCH_QUERY_LENGTH,
    MAX_SEARCH_SNIPPET_LENGTH,
    MAX_SEDIMENT_SUMMARY_LENGTH,
    MAX_SOURCE_ANCHOR_LENGTH,
    MAX_TITLE_LENGTH,
    MIN_LEASE_SECONDS,
)
from ..snapshot import build_snapshot_envelope, render_snapshot_markdown, validate_snapshot
from ..store import Database, workspace_db_path
from .validation import (
    UNSET,
    optional_text,
    require_bool,
    require_choice,
    require_int,
    require_text,
)

LEAF_STATUSES = ("open", "in_progress", "blocked", "done", "dropped")
TERMINAL_STATUSES = ("done", "dropped")
SEARCH_RESULT_TYPES = ("node", "document", "output", "sediment")
MAX_HISTORY_BOUND_LENGTH = 64
_TIMESTAMP_FRACTION = re.compile(r"(\d{2}:\d{2}:\d{2})[.,](\d+)")
_TIMESTAMP_BOUND = re.compile(
    r"^\d{4}-\d{2}-\d{2}[Tt ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:[Zz]|[+-]\d{2}:\d{2})$"
)


def _normalize_time_bound(value: Any, field: str) -> str | None:
    """Truncate fractional seconds to milliseconds and normalize to UTC."""

    if value is None:
        return None
    raw = require_text(value, field, max_length=MAX_HISTORY_BOUND_LENGTH, single_line=True)
    try:
        if _TIMESTAMP_BOUND.fullmatch(raw) is None:
            raise ValueError("unsupported ISO 8601 timestamp form")
        fraction = _TIMESTAMP_FRACTION.search(raw)
        if fraction is not None:
            milliseconds = fraction.group(2)[:3].ljust(3, "0")
            raw = (
                raw[: fraction.start()]
                + fraction.group(1)
                + "."
                + milliseconds
                + raw[fraction.end() :]
            )
        if raw[-1] in "Zz":
            raw = raw[:-1] + "+00:00"
        parsed = datetime.fromisoformat(raw)
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError("missing UTC offset")
        return format_time(parsed)
    except (OverflowError, ValueError):
        raise TaskTreeError(
            ErrorCode.INVALID_ARGUMENT,
            f"{field} must be an ISO 8601 timestamp with an explicit UTC offset.",
            details={"field": field},
        ) from None


_NODE_SELECT = """
SELECT n.*,
       CASE
           WHEN n.kind = 'leaf' THEN
               CASE
                   WHEN n.status IN ('done', 'dropped', 'blocked') THEN n.status
                   WHEN EXISTS (
                       SELECT 1 FROM claims c
                       WHERE c.leaf_id = n.id
                         AND c.released_at IS NULL
                         AND c.expires_at > ?
                   ) THEN 'in_progress'
                   ELSE 'open'
               END
           ELSE NULL
       END AS effective_status
FROM nodes n
"""


def _normalize_actor(actor: Any) -> str:
    return require_text(actor, "actor", max_length=MAX_ACTOR_LENGTH, single_line=True)


def _normalize_event_labels(values: Any, *, field: str, max_length: int) -> tuple[str, ...]:
    if not isinstance(values, (list, tuple, set, frozenset)) or not values:
        raise TaskTreeError(
            ErrorCode.INVALID_ARGUMENT,
            f"{field} must be a non-empty collection of labels.",
            details={"field": field},
        )
    labels = [
        require_text(
            value,
            field,
            max_length=max_length,
            single_line=True,
        )
        for value in values
    ]
    if isinstance(values, (set, frozenset)):
        labels.sort()
    return tuple(dict.fromkeys(labels))


def _require_id(value: Any, field: str) -> str:
    text = require_text(value, field, max_length=MAX_ID_LENGTH, single_line=True)
    try:
        return str(uuid.UUID(text))
    except (ValueError, AttributeError, TypeError):
        raise TaskTreeError(
            ErrorCode.INVALID_ARGUMENT,
            f"{field} must be a valid UUID.",
            details={"field": field},
        ) from None


def _fold_title_filter(text: str) -> str:
    """Fold Unicode title-filter text for deterministic substring matching."""
    folded = unicodedata.normalize("NFKC", text).casefold()
    return unicodedata.normalize("NFKC", folded)


def _require_title_filter(value: Any, field: str = "title_contains") -> str | None:
    """Validate an optional single-line title substring filter."""
    if value is None:
        return None
    result = require_text(
        value,
        field,
        max_length=MAX_TITLE_LENGTH,
        single_line=True,
    )
    if any(unicodedata.category(char) in {"Cc", "Zl", "Zp"} for char in result):
        raise TaskTreeError(
            ErrorCode.INVALID_ARGUMENT,
            f"{field} must be a single line without control characters.",
            details={"field": field},
        )
    return result


def _encode_cursor(offset: int) -> str:
    payload = json.dumps({"offset": offset}, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def _decode_cursor(cursor: Any, field: str) -> int:
    if cursor is None:
        return 0
    if not isinstance(cursor, str) or not cursor:
        raise TaskTreeError(
            ErrorCode.INVALID_ARGUMENT,
            f"{field} is not a valid pagination cursor.",
            details={"field": field},
        )
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
    except (ValueError, UnicodeError, binascii.Error):
        raise TaskTreeError(
            ErrorCode.INVALID_ARGUMENT,
            f"{field} is not a valid pagination cursor.",
            details={"field": field},
        ) from None
    if (
        not isinstance(payload, dict)
        or set(payload) != {"offset"}
        or isinstance(payload["offset"], bool)
        or not isinstance(payload["offset"], int)
        or payload["offset"] < 0
    ):
        raise TaskTreeError(
            ErrorCode.INVALID_ARGUMENT,
            f"{field} is not a valid pagination cursor.",
            details={"field": field},
        )
    return payload["offset"]


def _encode_scoped_cursor(
    offset: int,
    *,
    scope: str,
    context: dict[str, Any],
) -> str:
    """Encode an offset that is only valid for one list view and query context."""
    payload = json.dumps(
        {"offset": offset, "scope": scope, "context": context},
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def _decode_scoped_cursor(
    cursor: Any,
    field: str,
    *,
    scope: str,
    context: dict[str, Any],
) -> int:
    """Decode a list cursor only when its view and normalized context match."""
    if cursor is None:
        return 0
    invalid_restart = (
        "Restart from the first page without cursor, and use only cursors "
        "returned by the same list operation."
    )
    invalid = not isinstance(cursor, str) or not cursor
    payload: Any = None
    if not invalid:
        try:
            padded = cursor + "=" * (-len(cursor) % 4)
            payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
        except (ValueError, UnicodeError, binascii.Error):
            invalid = True
    if (
        invalid
        or not isinstance(payload, dict)
        or set(payload) != {"offset", "scope", "context"}
        or isinstance(payload["offset"], bool)
        or not isinstance(payload["offset"], int)
        or payload["offset"] < 0
        or not isinstance(payload["scope"], str)
        or not isinstance(payload["context"], dict)
    ):
        raise TaskTreeError(
            ErrorCode.INVALID_ARGUMENT,
            f"{field} is not a valid pagination cursor.",
            hint=invalid_restart,
            details={"field": field},
        ) from None
    if payload["scope"] != scope:
        raise TaskTreeError(
            ErrorCode.INVALID_ARGUMENT,
            f"{field} belongs to a different list view. Restart without cursor.",
            hint=(
                "Use a cursor returned by the same list operation, or restart "
                "from the first page without cursor."
            ),
            details={"field": field},
        )
    if payload["context"] != context:
        raise TaskTreeError(
            ErrorCode.INVALID_ARGUMENT,
            f"{field} belongs to a different query context. Restart without cursor.",
            hint=(
                "Repeat the same filters, query and target, or restart from the "
                "first page without cursor."
            ),
            details={"field": field},
        )
    return payload["offset"]


def _section(
    items: list[dict[str, Any]],
    has_more: bool,
    next_offset: int,
    *,
    scope: str,
    context: dict[str, Any],
) -> dict[str, Any]:
    return {
        "items": items,
        "truncated": has_more,
        "next_cursor": (
            _encode_scoped_cursor(next_offset, scope=scope, context=context) if has_more else None
        ),
    }


def _content_sha256(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _request_sha256(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _make_snippet(text: str, query: str, max_length: int = MAX_SEARCH_SNIPPET_LENGTH) -> str:
    """Return a bounded single-line excerpt around the first match."""

    normalized = " ".join(text.split())
    if not normalized:
        return ""
    folded = normalized.casefold()
    at = folded.find(query.casefold())
    if at < 0:
        at = 0
    if len(normalized) <= max_length:
        return normalized
    # Case-folding can change length for a few scripts; the snippet remains an
    # excerpt, not a byte-accurate offset, so clamp the search position first.
    at = min(at, len(normalized))
    context = max(0, (max_length - len(query)) // 2)
    start = max(0, at - context)
    end = min(len(normalized), start + max_length)
    if end - start < max_length:
        start = max(0, end - max_length)
    excerpt = normalized[start:end]
    if start > 0:
        excerpt = "…" + excerpt[1:]
    if end < len(normalized):
        excerpt = excerpt[:-1] + "…"
    return excerpt


def _markdown_atx_heading(rest: str) -> tuple[int, str] | None:
    """Parse one up-to-three-space-indented ATX heading candidate."""

    hashes = len(rest) - len(rest.lstrip("#"))
    if not 1 <= hashes <= 6:
        return None
    after = rest[hashes:]
    if after and after[0] not in " \t":
        return None
    title = after.strip(" \t")
    if title.endswith("#"):
        without_closing = title.rstrip("#").rstrip(" \t")
        if not without_closing or title[len(without_closing) : len(without_closing) + 1] in {
            " ",
            "\t",
        }:
            title = without_closing
    return hashes, title


def _markdown_setext_underline(line: str) -> int | None:
    """Return the heading level of a Setext underline, or ``None``."""

    indent = len(line) - len(line.lstrip(" "))
    if indent > 3:
        return None
    rest = line[indent:].rstrip(" \t")
    if not rest or rest[0] not in "=-" or rest != rest[0] * len(rest):
        return None
    return 1 if rest[0] == "=" else 2


def _markdown_paragraph_text(line: str) -> str | None:
    """Return one possible single-line paragraph, excluding obvious block syntax."""

    indent = len(line) - len(line.lstrip(" "))
    if indent > 3:
        return None
    text = line[indent:].strip(" \t")
    if not text or text.startswith(">"):
        return None
    if text[0] in "-+*" and (len(text) == 1 or text[1] in " \t"):
        return None
    if text[0] in "0123456789":
        digits = 0
        while digits < len(text) and text[digits] in "0123456789":
            digits += 1
        if (
            1 <= digits <= 9
            and digits < len(text)
            and text[digits] in ".)"
            and (digits + 1 == len(text) or text[digits + 1] in " \t")
        ):
            return None
    compact = text.replace(" ", "").replace("\t", "")
    if len(compact) >= 3 and compact[0] in "*_-" and compact == compact[0] * len(compact):
        return None
    return text


def _markdown_outline_headings(lines: list[str]) -> list[dict[str, Any]]:
    """Return bounded ATX and single-line Setext headings outside fences.

    This is a deliberately small structural preview, not a Markdown parser.
    Indented code, fenced code, blockquotes, list items, thematic breaks and
    multi-line Setext headings are not included. Setext headings use the source
    text line as ``line_no``; titles remain bounded plain text rather than
    rendered inline Markdown. Each heading's ``parent_line_no`` points to the
    nearest preceding heading with a lower level in the full heading structure
    (or ``None``); it is not changed by level filtering or paging. Each
    heading's inclusive ``section_end_line`` closes immediately before the next
    heading at the same or a higher level, or at the document's final logical
    line when no such heading follows.
    """

    headings: list[dict[str, Any]] = []
    fence_char: str | None = None
    fence_length = 0
    paragraph_open = False
    pending_title: str | None = None
    pending_line_no: int | None = None
    for line_no, line in enumerate(lines, start=1):
        indent = len(line) - len(line.lstrip(" "))
        if indent > 3:
            paragraph_open = False
            pending_title = None
            continue
        rest = line[indent:]
        if fence_char is not None:
            run = len(rest) - len(rest.lstrip(fence_char))
            if (
                run >= fence_length
                and rest[:run] == fence_char * run
                and not rest[run:].strip(" \t")
            ):
                fence_char = None
                fence_length = 0
            paragraph_open = False
            pending_title = None
            continue
        if rest.startswith(("```", "~~~")):
            marker = rest[0]
            run = len(rest) - len(rest.lstrip(marker))
            remainder = rest[run:]
            if not (marker == "`" and "`" in remainder):
                fence_char = marker
                fence_length = run
                paragraph_open = False
                pending_title = None
                continue
        atx = _markdown_atx_heading(rest)
        if atx is not None:
            level, title = atx
            headings.append(
                {
                    "line_no": line_no,
                    "level": level,
                    "title": _make_snippet(title, ""),
                }
            )
            paragraph_open = False
            pending_title = None
            continue
        underline_level = _markdown_setext_underline(line)
        if underline_level is not None:
            if paragraph_open and pending_title is not None:
                assert pending_line_no is not None
                headings.append(
                    {
                        "line_no": pending_line_no,
                        "level": underline_level,
                        "title": _make_snippet(pending_title, ""),
                    }
                )
            paragraph_open = False
            pending_title = None
            continue
        paragraph_text = _markdown_paragraph_text(line)
        if paragraph_text is None:
            paragraph_open = False
            pending_title = None
        elif not paragraph_open:
            paragraph_open = True
            pending_title = paragraph_text
            pending_line_no = line_no
        else:
            # A Setext underline after a multi-line paragraph is deliberately
            # outside this bounded preview; only the first line opened it.
            pending_title = None
    open_sections: list[dict[str, Any]] = []
    for heading in headings:
        while open_sections and open_sections[-1]["level"] >= heading["level"]:
            open_sections.pop()["section_end_line"] = heading["line_no"] - 1
        heading["parent_line_no"] = open_sections[-1]["line_no"] if open_sections else None
        open_sections.append(heading)
    for heading in open_sections:
        heading["section_end_line"] = len(lines)
    return headings


class TaskTree:
    """Single-project task-tree service bound to one actor identity."""

    def __init__(self, db: Database, *, actor: str, clock: Clock | None = None) -> None:
        self.db = db
        self.actor = _normalize_actor(actor)
        self.clock: Clock = clock if clock is not None else SystemClock()

    # ------------------------------------------------------------------
    # Lifecycle and connection helpers
    # ------------------------------------------------------------------

    @classmethod
    def initialize(
        cls,
        workspace: str | Path,
        *,
        actor: str,
        project_name: str | None = None,
        clock: Clock | None = None,
        busy_timeout_ms: int = DEFAULT_BUSY_TIMEOUT_MS,
    ) -> dict[str, Any]:
        """Create a workspace database and a trunk, idempotently."""

        actor_value = _normalize_actor(actor)
        explicit_name = (
            None
            if project_name is None
            else require_text(
                project_name,
                "project_name",
                max_length=MAX_PROJECT_NAME_LENGTH,
                single_line=True,
            )
        )
        timeout = require_int(busy_timeout_ms, "busy_timeout_ms", minimum=0, maximum=600_000)
        clock_obj: Clock = clock if clock is not None else SystemClock()
        _, now = cls._now_from_clock(clock_obj)

        ws = Path(workspace)
        if ws.exists() and not ws.is_dir():
            raise TaskTreeError(
                ErrorCode.INVALID_ARGUMENT,
                "workspace must be a directory.",
                details={"field": "workspace"},
            )
        try:
            ws.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise TaskTreeError(
                ErrorCode.STORAGE_ERROR, "Workspace directory could not be created."
            ) from exc
        if not ws.is_dir():
            raise TaskTreeError(
                ErrorCode.INVALID_ARGUMENT,
                "workspace must be a directory.",
                details={"field": "workspace"},
            )

        db_path = workspace_db_path(ws)
        try:
            db_path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise TaskTreeError(
                ErrorCode.STORAGE_ERROR, "Workspace directory could not be created."
            ) from exc

        db = Database.open(db_path, now=now, busy_timeout_ms=timeout)
        tree = cls(db, actor=actor_value, clock=clock_obj)
        try:
            if project_name is None:
                derived = db_path.resolve().parent.parent.name or "task-tree"
                name = require_text(
                    derived[:MAX_PROJECT_NAME_LENGTH],
                    "project_name",
                    max_length=MAX_PROJECT_NAME_LENGTH,
                    single_line=True,
                )
            else:
                name = explicit_name
            with db.write_tx() as conn:
                existing = conn.execute(
                    "SELECT id, name, root_node_id, created_at FROM projects ORDER BY created_at, id LIMIT 1"
                ).fetchone()
                if existing is not None:
                    return {
                        "project": dict(existing),
                        "schema_version": db.schema_version(),
                        "already_initialized": True,
                    }
                project_id = str(uuid.uuid4())
                root_id = str(uuid.uuid4())
                conn.execute(
                    "INSERT INTO projects(id, name, root_node_id, created_at) VALUES (?, ?, ?, ?)",
                    (project_id, name, root_id, now),
                )
                conn.execute(
                    """
                    INSERT INTO nodes(
                        id, project_id, parent_id, kind, title, brief,
                        fence_seq, revision, created_by, created_at, updated_at
                    ) VALUES (?, ?, NULL, 'branch', ?, '', 0, 1, ?, ?, ?)
                    """,
                    (root_id, project_id, name, actor_value, now, now),
                )
                tree._event(
                    conn,
                    project_id,
                    "project.initialized",
                    "project",
                    project_id,
                    {"name": name, "root_node_id": root_id},
                    now,
                )
                return {
                    "project": {
                        "id": project_id,
                        "name": name,
                        "root_node_id": root_id,
                        "created_at": now,
                    },
                    "schema_version": db.schema_version(),
                    "already_initialized": False,
                }
        finally:
            tree.close()

    @classmethod
    def open(
        cls,
        db_path: str | Path,
        *,
        actor: str,
        clock: Clock | None = None,
        busy_timeout_ms: int = DEFAULT_BUSY_TIMEOUT_MS,
    ) -> TaskTree:
        """Open an initialized workspace database and run pending migrations."""

        actor_value = _normalize_actor(actor)
        timeout = require_int(busy_timeout_ms, "busy_timeout_ms", minimum=0, maximum=600_000)
        clock_obj: Clock = clock if clock is not None else SystemClock()
        _, now = cls._now_from_clock(clock_obj)
        db = Database.open(db_path, now=now, busy_timeout_ms=timeout)
        tree = cls(db, actor=actor_value, clock=clock_obj)
        try:
            with db.read_tx() as conn:
                row = conn.execute("SELECT id FROM projects LIMIT 1").fetchone()
                if row is None:
                    raise TaskTreeError(
                        ErrorCode.NOT_FOUND,
                        "No project is initialized in this workspace. Run tree initialize first.",
                    )
            return tree
        except BaseException:
            tree.close()
            raise

    def close(self) -> None:
        self.db.close()

    def __enter__(self) -> TaskTree:
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        self.close()

    @staticmethod
    def _now_from_clock(clock: Clock) -> tuple[Any, str]:
        now_dt = normalize_utc(clock.now())
        return now_dt, format_time(now_dt)

    def _now_pair(self) -> tuple[Any, str]:
        return self._now_from_clock(self.clock)

    def _project(self, conn: Any) -> dict[str, Any]:
        row = conn.execute(
            "SELECT id, name, root_node_id, created_at FROM projects ORDER BY created_at, id LIMIT 1"
        ).fetchone()
        if row is None:
            raise TaskTreeError(ErrorCode.NOT_FOUND, "No project is initialized in this workspace.")
        return dict(row)

    def _event(
        self,
        conn: Any,
        project_id: str,
        event_type: str,
        entity_type: str,
        entity_id: str,
        payload: dict[str, Any],
        now: str,
    ) -> None:
        conn.execute(
            """
            INSERT INTO events(project_id, type, actor, entity_type, entity_id, payload_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                project_id,
                event_type,
                self.actor,
                entity_type,
                entity_id,
                json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
                now,
            ),
        )

    def _node_row(self, conn: Any, node_id: str, now: str) -> Any:
        row = conn.execute(_NODE_SELECT + " WHERE n.id = ?", (now, node_id)).fetchone()
        if row is None:
            raise TaskTreeError(
                ErrorCode.NOT_FOUND,
                "Node was not found.",
                details={"entity": "node", "id": node_id},
            )
        return row

    @staticmethod
    def _latest_leaf_finish_times(
        conn: Any, project_id: str, node_id: str | None = None
    ) -> dict[str, str]:
        """Return only each leaf's latest terminal event timestamp.

        Finish receipts retain their event timestamp, while the event payload
        contains claim credentials and an optional private closing note. Read
        models therefore project ``created_at`` alone and never parse or return
        the payload. Reopening followed by another finish selects the newer
        event by append sequence; callers still decide whether the node is
        currently terminal.
        """

        sql = """
            SELECT entity_id, created_at
            FROM events
            WHERE seq IN (
                SELECT MAX(seq)
                FROM events
                WHERE project_id = ?
                  AND entity_type = 'node'
                  AND type = 'leaf.finished'
        """
        params: tuple[str, ...] = (project_id,)
        if node_id is not None:
            sql += " AND entity_id = ?"
            params += (node_id,)
        sql += " GROUP BY entity_id)"
        return {
            event["entity_id"]: event["created_at"]
            for event in conn.execute(sql, params).fetchall()
        }

    @staticmethod
    def _node_dict(row: Any) -> dict[str, Any]:
        kind = row["kind"]
        source = None
        if kind == "leaf":
            source = {
                "origin": row["origin"],
                "document_id": row["source_doc_id"],
                "revision_no": row["source_revision"],
                "anchor": row["source_anchor"],
            }
        return {
            "id": row["id"],
            "project_id": row["project_id"],
            "parent_id": row["parent_id"],
            "kind": kind,
            "title": row["title"],
            "brief": row["brief"],
            "done_criteria": row["done_criteria"],
            "status": row["status"],
            "effective_status": row["effective_status"],
            "blocked_reason": row["blocked_reason"],
            "origin": row["origin"],
            "source": source,
            "revision": row["revision"],
            "archived_at": row["archived_at"],
            "promoted_at": row["promoted_at"],
            "created_by": row["created_by"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    @staticmethod
    def _is_archived(conn: Any, node_id: str) -> bool:
        row = conn.execute(
            """
            WITH RECURSIVE ancestors(id, parent_id, archived_at) AS (
                SELECT id, parent_id, archived_at FROM nodes WHERE id = ?
                UNION ALL
                SELECT p.id, p.parent_id, p.archived_at
                FROM nodes p JOIN ancestors a ON p.id = a.parent_id
            )
            SELECT 1 FROM ancestors WHERE archived_at IS NOT NULL LIMIT 1
            """,
            (node_id,),
        ).fetchone()
        return row is not None

    @staticmethod
    def _ancestor_briefs(conn: Any, parent_id: str | None) -> list[dict[str, Any]]:
        if parent_id is None:
            return []
        rows = conn.execute(
            """
            WITH RECURSIVE chain(id, parent_id, kind, title, archived_at, depth) AS (
                SELECT id, parent_id, kind, title, archived_at, 0 FROM nodes WHERE id = ?
                UNION ALL
                SELECT p.id, p.parent_id, p.kind, p.title, p.archived_at, chain.depth + 1
                FROM nodes p JOIN chain ON p.id = chain.parent_id
            )
            SELECT c.id AS ancestor_id, c.kind AS ancestor_kind,
                   c.title AS ancestor_title, c.archived_at AS ancestor_archived_at,
                   d.id, d.node_id, d.role, d.created_by, d.created_at,
                   r.revision_no, r.title, r.content_sha256,
                   r.created_at AS revision_created_at
            FROM chain c
            LEFT JOIN documents d ON d.node_id = c.id AND d.role = 'summary'
            LEFT JOIN document_revisions r ON r.document_id = d.id
                 AND r.revision_no = (
                     SELECT MAX(revision_no) FROM document_revisions WHERE document_id = d.id
                 )
            ORDER BY c.depth DESC
            """,
            (parent_id,),
        ).fetchall()
        return [
            {
                "id": row["ancestor_id"],
                "kind": row["ancestor_kind"],
                "title": row["ancestor_title"],
                "archived_at": row["ancestor_archived_at"],
                "summary_document": (
                    None if row["id"] is None else TaskTree._document_metadata(row)
                ),
            }
            for row in rows
        ]

    @staticmethod
    def _document_metadata(document: Any) -> dict[str, Any]:
        return {
            "id": document["id"],
            "node_id": document["node_id"],
            "role": document["role"],
            "title": document["title"],
            "current_revision": document["revision_no"],
            "content_sha256": document["content_sha256"],
            "created_by": document["created_by"],
            "created_at": document["created_at"],
            "revision_created_at": document["revision_created_at"],
        }

    def _require_branch(self, conn: Any, node_id: str, now: str) -> Any:
        row = self._node_row(conn, node_id, now)
        if row["kind"] != "branch":
            raise TaskTreeError(
                ErrorCode.INVALID_NODE_KIND,
                "This operation requires a branch node.",
                details={"node_id": node_id, "kind": row["kind"], "expected": "branch"},
            )
        if self._is_archived(conn, node_id):
            raise TaskTreeError(
                ErrorCode.ARCHIVED,
                "The branch is archived; restore it before making changes.",
                details={"node_id": node_id},
            )
        return row

    def _require_leaf_unarchived(self, conn: Any, leaf_id: str, now: str) -> Any:
        row = self._node_row(conn, leaf_id, now)
        if row["kind"] != "leaf":
            raise TaskTreeError(
                ErrorCode.INVALID_NODE_KIND,
                "This operation requires a leaf node.",
                details={"node_id": leaf_id, "kind": row["kind"], "expected": "leaf"},
            )
        if self._is_archived(conn, leaf_id):
            raise TaskTreeError(
                ErrorCode.ARCHIVED,
                "The leaf's branch is archived; restore it before making changes.",
                details={"node_id": leaf_id},
            )
        return row

    @staticmethod
    def _claim_dict(row: Any) -> dict[str, Any]:
        return {
            "claim_id": row["id"],
            "leaf_id": row["leaf_id"],
            "actor": row["actor"],
            "fence": row["fence"],
            "lease_seconds": row["lease_seconds"],
            "acquired_at": row["acquired_at"],
            "last_renewed_at": row["last_renewed_at"],
            "expires_at": row["expires_at"],
            "released_at": row["released_at"],
            "release_reason": row["release_reason"],
        }

    @staticmethod
    def _doc_result(doc_row: Any, revision_row: Any) -> dict[str, Any]:
        return {
            "document": {
                "id": doc_row["id"],
                "node_id": doc_row["node_id"],
                "role": doc_row["role"],
                "created_by": doc_row["created_by"],
                "created_at": doc_row["created_at"],
            },
            "revision": {
                "id": revision_row["id"],
                "revision_no": revision_row["revision_no"],
                "title": revision_row["title"],
                "content_sha256": revision_row["content_sha256"],
                "note": revision_row["note"],
                "created_by": revision_row["created_by"],
                "created_at": revision_row["created_at"],
            },
        }

    # ------------------------------------------------------------------
    # Reads
    # ------------------------------------------------------------------

    def tree_overview(
        self,
        *,
        branch_id: str | None = None,
        max_depth: int = DEFAULT_OVERVIEW_DEPTH,
        limit: int = DEFAULT_OVERVIEW_LIMIT,
        cursor: str | None = None,
        include_archived: bool = False,
        dormant_after_days: int = DEFAULT_DORMANT_AFTER_DAYS,
        sort: str = "created",
        leaf_statuses: list[str] | tuple[str, ...] | set[str] | frozenset[str] | None = None,
    ) -> dict[str, Any]:
        """Read a bounded tree overview, with optional filters and sibling ordering.

        ``created`` keeps the stable creation-order traversal. ``recent`` orders
        siblings by their whole subtree's latest activity, descending, and keeps
        creation order for ties. The sort mode is bound into continuation cursors.
        Each returned node carries ``subtree_leaf_status_counts`` for its whole
        visible descendant subtree, independent of depth and pagination. Archived
        subtrees are omitted unless ``include_archived`` is true, including when
        rolling progress into a visible ancestor.
        ``scope_leaf_status_counts`` is the same whole-visible-subtree summary for
        the scope root (the project root or focused branch), even when depth,
        pagination, or ``leaf_statuses`` leaves that root or its leaves out of the
        returned page.

        ``leaf_statuses`` keeps only nodes whose whole visible subtree contains at
        least one leaf in any selected effective status. It filters the returned
        node view, including its top-level ``leaf_status_counts``, before paging;
        each returned node's ``subtree_leaf_status_counts`` still describes its
        whole visible subtree. Depth truncation reflects matching children only,
        and normalized statuses are bound into continuation cursors.
        """
        branch_key = _require_id(branch_id, "branch_id") if branch_id is not None else None
        # A focused branch carries depth zero for itself; the whole-project
        # overview must still expand at least the trunk's immediate children.
        depth_limit = require_int(
            max_depth,
            "max_depth",
            minimum=0 if branch_key is not None else 1,
            maximum=MAX_OVERVIEW_DEPTH,
        )
        page_limit = require_int(limit, "limit", minimum=1, maximum=MAX_OVERVIEW_LIMIT)
        include_archived = require_bool(include_archived, "include_archived")
        dormant_days = require_int(
            dormant_after_days,
            "dormant_after_days",
            minimum=1,
            maximum=MAX_DORMANT_AFTER_DAYS,
        )
        sort_value = require_choice(sort, "sort", ("created", "recent"))
        selected_statuses: tuple[str, ...] = ()
        if leaf_statuses is not None:
            if not isinstance(leaf_statuses, (list, tuple, set, frozenset)) or not leaf_statuses:
                raise TaskTreeError(
                    ErrorCode.INVALID_ARGUMENT,
                    "leaf_statuses must be a non-empty list containing: "
                    + ", ".join(LEAF_STATUSES)
                    + ".",
                    details={"field": "leaf_statuses"},
                )
            chosen_statuses = {
                require_choice(value, "leaf_statuses", LEAF_STATUSES) for value in leaf_statuses
            }
            selected_statuses = tuple(item for item in LEAF_STATUSES if item in chosen_statuses)
        cursor_context = {
            "branch_id": branch_key,
            "max_depth": depth_limit,
            "include_archived": include_archived,
            "dormant_after_days": dormant_days,
            "sort": sort_value,
            "leaf_statuses": list(selected_statuses),
        }
        offset = _decode_scoped_cursor(
            cursor,
            "cursor",
            scope="tree_overview",
            context=cursor_context,
        )

        with self.db.read_tx() as conn:
            now_dt, now = self._now_pair()
            project = self._project(conn)
            rows = conn.execute(
                _NODE_SELECT + " WHERE n.project_id = ? ORDER BY n.created_at, n.rowid",
                (now, project["id"]),
            ).fetchall()
            by_id = {row["id"]: row for row in rows}
            root = by_id.get(project["root_node_id"])
            if root is None:
                raise TaskTreeError(
                    ErrorCode.STORAGE_ERROR,
                    "The project trunk is missing from the workspace database.",
                )
            children: dict[str, list[Any]] = {}
            for row in rows:
                if row["parent_id"] is not None:
                    children.setdefault(row["parent_id"], []).append(row)

            archived_cache: dict[str, bool] = {}

            def row_is_archived(node_id: str) -> bool:
                if node_id in archived_cache:
                    return archived_cache[node_id]
                trail: list[str] = []
                current: str | None = node_id
                archived = False
                while current is not None:
                    if current in archived_cache:
                        archived = archived_cache[current]
                        break
                    trail.append(current)
                    current_row = by_id[current]
                    if current_row["archived_at"] is not None:
                        archived = True
                        break
                    current = current_row["parent_id"]
                for visited in trail:
                    archived_cache[visited] = archived
                return archived

            scope = root
            if branch_key is not None:
                selected = by_id.get(branch_key)
                if selected is None:
                    raise TaskTreeError(
                        ErrorCode.NOT_FOUND,
                        "Node was not found.",
                        details={"entity": "node", "id": branch_key},
                    )
                if selected["kind"] != "branch":
                    raise TaskTreeError(
                        ErrorCode.INVALID_NODE_KIND,
                        "branch_id must refer to a branch node.",
                        details={
                            "field": "branch_id",
                            "node_id": branch_key,
                            "kind": selected["kind"],
                            "expected": "branch",
                        },
                    )
                if not include_archived and row_is_archived(branch_key):
                    raise TaskTreeError(
                        ErrorCode.ARCHIVED,
                        "The branch is archived. Re-read with include_archived=true to view its subtree.",
                        details={"node_id": branch_key},
                    )
                scope = selected

            # Activity is folded from the whole subtree, not just the visible
            # page, so a branch with recent work below max_depth is not dormant.
            direct_activity: dict[str, str] = {row["id"]: row["updated_at"] for row in rows}
            active_direct: dict[str, bool] = {row["id"]: False for row in rows}
            active_claims: dict[str, dict[str, str]] = {}

            def observe(node_id: str | None, value: str | None) -> None:
                if node_id in direct_activity and value and value > direct_activity[node_id]:
                    direct_activity[node_id] = value

            for record in conn.execute(
                """
                SELECT c.leaf_id, c.actor, c.acquired_at, c.last_renewed_at, c.released_at, c.expires_at
                FROM claims c JOIN nodes n ON n.id = c.leaf_id
                WHERE n.project_id = ?
                """,
                (project["id"],),
            ):
                for column in ("acquired_at", "last_renewed_at", "released_at"):
                    observe(record["leaf_id"], record[column])
                if record["released_at"] is None and record["expires_at"] > now:
                    active_direct[record["leaf_id"]] = True
                    active_claims[record["leaf_id"]] = {
                        "actor": record["actor"],
                        "expires_at": record["expires_at"],
                    }
            for record in conn.execute(
                """
                SELECT d.node_id, r.created_at
                FROM document_revisions r
                JOIN documents d ON d.id = r.document_id
                JOIN nodes n ON n.id = d.node_id
                WHERE n.project_id = ?
                """,
                (project["id"],),
            ):
                observe(record["node_id"], record["created_at"])
            for record in conn.execute(
                """
                SELECT o.node_id, o.created_at
                FROM outputs o JOIN nodes n ON n.id = o.node_id
                WHERE n.project_id = ?
                """,
                (project["id"],),
            ):
                observe(record["node_id"], record["created_at"])
            for record in conn.execute(
                """
                SELECT s.target_node_id, s.source_node_id, s.created_at
                FROM sediments s JOIN nodes n ON n.id = s.target_node_id
                WHERE n.project_id = ?
                """,
                (project["id"],),
            ):
                observe(record["target_node_id"], record["created_at"])
                observe(record["source_node_id"], record["created_at"])

            order: list[Any] = []
            stack = [scope]
            while stack:
                item = stack.pop()
                order.append(item)
                stack.extend(children.get(item["id"], []))
            subtree_activity = dict(direct_activity)
            subtree_active = dict(active_direct)
            for item in reversed(order):
                parent = item["parent_id"]
                if parent is not None:
                    if subtree_activity[item["id"]] > subtree_activity[parent]:
                        subtree_activity[parent] = subtree_activity[item["id"]]
                    if subtree_active[item["id"]]:
                        subtree_active[parent] = True

            # Progress follows the same whole-subtree rule for every returned
            # node, independent of max_depth and paging. Archived subtrees are
            # omitted unless explicitly requested and never roll up into a
            # visible ancestor.
            subtree_counts = {row["id"]: {status: 0 for status in LEAF_STATUSES} for row in rows}
            for item in reversed(order):
                if not include_archived and row_is_archived(item["id"]):
                    continue
                item_counts = subtree_counts[item["id"]]
                if item["kind"] == "leaf":
                    item_counts[item["effective_status"]] += 1
                parent = item["parent_id"]
                if parent is not None and parent in subtree_counts:
                    parent_counts = subtree_counts[parent]
                    for status in LEAF_STATUSES:
                        parent_counts[status] += item_counts[status]

            if sort_value == "recent":
                for parent_id, siblings in children.items():
                    children[parent_id] = sorted(
                        siblings,
                        key=lambda child: subtree_activity.get(child["id"], ""),
                        reverse=True,
                    )

            def matches_status_filter(node_id: str) -> bool:
                return not selected_statuses or any(
                    subtree_counts[node_id][status] > 0 for status in selected_statuses
                )

            counts = {status: 0 for status in LEAF_STATUSES}
            scoped: list[tuple[Any, int]] = []
            queue: deque[tuple[Any, int]] = deque([(scope, 0)])
            depth_truncated = False
            while queue:
                row, depth = queue.popleft()
                if not include_archived and row["archived_at"] is not None:
                    continue
                if not matches_status_filter(row["id"]):
                    continue
                scoped.append((row, depth))
                if row["kind"] == "leaf":
                    counts[row["effective_status"]] += 1
                child_rows = children.get(row["id"], [])
                if row["kind"] == "branch" and depth < depth_limit:
                    for child in child_rows:
                        if not include_archived and child["archived_at"] is not None:
                            continue
                        if matches_status_filter(child["id"]):
                            queue.append((child, depth + 1))
                elif row["kind"] == "branch" and any(
                    (include_archived or c["archived_at"] is None)
                    and matches_status_filter(c["id"])
                    for c in child_rows
                ):
                    depth_truncated = True

            dormant_threshold = timedelta(days=dormant_days)

            page = scoped[offset : offset + page_limit]
            has_more = offset + len(page) < len(scoped)
            items: list[dict[str, Any]] = []
            for row, depth in page:
                visible_children = [
                    c
                    for c in children.get(row["id"], [])
                    if include_archived or c["archived_at"] is None
                ]
                last_activity = subtree_activity.get(row["id"]) or None
                dormant = False
                if (
                    row["kind"] == "branch"
                    and row["parent_id"] is not None
                    and not row_is_archived(row["id"])
                    and not subtree_active.get(row["id"], False)
                    and last_activity is not None
                ):
                    dormant = now_dt - parse_time(last_activity) >= dormant_threshold
                items.append(
                    {
                        "id": row["id"],
                        "parent_id": row["parent_id"],
                        "kind": row["kind"],
                        "title": row["title"],
                        "effective_status": row["effective_status"],
                        "depth": depth,
                        "child_count": len(visible_children),
                        "revision": row["revision"],
                        "archived": row_is_archived(row["id"]),
                        "dormant": dormant,
                        "last_activity_at": last_activity,
                        "active_claim": active_claims.get(row["id"]),
                        "subtree_leaf_status_counts": subtree_counts[row["id"]],
                    }
                )
            reasons: list[str] = []
            if depth_truncated:
                reasons.append("max_depth")
            if has_more:
                reasons.append("max_nodes")
            next_cursor = (
                _encode_scoped_cursor(
                    offset + len(page),
                    scope="tree_overview",
                    context=cursor_context,
                )
                if has_more
                else None
            )
            return {
                "project": project,
                "schema_version": self.db.schema_version(),
                "branch_id": branch_key,
                "nodes": items,
                "leaf_status_counts": counts,
                "scope_leaf_status_counts": dict(subtree_counts[scope["id"]]),
                "total_visible_nodes": len(scoped),
                "truncated": bool(reasons),
                "truncated_reasons": reasons,
                "next_cursor": next_cursor,
                "limit": page_limit,
                "max_depth": depth_limit,
                "include_archived": include_archived,
                "dormant_after_days": dormant_days,
                "sort": sort_value,
                "leaf_statuses": list(selected_statuses),
            }

    def leaf_list(
        self,
        *,
        status: str | None = None,
        statuses: list[str] | tuple[str, ...] | set[str] | frozenset[str] | None = None,
        claimed_by: str | None = None,
        claimed: bool = False,
        unclaimed: bool = False,
        claimable: bool = False,
        branch_id: str | None = None,
        title_contains: str | None = None,
        parent_title_contains: str | None = None,
        created_since: str | None = None,
        created_before: str | None = None,
        updated_since: str | None = None,
        updated_before: str | None = None,
        closed_since: str | None = None,
        closed_before: str | None = None,
        lease_expires_before: str | None = None,
        limit: int = DEFAULT_LEAF_LIST_LIMIT,
        cursor: str | None = None,
        include_archived: bool = False,
        sort: str = "created",
        include_details: bool = False,
        include_ancestor_path: bool = False,
    ) -> dict[str, Any]:
        """List leaves matching effective work-queue filters as compact summaries by default.

        Effective status and active claims are derived from the current lease at
        read time. Filters are AND-combined. claimed=True keeps only leaves with
        an unexpired, unreleased claim at the read instant; false disables the
        filter and does not forbid a claim. claimed=True and unclaimed=True
        cannot be combined. Neither option changes any claim. unclaimed=True keeps only leaves
        without an unexpired, unreleased claim; false disables that filter and
        does not require a claim. claimable=True keeps only non-archived leaves
        whose current effective_status is open, matching the state required by
        leaf_claim without reserving or claiming them. It excludes archived leaves
        even with include_archived=True, while false disables this filter and
        does not require an open status. Results keep stable creation order by default;
        sort="created_desc" orders filtered leaves by their own stored created_at
        descending so the newest leaves come first, while equal timestamps
        preserve creation order rather than reversing ties. sort="updated" orders
        the filtered leaves by their own latest
        update, descending, preserving creation order for ties. sort="updated_asc"
        uses the same own-update timestamp ascending so the least recently updated
        filtered leaves come first; equal timestamps preserve creation order, and
        being oldest does not imply open, unclaimed or actionable.
        sort="title" orders
        the filtered leaves ascending by the Unicode code-point order of each leaf
        title folded with NFKC, casefold and a final NFKC; equal folded keys
        preserve creation order. It does not trim titles or use locale-aware,
        pinyin or numeric-natural ordering, and returns the original titles.
        sort="parent_title" groups the filtered leaves ascending by the same
        Unicode code-point order of their direct parent branch's current title
        folded with NFKC, casefold and a final NFKC. Leaves whose folded parent
        titles are equal share a group, with creation order preserved inside
        each group and for ties. Parent titles are not trimmed or rewritten,
        ordering is not locale-aware, pinyin-based or numeric-natural, and the
        ancestor above the direct parent does not participate.
        sort="closed" puts currently terminal leaves with closed_at first,
        descending by that finish time, and leaves without closed_at afterwards;
        sort="closed_asc" uses the same ordering with dated leaves ascending,
        so the earliest current finish comes first and leaves without closed_at
        still follow. For either direction ties and the trailing order preserve
        creation order; the ascending direction is not a reversal of those tie
        groups. sort="lease_expires_asc" puts leaves with an active claim at the
        read instant first, ascending by that claim's expiry, so the soonest
        current expiry comes first. Leaves without an active claim, including
        unclaimed, released or expired claims, follow in creation order. Ties
        preserve creation order; the trailing group is not reversed. Only the
        current active claim is considered, and this view does not renew, extend,
        release or otherwise alter any claim or guarantee action before expiry.
        Sorting happens before pagination. Each sort is a
        read-only view and writes no events. Every item includes parent_title, the
        current title of its direct parent branch, so an opaque parent_id does not
        require a separate node_get lookup when choosing work. Every item also
        includes created_at verbatim as the leaf's stored creation timestamp. It is
        immutable, independent of updates, claims, finish receipts or parent title
        changes, and is not derived from the current read clock. It remains in the
        compact summary without include_details and does not change sorting,
        filtering, counts or cursor binding.
        Optional title_contains keeps leaves whose own title contains the text as
        one contiguous substring after Unicode NFKC normalization, casefold and a
        final NFKC normalization for canonical ordering;
        it does not search parent titles, briefs or other fields, split whitespace
        into terms, or normalize internal whitespace. Leading and trailing
        whitespace is stripped for matching and echoed trimmed in filters;
        after trimming, the value must be one line without control or line-
        separator characters. Two texts are equivalent for this filter only when
        their final folds are equal, not for every case or compatibility variant.
        Case equivalence is defined by that default Unicode fold, not
        language-specific rules such as dotless i.
        Optional parent_title_contains applies the same trimming, strict single-line
        validation, Unicode fold and contiguous-substring matching to the current
        title of the leaf's direct parent branch. It does not search ancestors,
        leaf titles, briefs or other fields. The echoed filters value is trimmed,
        while the cursor binds its final fold. AND-combines with every other
        filter, including title_contains and branch_id, before sorting,
        pagination and status_counts. Renaming the direct parent changes which
        leaves a subsequent read matches; the cursor binds only this query.
        Optional created_since (inclusive) and created_before (exclusive) restrict
        each leaf's own stored created_at to a half-open UTC window. Both bounds must
        be ISO 8601 timestamps with explicit UTC offsets. Inputs are truncated to
        milliseconds before comparison and echoed normalized to UTC at millisecond
        precision. Equal bounds select no leaves; a lower bound later than the upper
        bound is rejected. Either bound alone excludes every leaf outside its bound
        and may combine with every other filter. The bounds use the immutable stored
        creation timestamp, not the read clock, updates, claim activity or finish
        receipts, and never alter stored times. The query is read-only and does not
        change creation-order sorting or pagination except by selecting the matching
        leaves before sorting, counting and paging.
        Cursors are bound to this list view and its normalized filters; reuse them
        only with the same effective filters, final title substring folds,
        unclaimed, claimable, include-archived option and sort.
        claimed is bound to cursors as a boolean; true and false are distinct
        views even though false is the default and disables the filter.
        Optional lease_expires_before keeps only leaves whose current active claim
        has an expiry strictly before this ISO 8601 timestamp with an explicit UTC
        offset. The bound is truncated to milliseconds and echoed normalized to UTC.
        Claims that are already released or expired at the read instant are not
        active and never match, even when their recorded expiry is earlier than the
        bound. Leaves without an active claim are excluded; the bound alone is not a
        lower bound. It does not renew, release or otherwise alter any claim and
        AND-combines with all other filters before sorting, pagination and
        status_counts.
        Optional updated_since (inclusive) and updated_before (exclusive) restrict
        each leaf's own updated_at to a half-open UTC window. Both bounds must be
        ISO 8601 timestamps with explicit UTC offsets. Inputs are truncated to
        milliseconds before comparison and echoed normalized to UTC at millisecond
        precision. Equal bounds select no leaves; a lower bound later than the upper
        bound is rejected. They do not inspect claim expiry or alter any stored time.
        Optional closed_since (inclusive) and closed_before (exclusive) similarly
        restrict the leaf's current derived closed_at to a half-open UTC window.
        Only currently done or dropped leaves with a latest finish event can match;
        open, in-progress, blocked, reopened and promoted nodes never match, even
        when they have an older finish event. Either bound alone excludes leaves
        without closed_at. They use the same offset-required ISO 8601 parsing,
        millisecond truncation, normalized UTC echo and reversed-bound rejection,
        do not inspect claim expiry or alter stored times, and AND-combine with
        all other filters before sorting, pagination and status_counts.
        Page size is not part of the cursor binding.
        include_details=True is an opt-in projection of the current result page:
        each item also carries its stored brief and done_criteria verbatim, without
        trimming, normalization or truncation. An absent criterion remains null.
        This does not load documents or sediments, filter or sort, or change the
        matched leaves. It is not part of cursor binding, so switching it between
        pages does not change the matched leaves, order or continuation cursor.
        include_ancestor_path=True is an opt-in projection of the current result
        page: each item also carries ancestor_path, an ordered list of the leaf's
        ancestors from the trunk root through its direct parent branch. Each entry
        contains only that ancestor's id and current title from the same read
        snapshot. Titles are returned verbatim; a later read observes the title stored then.
        The path omits the leaf itself and includes the root; an archived ancestor
        remains in the path when its leaf is included. Like include_details, this
        projection does not filter or sort, change the matched leaves, counts or
        cursor binding, and does not load documents. Both projections may be used
        together on the same page.
        The top-level status_counts always reports all five effective leaf statuses,
        including zero values, over every leaf matching all filters before pagination.
        Its values sum to total_matches. Sorting, page size, cursor position and
        include_details do not change it; status filters, when present, also constrain
        the counted set. It is a read-only summary, not a hint of claimability.
        """

        include_details_value = require_bool(include_details, "include_details")
        include_ancestor_path_value = require_bool(include_ancestor_path, "include_ancestor_path")
        if status is not None and statuses is not None:
            raise TaskTreeError(
                ErrorCode.INVALID_ARGUMENT,
                "status and statuses cannot be used together.",
                details={"field": "statuses"},
            )
        status_value = None if status is None else require_choice(status, "status", LEAF_STATUSES)
        selected_statuses = (status_value,) if status_value is not None else ()
        if statuses is not None:
            if not isinstance(statuses, (list, tuple, set, frozenset)) or not statuses:
                raise TaskTreeError(
                    ErrorCode.INVALID_ARGUMENT,
                    "statuses must be a non-empty list containing: "
                    + ", ".join(LEAF_STATUSES)
                    + ".",
                    details={"field": "statuses"},
                )
            chosen_statuses = {
                require_choice(value, "statuses", LEAF_STATUSES) for value in statuses
            }
            selected_statuses = tuple(item for item in LEAF_STATUSES if item in chosen_statuses)
        claimed_value = (
            None
            if claimed_by is None
            else require_text(
                claimed_by,
                "claimed_by",
                max_length=MAX_ACTOR_LENGTH,
                single_line=True,
            )
        )
        unclaimed_value = require_bool(unclaimed, "unclaimed")
        claimed_only_value = require_bool(claimed, "claimed")
        if claimed_only_value and unclaimed_value:
            raise TaskTreeError(
                ErrorCode.INVALID_ARGUMENT,
                "claimed and unclaimed cannot both be true.",
                details={"field": "claimed"},
            )
        claimable_value = require_bool(claimable, "claimable")
        branch_key = _require_id(branch_id, "branch_id") if branch_id is not None else None
        title_value = _require_title_filter(title_contains)
        title_fold = _fold_title_filter(title_value) if title_value is not None else None
        parent_title_value = _require_title_filter(parent_title_contains, "parent_title_contains")
        parent_title_fold = (
            _fold_title_filter(parent_title_value) if parent_title_value is not None else None
        )
        created_since_value = _normalize_time_bound(created_since, "created_since")
        created_before_value = _normalize_time_bound(created_before, "created_before")
        if (
            created_since_value is not None
            and created_before_value is not None
            and created_since_value > created_before_value
        ):
            raise TaskTreeError(
                ErrorCode.INVALID_ARGUMENT,
                "created_since must not be later than created_before.",
                details={"field": "created_before"},
            )
        updated_since_value = _normalize_time_bound(updated_since, "updated_since")
        updated_before_value = _normalize_time_bound(updated_before, "updated_before")
        if (
            updated_since_value is not None
            and updated_before_value is not None
            and updated_since_value > updated_before_value
        ):
            raise TaskTreeError(
                ErrorCode.INVALID_ARGUMENT,
                "updated_since must not be later than updated_before.",
                details={"field": "updated_before"},
            )
        closed_since_value = _normalize_time_bound(closed_since, "closed_since")
        closed_before_value = _normalize_time_bound(closed_before, "closed_before")
        lease_expires_before_value = _normalize_time_bound(
            lease_expires_before, "lease_expires_before"
        )
        if (
            closed_since_value is not None
            and closed_before_value is not None
            and closed_since_value > closed_before_value
        ):
            raise TaskTreeError(
                ErrorCode.INVALID_ARGUMENT,
                "closed_since must not be later than closed_before.",
                details={"field": "closed_before"},
            )
        include_archived = require_bool(include_archived, "include_archived")
        sort_value = require_choice(
            sort,
            "sort",
            (
                "created",
                "created_desc",
                "updated",
                "updated_asc",
                "title",
                "parent_title",
                "closed",
                "closed_asc",
                "lease_expires_asc",
            ),
        )
        page_limit = require_int(
            limit,
            "limit",
            minimum=1,
            maximum=MAX_LEAF_LIST_LIMIT,
        )
        cursor_context = {
            "statuses": list(selected_statuses),
            "claimed_by": claimed_value,
            "claimed": claimed_only_value,
            "unclaimed": unclaimed_value,
            "claimable": claimable_value,
            "branch_id": branch_key,
            "title_contains": title_fold,
            "parent_title_contains": parent_title_fold,
            "created_since": created_since_value,
            "created_before": created_before_value,
            "updated_since": updated_since_value,
            "updated_before": updated_before_value,
            "closed_since": closed_since_value,
            "closed_before": closed_before_value,
            "lease_expires_before": lease_expires_before_value,
            "include_archived": include_archived,
            "sort": sort_value,
        }
        offset = _decode_scoped_cursor(
            cursor,
            "cursor",
            scope="leaf_list",
            context=cursor_context,
        )

        with self.db.read_tx() as conn:
            _, now = self._now_pair()
            project = self._project(conn)
            all_rows = conn.execute(
                _NODE_SELECT + " WHERE n.project_id = ? ORDER BY n.created_at, n.rowid",
                (now, project["id"]),
            ).fetchall()
            by_id = {row["id"]: row for row in all_rows}
            children: dict[str, list[str]] = {}
            for row in all_rows:
                if row["parent_id"] is not None:
                    children.setdefault(row["parent_id"], []).append(row["id"])

            archived_cache: dict[str, bool] = {}

            def row_is_archived(node_id: str) -> bool:
                if node_id in archived_cache:
                    return archived_cache[node_id]
                trail: list[str] = []
                current: str | None = node_id
                archived = False
                while current is not None:
                    if current in archived_cache:
                        archived = archived_cache[current]
                        break
                    trail.append(current)
                    current_row = by_id.get(current)
                    if current_row is None:
                        archived = True
                        break
                    if current_row["archived_at"] is not None:
                        archived = True
                        break
                    current = current_row["parent_id"]
                for visited in trail:
                    archived_cache[visited] = archived
                return archived

            subtree_ids: set[str] | None = None
            if branch_key is not None:
                branch = by_id.get(branch_key)
                if branch is None:
                    raise TaskTreeError(
                        ErrorCode.NOT_FOUND,
                        "Node was not found.",
                        details={"entity": "node", "id": branch_key},
                    )
                if branch["kind"] != "branch":
                    raise TaskTreeError(
                        ErrorCode.INVALID_NODE_KIND,
                        "branch_id must refer to a branch node.",
                        details={
                            "field": "branch_id",
                            "node_id": branch_key,
                            "kind": branch["kind"],
                            "expected": "branch",
                        },
                    )
                if not include_archived and row_is_archived(branch_key):
                    raise TaskTreeError(
                        ErrorCode.ARCHIVED,
                        "The branch is archived. Re-read with include_archived=true to list its leaves.",
                        details={"node_id": branch_key},
                    )
                subtree_ids = set()
                stack = [branch_key]
                while stack:
                    current_id = stack.pop()
                    if current_id in subtree_ids:
                        continue
                    subtree_ids.add(current_id)
                    stack.extend(children.get(current_id, []))

            active_claims: dict[str, dict[str, str]] = {}
            for claim in conn.execute(
                """
                SELECT c.leaf_id, c.actor, c.expires_at
                FROM claims c JOIN nodes n ON n.id = c.leaf_id
                WHERE n.project_id = ? AND c.released_at IS NULL AND c.expires_at > ?
                ORDER BY c.acquired_at, c.rowid
                """,
                (project["id"], now),
            ):
                active_claims[claim["leaf_id"]] = {
                    "actor": claim["actor"],
                    "expires_at": claim["expires_at"],
                }

            finish_times = self._latest_leaf_finish_times(conn, project["id"])
            matches: list[dict[str, Any]] = []
            for row in all_rows:
                if row["kind"] != "leaf":
                    continue
                if subtree_ids is not None and row["id"] not in subtree_ids:
                    continue
                archived = row_is_archived(row["id"])
                if not include_archived and archived:
                    continue
                if selected_statuses and row["effective_status"] not in selected_statuses:
                    continue
                claim = active_claims.get(row["id"])
                if claimed_value is not None and (claim is None or claim["actor"] != claimed_value):
                    continue
                if claimed_only_value and claim is None:
                    continue
                if unclaimed_value and claim is not None:
                    continue
                if claimable_value and (archived or row["effective_status"] != "open"):
                    continue
                if title_fold is not None and title_fold not in _fold_title_filter(row["title"]):
                    continue
                if parent_title_fold is not None and parent_title_fold not in _fold_title_filter(
                    by_id[row["parent_id"]]["title"]
                ):
                    continue
                if created_since_value is not None and row["created_at"] < created_since_value:
                    continue
                if created_before_value is not None and row["created_at"] >= created_before_value:
                    continue
                if updated_since_value is not None and row["updated_at"] < updated_since_value:
                    continue
                if updated_before_value is not None and row["updated_at"] >= updated_before_value:
                    continue
                closed_at = (
                    finish_times.get(row["id"])
                    if row["effective_status"] in TERMINAL_STATUSES
                    else None
                )
                if closed_since_value is not None or closed_before_value is not None:
                    if closed_at is None:
                        continue
                    if closed_since_value is not None and closed_at < closed_since_value:
                        continue
                    if closed_before_value is not None and closed_at >= closed_before_value:
                        continue
                if lease_expires_before_value is not None and (
                    claim is None or claim["expires_at"] >= lease_expires_before_value
                ):
                    continue
                item = {
                    "id": row["id"],
                    "parent_id": row["parent_id"],
                    "parent_title": by_id[row["parent_id"]]["title"],
                    "title": row["title"],
                    "effective_status": row["effective_status"],
                    "blocked_reason": row["blocked_reason"],
                    "revision": row["revision"],
                    "archived": archived,
                    "active_claim": claim,
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                    "closed_at": closed_at,
                }
                matches.append(item)

            if sort_value == "created_desc":
                matches.sort(key=lambda item: item["created_at"], reverse=True)
            elif sort_value == "title":
                matches.sort(key=lambda item: _fold_title_filter(item["title"]))
            elif sort_value == "parent_title":
                matches.sort(key=lambda item: _fold_title_filter(by_id[item["parent_id"]]["title"]))
            elif sort_value == "updated":
                matches.sort(key=lambda item: item["updated_at"], reverse=True)
            elif sort_value == "updated_asc":
                matches.sort(key=lambda item: item["updated_at"])
            elif sort_value == "closed":
                matches.sort(
                    key=lambda item: (item["closed_at"] is not None, item["closed_at"] or ""),
                    reverse=True,
                )
            elif sort_value == "closed_asc":
                matches.sort(
                    key=lambda item: (item["closed_at"] is None, item["closed_at"] or ""),
                )
            elif sort_value == "lease_expires_asc":
                matches.sort(
                    key=lambda item: (
                        item["active_claim"] is None,
                        item["active_claim"]["expires_at"] if item["active_claim"] else "",
                    ),
                )
            page = matches[offset : offset + page_limit]
            if include_details_value:
                for item in page:
                    detail_row = by_id[item["id"]]
                    item["brief"] = detail_row["brief"]
                    item["done_criteria"] = detail_row["done_criteria"]
            if include_ancestor_path_value:
                for item in page:
                    path: list[dict[str, str]] = []
                    current_id = item["parent_id"]
                    while current_id is not None:
                        ancestor = by_id[current_id]
                        path.append({"id": ancestor["id"], "title": ancestor["title"]})
                        current_id = ancestor["parent_id"]
                    item["ancestor_path"] = list(reversed(path))
            has_more = offset + len(page) < len(matches)
            status_counts = {status: 0 for status in LEAF_STATUSES}
            for item in matches:
                status_counts[item["effective_status"]] += 1
            return {
                "project": project,
                "schema_version": self.db.schema_version(),
                "leaves": page,
                "total_matches": len(matches),
                "status_counts": status_counts,
                "limit": page_limit,
                "filters": {
                    "status": status_value,
                    "statuses": list(selected_statuses),
                    "claimed_by": claimed_value,
                    "claimed": claimed_only_value,
                    "unclaimed": unclaimed_value,
                    "claimable": claimable_value,
                    "branch_id": branch_key,
                    "title_contains": title_value,
                    "parent_title_contains": parent_title_value,
                    "created_since": created_since_value,
                    "created_before": created_before_value,
                    "updated_since": updated_since_value,
                    "updated_before": updated_before_value,
                    "closed_since": closed_since_value,
                    "closed_before": closed_before_value,
                    "lease_expires_before": lease_expires_before_value,
                    "include_archived": include_archived,
                },
                "sort": sort_value,
                "truncated": has_more,
                "next_cursor": (
                    _encode_scoped_cursor(
                        offset + len(page),
                        scope="leaf_list",
                        context=cursor_context,
                    )
                    if has_more
                    else None
                ),
            }

    def node_get(
        self,
        node_id: str,
        *,
        children_limit: int = DEFAULT_CHILDREN_LIMIT,
        children_cursor: str | None = None,
        docs_limit: int = DEFAULT_DOCS_LIMIT,
        docs_cursor: str | None = None,
        outputs_limit: int = DEFAULT_OUTPUTS_LIMIT,
        outputs_cursor: str | None = None,
        sediments_limit: int = DEFAULT_SEDIMENTS_LIMIT,
        sediments_cursor: str | None = None,
        include_archived: bool = False,
    ) -> dict[str, Any]:
        """List a bounded slice of one node's related records without writing.

        Each section's cursor is bound to this node, this section and the
        include-archived option. Cursors from another section, node or option
        value are rejected and the caller must restart from that section's first
        page. Page size is not part of the cursor binding.
        """
        node_key = _require_id(node_id, "node_id")
        c_limit = require_int(children_limit, "children_limit", minimum=1, maximum=MAX_LIST_LIMIT)
        d_limit = require_int(docs_limit, "docs_limit", minimum=1, maximum=MAX_LIST_LIMIT)
        o_limit = require_int(outputs_limit, "outputs_limit", minimum=1, maximum=MAX_LIST_LIMIT)
        s_limit = require_int(sediments_limit, "sediments_limit", minimum=1, maximum=MAX_LIST_LIMIT)
        include_archived = require_bool(include_archived, "include_archived")
        cursor_context = {"node_id": node_key, "include_archived": include_archived}
        c_scope = "node_get.children"
        d_scope = "node_get.documents"
        o_scope = "node_get.outputs"
        s_scope = "node_get.sediments"
        c_offset = _decode_scoped_cursor(
            children_cursor, "children_cursor", scope=c_scope, context=cursor_context
        )
        d_offset = _decode_scoped_cursor(
            docs_cursor, "docs_cursor", scope=d_scope, context=cursor_context
        )
        o_offset = _decode_scoped_cursor(
            outputs_cursor, "outputs_cursor", scope=o_scope, context=cursor_context
        )
        s_offset = _decode_scoped_cursor(
            sediments_cursor, "sediments_cursor", scope=s_scope, context=cursor_context
        )

        with self.db.read_tx() as conn:
            _, now = self._now_pair()
            row = self._node_row(conn, node_key, now)
            ancestors = self._ancestor_briefs(conn, row["parent_id"])
            if not include_archived and self._is_archived(conn, node_key):
                raise TaskTreeError(
                    ErrorCode.ARCHIVED,
                    "The node is archived. Re-read with include_archived=true to inspect it.",
                    details={"node_id": node_key},
                )

            active_claim = None
            closed_at = None
            if row["kind"] == "leaf":
                claim = conn.execute(
                    """
                    SELECT actor, expires_at FROM claims
                    WHERE leaf_id = ? AND released_at IS NULL AND expires_at > ?
                    LIMIT 1
                    """,
                    (node_key, now),
                ).fetchone()
                if claim is not None:
                    active_claim = {
                        "actor": claim["actor"],
                        "expires_at": claim["expires_at"],
                    }
                if row["effective_status"] in TERMINAL_STATUSES:
                    closed_at = self._latest_leaf_finish_times(
                        conn, row["project_id"], node_key
                    ).get(node_key)

            child_sql = _NODE_SELECT + " WHERE n.parent_id = ?"
            if not include_archived:
                child_sql += " AND n.archived_at IS NULL"
            child_sql += " ORDER BY n.created_at, n.rowid LIMIT ? OFFSET ?"
            child_rows = conn.execute(child_sql, (now, node_key, c_limit + 1, c_offset)).fetchall()
            c_more = len(child_rows) > c_limit
            children = [
                {
                    "id": child["id"],
                    "parent_id": child["parent_id"],
                    "kind": child["kind"],
                    "title": child["title"],
                    "effective_status": child["effective_status"],
                    "revision": child["revision"],
                    "archived_at": child["archived_at"],
                }
                for child in child_rows[:c_limit]
            ]

            doc_rows = conn.execute(
                """
                SELECT d.id, d.node_id, d.role, d.created_by, d.created_at,
                       r.revision_no, r.title, r.content_sha256, r.created_at AS revision_created_at
                FROM documents d
                JOIN document_revisions r ON r.document_id = d.id
                WHERE d.node_id = ?
                  AND r.revision_no = (
                      SELECT MAX(revision_no) FROM document_revisions WHERE document_id = d.id
                  )
                ORDER BY d.created_at, d.rowid
                LIMIT ? OFFSET ?
                """,
                (node_key, d_limit + 1, d_offset),
            ).fetchall()
            d_more = len(doc_rows) > d_limit
            documents = [self._document_metadata(doc) for doc in doc_rows[:d_limit]]

            output_rows = conn.execute(
                """
                SELECT id, node_id, kind, title, summary, ref, created_by, created_at
                FROM outputs WHERE node_id = ?
                ORDER BY created_at DESC, rowid DESC
                LIMIT ? OFFSET ?
                """,
                (node_key, o_limit + 1, o_offset),
            ).fetchall()
            o_more = len(output_rows) > o_limit
            outputs = [dict(output) for output in output_rows[:o_limit]]

            sediment_rows = conn.execute(
                """
                SELECT id, target_node_id, source_node_id, source_output_id,
                       source_doc_revision_id, summary, created_by, created_at
                FROM sediments WHERE target_node_id = ?
                ORDER BY created_at DESC, rowid DESC
                LIMIT ? OFFSET ?
                """,
                (node_key, s_limit + 1, s_offset),
            ).fetchall()
            s_more = len(sediment_rows) > s_limit
            sediments = [dict(item) for item in sediment_rows[:s_limit]]

            source_update = None
            if row["kind"] == "leaf" and row["origin"] == "document":
                latest_revision = conn.execute(
                    """
                    SELECT revision_no, title, created_at
                    FROM document_revisions
                    WHERE document_id = ?
                    ORDER BY revision_no DESC
                    LIMIT 1
                    """,
                    (row["source_doc_id"],),
                ).fetchone()
                if latest_revision is not None:
                    source_update = {
                        "document_id": row["source_doc_id"],
                        "anchored_revision": row["source_revision"],
                        "latest_revision": latest_revision["revision_no"],
                        "latest_title": latest_revision["title"],
                        "latest_revision_created_at": latest_revision["created_at"],
                        "stale": latest_revision["revision_no"] > row["source_revision"],
                    }

            return {
                "node": self._node_dict(row),
                "ancestors": ancestors,
                "effective_status": row["effective_status"],
                "closed_at": closed_at,
                "active_claim": active_claim,
                "source_update": source_update,
                "children": _section(
                    children,
                    c_more,
                    c_offset + c_limit,
                    scope=c_scope,
                    context=cursor_context,
                ),
                "documents": _section(
                    documents,
                    d_more,
                    d_offset + d_limit,
                    scope=d_scope,
                    context=cursor_context,
                ),
                "outputs": _section(
                    outputs,
                    o_more,
                    o_offset + o_limit,
                    scope=o_scope,
                    context=cursor_context,
                ),
                "sediments": _section(
                    sediments,
                    s_more,
                    s_offset + s_limit,
                    scope=s_scope,
                    context=cursor_context,
                ),
            }

    def doc_get(
        self,
        document_id: str | None = None,
        *,
        revision_no: int | None = None,
        revision_id: str | None = None,
        include_archived: bool = False,
    ) -> dict[str, Any]:
        """Read a document revision by document or immutable revision id.

        A revision UUID alone locates its owning document. Supplying both ids
        asserts that the revision belongs to that document. Revision numbers
        and immutable revision ids are alternative selectors, never combined.
        """

        doc_key = _require_id(document_id, "document_id") if document_id is not None else None
        revision_key = _require_id(revision_id, "revision_id") if revision_id is not None else None
        if doc_key is None and revision_key is None:
            raise TaskTreeError(
                ErrorCode.INVALID_ARGUMENT,
                "Either document_id or revision_id is required.",
                details={"field": "document_id"},
            )
        if revision_no is not None:
            revision_no = require_int(revision_no, "revision_no", minimum=1)
        if revision_no is not None and revision_key is not None:
            raise TaskTreeError(
                ErrorCode.INVALID_ARGUMENT,
                "revision_no and revision_id cannot be combined.",
                details={"field": "revision_id"},
            )
        include_archived = require_bool(include_archived, "include_archived")

        with self.db.read_tx() as conn:
            requested: int | None = revision_no
            if revision_key is not None:
                owner = conn.execute(
                    "SELECT document_id, revision_no FROM document_revisions WHERE id = ?",
                    (revision_key,),
                ).fetchone()
                if owner is None:
                    raise TaskTreeError(
                        ErrorCode.NOT_FOUND,
                        "Document revision was not found.",
                        details={"entity": "document_revision", "id": revision_key},
                    )
                if doc_key is not None and doc_key != owner["document_id"]:
                    raise TaskTreeError(
                        ErrorCode.INVALID_ARGUMENT,
                        "document_id and revision_id refer to different documents.",
                        details={"field": "document_id"},
                    )
                doc_key = owner["document_id"]
                requested = int(owner["revision_no"])
            assert doc_key is not None
            doc = conn.execute(
                "SELECT id, node_id, role, created_by, created_at FROM documents WHERE id = ?",
                (doc_key,),
            ).fetchone()
            if doc is None:
                raise TaskTreeError(
                    ErrorCode.NOT_FOUND,
                    "Document was not found.",
                    details={"entity": "document", "id": doc_key},
                )
            if not include_archived and self._is_archived(conn, doc["node_id"]):
                raise TaskTreeError(
                    ErrorCode.ARCHIVED,
                    "The document's branch is archived. Re-read with include_archived=true to inspect it.",
                    details={"node_id": doc["node_id"]},
                )
            latest = int(
                conn.execute(
                    "SELECT MAX(revision_no) FROM document_revisions WHERE document_id = ?",
                    (doc_key,),
                ).fetchone()[0]
            )
            if requested is None:
                requested = latest
            revision = conn.execute(
                """
                SELECT id, revision_no, title, content, content_sha256, note, created_by, created_at
                FROM document_revisions WHERE document_id = ? AND revision_no = ?
                """,
                (doc_key, requested),
            ).fetchone()
            if revision is None:
                raise TaskTreeError(
                    ErrorCode.NOT_FOUND,
                    "Document revision was not found.",
                    details={
                        "entity": "document_revision",
                        "document_id": doc_key,
                        "revision_no": requested,
                    },
                )
            return {
                "document": dict(doc),
                "revision": dict(revision),
                "latest_revision": latest,
                "is_latest": requested == latest,
            }

    def doc_diff(
        self,
        document_id: str,
        *,
        from_revision: int,
        to_revision: int,
        context_lines: int = DEFAULT_DIFF_CONTEXT_LINES,
        max_lines: int = DEFAULT_DIFF_MAX_LINES,
        include_archived: bool = False,
    ) -> dict[str, Any]:
        """Compare logical lines of two revisions of one document, read-only.

        The unified diff has one deterministic header per side and is clipped to
        ``max_lines`` without extending the requested context. ``changed`` and
        the stats describe content lines, not metadata or raw byte formatting.
        """

        doc_key = _require_id(document_id, "document_id")
        from_no = require_int(from_revision, "from_revision", minimum=1)
        to_no = require_int(to_revision, "to_revision", minimum=1)
        context = require_int(
            context_lines,
            "context_lines",
            minimum=0,
            maximum=MAX_DIFF_CONTEXT_LINES,
        )
        line_budget = require_int(max_lines, "max_lines", minimum=1, maximum=MAX_DIFF_LINES)
        include_archived = require_bool(include_archived, "include_archived")

        with self.db.read_tx() as conn:
            doc = conn.execute(
                "SELECT id, node_id, role, created_by, created_at FROM documents WHERE id = ?",
                (doc_key,),
            ).fetchone()
            if doc is None:
                raise TaskTreeError(
                    ErrorCode.NOT_FOUND,
                    "Document was not found.",
                    details={"entity": "document", "id": doc_key},
                )
            if not include_archived and self._is_archived(conn, doc["node_id"]):
                raise TaskTreeError(
                    ErrorCode.ARCHIVED,
                    "The document's branch is archived. Re-read with include_archived=true "
                    "to inspect it.",
                    details={"node_id": doc["node_id"]},
                )
            latest = int(
                conn.execute(
                    "SELECT MAX(revision_no) FROM document_revisions WHERE document_id = ?",
                    (doc_key,),
                ).fetchone()[0]
            )
            revisions: list[dict[str, Any]] = []
            for revision_no in (from_no, to_no):
                row = conn.execute(
                    """
                    SELECT id, revision_no, title, content, content_sha256, note,
                           created_by, created_at
                    FROM document_revisions
                    WHERE document_id = ? AND revision_no = ?
                    """,
                    (doc_key, revision_no),
                ).fetchone()
                if row is None:
                    raise TaskTreeError(
                        ErrorCode.NOT_FOUND,
                        "Document revision was not found.",
                        details={
                            "entity": "document_revision",
                            "document_id": doc_key,
                            "revision_no": revision_no,
                        },
                    )
                revisions.append(dict(row))

            before, after = revisions
            unified = list(
                difflib.unified_diff(
                    before["content"].splitlines(),
                    after["content"].splitlines(),
                    fromfile=f"r{from_no}",
                    tofile=f"r{to_no}",
                    n=context,
                    lineterm="",
                )
            )
            page = unified[:line_budget]
            total = len(unified)
            before.pop("content")
            after.pop("content")
            return {
                "document": dict(doc),
                "latest_revision": latest,
                "from_revision": before,
                "to_revision": after,
                "context_lines": context,
                "max_lines": line_budget,
                "changed": bool(unified),
                "diff": "\n".join(page),
                "total_lines": total,
                "returned_lines": len(page),
                "omitted_lines": total - len(page),
                "truncated": len(page) < total,
            }

    def doc_excerpt(
        self,
        document_id: str,
        *,
        revision_no: int | None = None,
        start_line: int = 1,
        max_lines: int = DEFAULT_DOC_EXCERPT_LINES,
        include_archived: bool = False,
    ) -> dict[str, Any]:
        """Read a bounded window of logical lines from one document revision.

        ``start_line`` is one-based and ``max_lines`` bounds the returned
        window. Line endings are normalized to ``\\n`` and the final newline is
        not returned; use ``doc_get`` when exact stored text is required. The
        revision metadata contains no full body, and the read never writes.
        """

        first_line = require_int(start_line, "start_line", minimum=1)
        line_budget = require_int(
            max_lines,
            "max_lines",
            minimum=1,
            maximum=MAX_DOC_EXCERPT_LINES,
        )
        fetched = self.doc_get(
            document_id,
            revision_no=revision_no,
            include_archived=include_archived,
        )
        revision = dict(fetched["revision"])
        logical_lines = revision.pop("content").splitlines()
        total_lines = len(logical_lines)
        if first_line > max(1, total_lines):
            raise TaskTreeError(
                ErrorCode.INVALID_ARGUMENT,
                "start_line is beyond the document's logical lines.",
                details={
                    "field": "start_line",
                    "start_line": first_line,
                    "total_lines": total_lines,
                },
            )
        end_index = min(total_lines, first_line - 1 + line_budget)
        window = logical_lines[first_line - 1 : end_index] if total_lines else []
        returned_lines = len(window)
        has_more = end_index < total_lines
        return {
            "document": fetched["document"],
            "revision": revision,
            "latest_revision": fetched["latest_revision"],
            "is_latest": fetched["is_latest"],
            "start_line": first_line,
            "end_line": end_index if window else None,
            "max_lines": line_budget,
            "content": "\n".join(window),
            "returned_lines": returned_lines,
            "total_lines": total_lines,
            "omitted_lines": total_lines - returned_lines,
            "has_more": has_more,
            "next_start_line": end_index + 1 if has_more else None,
        }

    def doc_find(
        self,
        document_id: str,
        query: str,
        *,
        revision_no: int | None = None,
        start_line: int = 1,
        limit: int = DEFAULT_DOC_FIND_LIMIT,
        context_lines: int = DEFAULT_DOC_FIND_CONTEXT_LINES,
        include_archived: bool = False,
    ) -> dict[str, Any]:
        """Locate case-insensitive query matches in one revision's logical lines.

        Each result is one matching line with its one-based number and a
        bounded single-line snippet. Matching counts lines, not occurrences
        within a line. ``total_matches`` counts all lines from ``start_line``
        onward. Page with the explicit ``next_start_line`` and keep the
        returned revision number when a stable traversal across new revisions
        matters. ``context_lines`` adds independently bounded before/after
        previews around each page match; these previews do not affect match
        counts or paging and may repeat lines between nearby matches. The
        revision metadata contains no full body, and the read never writes.
        """

        query_value = require_text(
            query,
            "query",
            max_length=MAX_SEARCH_QUERY_LENGTH,
            single_line=True,
        )
        first_line = require_int(start_line, "start_line", minimum=1)
        match_budget = require_int(
            limit,
            "limit",
            minimum=1,
            maximum=MAX_DOC_FIND_LIMIT,
        )
        context = require_int(
            context_lines,
            "context_lines",
            minimum=0,
            maximum=MAX_DOC_FIND_CONTEXT_LINES,
        )
        fetched = self.doc_get(
            document_id,
            revision_no=revision_no,
            include_archived=include_archived,
        )
        revision = dict(fetched["revision"])
        logical_lines = revision.pop("content").splitlines()
        total_lines = len(logical_lines)
        if first_line > max(1, total_lines):
            raise TaskTreeError(
                ErrorCode.INVALID_ARGUMENT,
                "start_line is beyond the document's logical lines.",
                details={
                    "field": "start_line",
                    "start_line": first_line,
                    "total_lines": total_lines,
                },
            )
        needle = query_value.casefold()
        matching_lines = [
            (line_no, line)
            for line_no, line in enumerate(logical_lines, start=1)
            if line_no >= first_line and needle in line.casefold()
        ]
        total_matches = len(matching_lines)
        page = matching_lines[:match_budget]
        returned_matches = len(page)
        omitted_matches = total_matches - returned_matches
        has_more = omitted_matches > 0
        return {
            "document": fetched["document"],
            "revision": revision,
            "latest_revision": fetched["latest_revision"],
            "is_latest": fetched["is_latest"],
            "query": query_value,
            "start_line": first_line,
            "limit": match_budget,
            "context_lines": context,
            "matches": [
                {
                    "line_no": line_no,
                    "snippet": _make_snippet(line, query_value),
                    "context_before": [
                        {
                            "line_no": before_no,
                            "snippet": _make_snippet(logical_lines[before_no - 1], query_value),
                        }
                        for before_no in range(max(1, line_no - context), line_no)
                    ],
                    "context_after": [
                        {
                            "line_no": after_no,
                            "snippet": _make_snippet(logical_lines[after_no - 1], query_value),
                        }
                        for after_no in range(line_no + 1, min(total_lines, line_no + context) + 1)
                    ],
                }
                for line_no, line in page
            ],
            "returned_matches": returned_matches,
            "total_lines": total_lines,
            "total_matches": total_matches,
            "omitted_matches": omitted_matches,
            "has_more": has_more,
            "next_start_line": page[-1][0] + 1 if has_more else None,
        }

    def doc_outline(
        self,
        document_id: str,
        *,
        revision_no: int | None = None,
        start_line: int = 1,
        limit: int = DEFAULT_DOC_OUTLINE_LIMIT,
        min_level: int = 1,
        max_level: int = 6,
        include_archived: bool = False,
    ) -> dict[str, Any]:
        """List bounded Markdown ATX and single-line Setext headings, read-only.

        Headings inside backtick or tilde code fences are ignored. One-based
        logical line numbers and heading levels are preserved. ATX headings use
        their own line; Setext headings use their preceding text line and levels
        1/2 for equals/hyphen underlines. Whitespace is normalized and each
        title is bounded to a single-line preview. ``total_headings`` counts
        headings from ``start_line`` onward within the inclusive ``min_level``
        to ``max_level`` range, and the explicit ``next_start_line`` resumes
        before the following matching heading. Each heading also includes the
        inclusive ``section_end_line`` computed over all headings in the whole
        revision, regardless of the level filter: the line before the next
        heading at a higher or equal level, or the final logical line when none
        follows. Each heading's ``parent_line_no`` is the nearest preceding
        heading with a lower level in that full structure, or ``None`` when it
        has no parent. It remains stable when level filters or the starting
        line hide the parent. This is a small structural preview, not a complete
        Markdown parser: indented or fenced code, blockquotes, list items and
        multi-line Setext headings are ignored. The revision metadata contains
        no full body, and the read never writes.
        """

        first_line = require_int(start_line, "start_line", minimum=1)
        heading_budget = require_int(
            limit,
            "limit",
            minimum=1,
            maximum=MAX_DOC_OUTLINE_LIMIT,
        )
        lowest_level = require_int(min_level, "min_level", minimum=1, maximum=6)
        highest_level = require_int(max_level, "max_level", minimum=1, maximum=6)
        if lowest_level > highest_level:
            raise TaskTreeError(
                ErrorCode.INVALID_ARGUMENT,
                "min_level must not exceed max_level.",
                details={
                    "field": "min_level",
                    "min_level": lowest_level,
                    "max_level": highest_level,
                },
            )
        fetched = self.doc_get(
            document_id,
            revision_no=revision_no,
            include_archived=include_archived,
        )
        revision = dict(fetched["revision"])
        logical_lines = revision.pop("content").splitlines()
        total_lines = len(logical_lines)
        if first_line > max(1, total_lines):
            raise TaskTreeError(
                ErrorCode.INVALID_ARGUMENT,
                "start_line is beyond the document's logical lines.",
                details={
                    "field": "start_line",
                    "start_line": first_line,
                    "total_lines": total_lines,
                },
            )
        matching_headings = [
            heading
            for heading in _markdown_outline_headings(logical_lines)
            if heading["line_no"] >= first_line
            and lowest_level <= heading["level"] <= highest_level
        ]
        total_headings = len(matching_headings)
        page = matching_headings[:heading_budget]
        returned_headings = len(page)
        omitted_headings = total_headings - returned_headings
        has_more = omitted_headings > 0
        return {
            "document": fetched["document"],
            "revision": revision,
            "latest_revision": fetched["latest_revision"],
            "is_latest": fetched["is_latest"],
            "start_line": first_line,
            "limit": heading_budget,
            "min_level": lowest_level,
            "max_level": highest_level,
            "headings": page,
            "returned_headings": returned_headings,
            "total_lines": total_lines,
            "total_headings": total_headings,
            "omitted_headings": omitted_headings,
            "has_more": has_more,
            "next_start_line": page[-1]["line_no"] + 1 if has_more else None,
        }

    def doc_revisions(
        self,
        document_id: str,
        *,
        limit: int = DEFAULT_REVISION_LIST_LIMIT,
        before: int | None = None,
        after: int | None = None,
        order: str = "desc",
        include_archived: bool = False,
    ) -> dict[str, Any]:
        """List document revision metadata without content bodies.

        ``order`` is ``desc`` (newest-first default) or ``asc`` (oldest-first
        replay). ``before`` and ``after`` are exclusive revision-number bounds;
        combine them to page through a bounded slice. An ascending page with
        more matches exposes its last returned revision as ``next_after``. This
        read never creates a revision or an event.
        """

        doc_key = _require_id(document_id, "document_id")
        page_limit = require_int(limit, "limit", minimum=1, maximum=MAX_LIST_LIMIT)
        if not isinstance(order, str) or order not in {"asc", "desc"}:
            raise TaskTreeError(
                ErrorCode.INVALID_ARGUMENT,
                "order must be 'asc' or 'desc'.",
                details={"field": "order"},
            )
        before_revision = require_int(before, "before", minimum=1) if before is not None else None
        after_revision = require_int(after, "after", minimum=0) if after is not None else None
        if (
            before_revision is not None
            and after_revision is not None
            and after_revision > before_revision
        ):
            raise TaskTreeError(
                ErrorCode.INVALID_ARGUMENT,
                "after must not be greater than before.",
                details={"field": "before"},
            )
        include_archived = require_bool(include_archived, "include_archived")

        with self.db.read_tx() as conn:
            doc = conn.execute(
                "SELECT id, node_id, role, created_by, created_at FROM documents WHERE id = ?",
                (doc_key,),
            ).fetchone()
            if doc is None:
                raise TaskTreeError(
                    ErrorCode.NOT_FOUND,
                    "Document was not found.",
                    details={"entity": "document", "id": doc_key},
                )
            if not include_archived and self._is_archived(conn, doc["node_id"]):
                raise TaskTreeError(
                    ErrorCode.ARCHIVED,
                    "The document's branch is archived. Re-read with include_archived=true to inspect it.",
                    details={"node_id": doc["node_id"]},
                )
            latest = int(
                conn.execute(
                    "SELECT MAX(revision_no) FROM document_revisions WHERE document_id = ?",
                    (doc_key,),
                ).fetchone()[0]
            )
            query = """
                SELECT id, revision_no, title, content_sha256, note, created_by, created_at
                FROM document_revisions
                WHERE document_id = ?
            """
            parameters: list[Any] = [doc_key]
            if before_revision is not None:
                query += " AND revision_no < ?"
                parameters.append(before_revision)
            if after_revision is not None:
                query += " AND revision_no > ?"
                parameters.append(after_revision)
            query += f" ORDER BY revision_no {'ASC' if order == 'asc' else 'DESC'} LIMIT ?"
            parameters.append(page_limit + 1)
            rows = [dict(row) for row in conn.execute(query, parameters).fetchall()]
            has_more = len(rows) > page_limit
            page = rows[:page_limit]
            return {
                "document": dict(doc),
                "latest_revision": latest,
                "revisions": page,
                "limit": page_limit,
                "order": order,
                "next_before": page[-1]["revision_no"] if has_more and order == "desc" else None,
                "next_after": page[-1]["revision_no"] if has_more and order == "asc" else None,
            }

    def event_list(
        self,
        *,
        limit: int = DEFAULT_EVENT_LIST_LIMIT,
        before_seq: int | None = None,
        after_seq: int | None = None,
        event_type: str | None = None,
        actor: str | None = None,
        event_types: list[str] | tuple[str, ...] | set[str] | frozenset[str] | None = None,
        actors: list[str] | tuple[str, ...] | set[str] | frozenset[str] | None = None,
        entity_type: str | None = None,
        entity_id: str | None = None,
        since: str | None = None,
        until: str | None = None,
        order: str = "desc",
    ) -> dict[str, Any]:
        """List ordered audit envelopes without exposing event payloads.

        Actor labels are self-asserted. Claim events carry credential-shaped
        entity ids and payloads, so only their leaf id is exposed under the
        sanitized ``leaf`` entity type. Entity filters match those displayed
        values, not raw claim ids. ``since`` is inclusive and ``until`` is
        exclusive after both bounds are normalized to UTC milliseconds.
        ``after_seq`` is an exclusive lower sequence bound (minimum 0); combine
        it with ``before_seq`` to page backward through a bounded new-event
        slice. ``order`` is ``desc`` (the newest-first default) or ``asc``
        (oldest-first replay). An ascending page with more matches exposes its
        last returned sequence as ``next_after``. This read never creates an
        event. Both exclusive sequence bounds are echoed in ``filters`` so
        callers can keep an upper bound visible while advancing the lower one.
        """

        page_limit = require_int(limit, "limit", minimum=1, maximum=MAX_LIST_LIMIT)
        if not isinstance(order, str) or order not in {"asc", "desc"}:
            raise TaskTreeError(
                ErrorCode.INVALID_ARGUMENT,
                "order must be 'asc' or 'desc'.",
                details={"field": "order"},
            )
        before = (
            require_int(before_seq, "before_seq", minimum=1) if before_seq is not None else None
        )
        after = require_int(after_seq, "after_seq", minimum=0) if after_seq is not None else None
        if after is not None and before is not None and after > before:
            raise TaskTreeError(
                ErrorCode.INVALID_ARGUMENT,
                "after_seq must not be greater than before_seq.",
                details={"field": "before_seq"},
            )
        if event_type is not None and event_types is not None:
            raise TaskTreeError(
                ErrorCode.INVALID_ARGUMENT,
                "event_type and event_types cannot be used together.",
                details={"field": "event_types"},
            )
        if actor is not None and actors is not None:
            raise TaskTreeError(
                ErrorCode.INVALID_ARGUMENT,
                "actor and actors cannot be used together.",
                details={"field": "actors"},
            )
        event_type_value = (
            None
            if event_type is None
            else require_text(
                event_type,
                "event_type",
                max_length=MAX_EVENT_TYPE_LENGTH,
                single_line=True,
            )
        )
        actor_value = (
            None
            if actor is None
            else require_text(actor, "actor", max_length=MAX_ACTOR_LENGTH, single_line=True)
        )
        selected_types = (event_type_value,) if event_type_value is not None else ()
        if event_types is not None:
            selected_types = _normalize_event_labels(
                event_types,
                field="event_types",
                max_length=MAX_EVENT_TYPE_LENGTH,
            )
        selected_actors = (actor_value,) if actor_value is not None else ()
        if actors is not None:
            selected_actors = _normalize_event_labels(
                actors,
                field="actors",
                max_length=MAX_ACTOR_LENGTH,
            )
        entity_type_value = (
            None
            if entity_type is None
            else require_text(
                entity_type,
                "entity_type",
                max_length=MAX_EVENT_TYPE_LENGTH,
                single_line=True,
            )
        )
        entity_id_value = None if entity_id is None else _require_id(entity_id, "entity_id")
        since_value = _normalize_time_bound(since, "since")
        until_value = _normalize_time_bound(until, "until")
        if since_value is not None and until_value is not None and since_value > until_value:
            raise TaskTreeError(
                ErrorCode.INVALID_ARGUMENT,
                "since must not be later than until.",
                details={"field": "until"},
            )

        with self.db.read_tx() as conn:
            project = self._project(conn)
            query = """
                SELECT seq, type, actor, entity_type, entity_id, payload_json, created_at
                FROM events
                WHERE project_id = ?
            """
            parameters: list[Any] = [project["id"]]
            if before is not None:
                query += " AND seq < ?"
                parameters.append(before)
            if after is not None:
                query += " AND seq > ?"
                parameters.append(after)
            if selected_types:
                query += f" AND type IN ({', '.join('?' for _ in selected_types)})"
                parameters.extend(selected_types)
            if selected_actors:
                query += f" AND actor IN ({', '.join('?' for _ in selected_actors)})"
                parameters.extend(selected_actors)
            if since_value is not None:
                query += " AND created_at >= ?"
                parameters.append(since_value)
            if until_value is not None:
                query += " AND created_at < ?"
                parameters.append(until_value)
            direction = "ASC" if order == "asc" else "DESC"
            query += f" ORDER BY seq {direction}"
            rows = conn.execute(query, parameters)
            events: list[dict[str, Any]] = []
            has_more = False
            for row in rows:
                displayed_type = row["entity_type"]
                displayed_id = row["entity_id"]
                if displayed_type == "claim":
                    displayed_type = "leaf"
                    displayed_id = None
                    try:
                        payload = json.loads(row["payload_json"])
                    except (TypeError, ValueError):
                        payload = None
                    if isinstance(payload, dict) and isinstance(payload.get("leaf_id"), str):
                        displayed_id = payload["leaf_id"]
                if entity_type_value is not None and displayed_type != entity_type_value:
                    continue
                if entity_id_value is not None and displayed_id != entity_id_value:
                    continue
                if len(events) == page_limit:
                    has_more = True
                    break
                events.append(
                    {
                        "seq": row["seq"],
                        "type": row["type"],
                        "actor": row["actor"],
                        "entity_type": displayed_type,
                        "entity_id": displayed_id,
                        "created_at": row["created_at"],
                    }
                )
            return {
                "project": project,
                "schema_version": self.db.schema_version(),
                "events": events,
                "limit": page_limit,
                "order": order,
                "filters": {
                    "type": event_type_value,
                    "actor": actor_value,
                    "types": list(selected_types),
                    "actors": list(selected_actors),
                    "entity_type": entity_type_value,
                    "entity_id": entity_id_value,
                    "since": since_value,
                    "until": until_value,
                    "after_seq": after,
                    "before_seq": before,
                },
                "next_before": events[-1]["seq"] if has_more and order == "desc" else None,
                "next_after": events[-1]["seq"] if has_more and order == "asc" else None,
            }

    # ------------------------------------------------------------------
    # Tree and metadata writes
    # ------------------------------------------------------------------

    def branch_add(
        self,
        parent_id: str,
        *,
        title: str,
        brief: str = "",
    ) -> dict[str, Any]:
        parent_key = _require_id(parent_id, "parent_id")
        title_value = require_text(title, "title", max_length=MAX_TITLE_LENGTH, single_line=True)
        brief_value = require_text(brief, "brief", max_length=MAX_BRIEF_LENGTH, allow_empty=True)

        with self.db.write_tx() as conn:
            _, now = self._now_pair()
            project = self._project(conn)
            self._require_branch(conn, parent_key, now)
            node_id = str(uuid.uuid4())
            conn.execute(
                """
                INSERT INTO nodes(
                    id, project_id, parent_id, kind, title, brief, fence_seq, revision,
                    created_by, created_at, updated_at
                ) VALUES (?, ?, ?, 'branch', ?, ?, 0, 1, ?, ?, ?)
                """,
                (
                    node_id,
                    project["id"],
                    parent_key,
                    title_value,
                    brief_value,
                    self.actor,
                    now,
                    now,
                ),
            )
            self._event(
                conn,
                project["id"],
                "branch.created",
                "node",
                node_id,
                {"parent_id": parent_key, "title": title_value},
                now,
            )
            return self._node_dict(self._node_row(conn, node_id, now))

    def leaf_add(
        self,
        parent_id: str,
        *,
        title: str,
        brief: str = "",
        done_criteria: str | None = None,
        origin: str = "adhoc",
        document_id: str | None = None,
        doc_revision_id: str | None = None,
        anchor: str | None = None,
    ) -> dict[str, Any]:
        parent_key = _require_id(parent_id, "parent_id")
        title_value = require_text(title, "title", max_length=MAX_TITLE_LENGTH, single_line=True)
        brief_value = require_text(brief, "brief", max_length=MAX_BRIEF_LENGTH, allow_empty=True)
        criteria_value = optional_text(
            done_criteria, "done_criteria", max_length=MAX_DONE_CRITERIA_LENGTH
        )
        origin_value = require_choice(origin, "origin", ("adhoc", "document"))
        if origin_value == "adhoc":
            if document_id is not None or doc_revision_id is not None or anchor is not None:
                raise TaskTreeError(
                    ErrorCode.INVALID_ARGUMENT,
                    "Ad-hoc leaves cannot reference a source document or anchor.",
                    details={"field": "origin"},
                )
            doc_key = rev_key = anchor_value = None
        else:
            if document_id is None and doc_revision_id is None:
                raise TaskTreeError(
                    ErrorCode.INVALID_ARGUMENT,
                    "Document-origin leaves require document_id or doc_revision_id.",
                    details={"field": "document_id"},
                )
            doc_key = _require_id(document_id, "document_id") if document_id is not None else None
            rev_key = (
                _require_id(doc_revision_id, "doc_revision_id")
                if doc_revision_id is not None
                else None
            )
            anchor_value = optional_text(anchor, "anchor", max_length=MAX_SOURCE_ANCHOR_LENGTH)

        with self.db.write_tx() as conn:
            _, now = self._now_pair()
            project = self._project(conn)
            self._require_branch(conn, parent_key, now)
            source_revision: int | None = None
            if origin_value == "document":
                if rev_key is not None:
                    rev = conn.execute(
                        """
                        SELECT r.document_id, r.revision_no, d.node_id AS document_node_id
                        FROM document_revisions r JOIN documents d ON d.id = r.document_id
                        WHERE r.id = ?
                        """,
                        (rev_key,),
                    ).fetchone()
                    if rev is None:
                        raise TaskTreeError(
                            ErrorCode.NOT_FOUND,
                            "Document revision was not found.",
                            details={"entity": "document_revision", "id": rev_key},
                        )
                    if doc_key is not None and doc_key != rev["document_id"]:
                        raise TaskTreeError(
                            ErrorCode.INVALID_ARGUMENT,
                            "document_id and doc_revision_id refer to different documents.",
                            details={
                                "field": "document_id",
                                "document_id": doc_key,
                                "revision_document_id": rev["document_id"],
                            },
                        )
                    doc_key = rev["document_id"]
                    source_revision = int(rev["revision_no"])
                    document_node_id = rev["document_node_id"]
                else:
                    doc = conn.execute(
                        "SELECT id, node_id FROM documents WHERE id = ?", (doc_key,)
                    ).fetchone()
                    if doc is None:
                        raise TaskTreeError(
                            ErrorCode.NOT_FOUND,
                            "Document was not found.",
                            details={"entity": "document", "id": doc_key},
                        )
                    source_revision = int(
                        conn.execute(
                            "SELECT MAX(revision_no) FROM document_revisions WHERE document_id = ?",
                            (doc_key,),
                        ).fetchone()[0]
                    )
                    document_node_id = doc["node_id"]
                if document_node_id != parent_key:
                    raise TaskTreeError(
                        ErrorCode.INVALID_ARGUMENT,
                        "The source document must belong to the selected parent branch.",
                        details={
                            "field": "document_id",
                            "document_id": doc_key,
                            "parent_node_id": parent_key,
                            "document_node_id": document_node_id,
                        },
                    )

            node_id = str(uuid.uuid4())
            conn.execute(
                """
                INSERT INTO nodes(
                    id, project_id, parent_id, kind, title, brief, done_criteria, status,
                    blocked_reason, origin, source_doc_id, source_revision, source_anchor,
                    fence_seq, revision, archived_at, promoted_at, created_by, created_at, updated_at
                ) VALUES (?, ?, ?, 'leaf', ?, ?, ?, 'open', NULL, ?, ?, ?, ?, 0, 1, NULL, NULL, ?, ?, ?)
                """,
                (
                    node_id,
                    project["id"],
                    parent_key,
                    title_value,
                    brief_value,
                    criteria_value,
                    origin_value,
                    doc_key,
                    source_revision,
                    anchor_value,
                    self.actor,
                    now,
                    now,
                ),
            )
            self._event(
                conn,
                project["id"],
                "leaf.created",
                "node",
                node_id,
                {
                    "parent_id": parent_key,
                    "title": title_value,
                    "origin": origin_value,
                    "document_id": doc_key,
                    "revision_no": source_revision,
                },
                now,
            )
            return self._node_dict(self._node_row(conn, node_id, now))

    def leaf_edit(
        self,
        leaf_id: str,
        *,
        revision: int,
        title: Any = UNSET,
        brief: Any = UNSET,
        done_criteria: Any = UNSET,
    ) -> dict[str, Any]:
        leaf_key = _require_id(leaf_id, "leaf_id")
        expected_revision = require_int(revision, "revision", minimum=1)
        if title is UNSET and brief is UNSET and done_criteria is UNSET:
            raise TaskTreeError(
                ErrorCode.INVALID_ARGUMENT,
                "Provide at least one of title, brief, or done_criteria.",
                details={"field": "changes"},
            )
        new_title = (
            None
            if title is UNSET
            else require_text(title, "title", max_length=MAX_TITLE_LENGTH, single_line=True)
        )
        new_brief = (
            None
            if brief is UNSET
            else require_text(brief, "brief", max_length=MAX_BRIEF_LENGTH, allow_empty=True)
        )
        new_criteria = (
            UNSET
            if done_criteria is UNSET
            else optional_text(done_criteria, "done_criteria", max_length=MAX_DONE_CRITERIA_LENGTH)
        )

        with self.db.write_tx() as conn:
            _, now = self._now_pair()
            project = self._project(conn)
            row = self._require_leaf_unarchived(conn, leaf_key, now)
            if row["revision"] != expected_revision:
                raise TaskTreeError(
                    ErrorCode.NODE_REVISION_CONFLICT,
                    "The leaf metadata changed since it was read.",
                    details={
                        "leaf_id": leaf_key,
                        "current_revision": row["revision"],
                        "provided_revision": expected_revision,
                    },
                )

            changes: dict[str, dict[str, Any]] = {}
            final_title, final_brief, final_criteria = (
                row["title"],
                row["brief"],
                row["done_criteria"],
            )
            if title is not UNSET and new_title != row["title"]:
                changes["title"] = {"from": row["title"], "to": new_title}
                final_title = new_title
            if brief is not UNSET and new_brief != row["brief"]:
                changes["brief"] = {"from": row["brief"], "to": new_brief}
                final_brief = new_brief
            if done_criteria is not UNSET and new_criteria != row["done_criteria"]:
                changes["done_criteria"] = {
                    "from": row["done_criteria"],
                    "to": new_criteria,
                }
                final_criteria = new_criteria
            if not changes:
                raise TaskTreeError(
                    ErrorCode.INVALID_ARGUMENT,
                    "The submitted metadata values are identical to the current leaf.",
                    details={"field": "changes"},
                )
            cursor = conn.execute(
                """
                UPDATE nodes
                SET title = ?, brief = ?, done_criteria = ?, revision = revision + 1, updated_at = ?
                WHERE id = ? AND revision = ?
                """,
                (
                    final_title,
                    final_brief,
                    final_criteria,
                    now,
                    leaf_key,
                    expected_revision,
                ),
            )
            if cursor.rowcount != 1:
                current = conn.execute(
                    "SELECT revision FROM nodes WHERE id = ?", (leaf_key,)
                ).fetchone()
                raise TaskTreeError(
                    ErrorCode.NODE_REVISION_CONFLICT,
                    "The leaf metadata changed since it was read.",
                    details={
                        "leaf_id": leaf_key,
                        "current_revision": current["revision"] if current else None,
                        "provided_revision": expected_revision,
                    },
                )
            self._event(
                conn,
                project["id"],
                "leaf.edited",
                "node",
                leaf_key,
                {"changes": changes, "revision": expected_revision + 1},
                now,
            )
            return self._node_dict(self._node_row(conn, leaf_key, now))

    def leaf_block(self, leaf_id: str, *, reason: str) -> dict[str, Any]:
        leaf_key = _require_id(leaf_id, "leaf_id")
        reason_value = require_text(reason, "reason", max_length=MAX_BLOCKED_REASON_LENGTH)
        with self.db.write_tx() as conn:
            _, now = self._now_pair()
            project = self._project(conn)
            row = self._require_leaf_unarchived(conn, leaf_key, now)
            if row["status"] != "open":
                raise TaskTreeError(
                    ErrorCode.INVALID_STATE,
                    "Only an open leaf without an active claim can be blocked.",
                    details={"leaf_id": leaf_key, "status": row["effective_status"]},
                )
            active = conn.execute(
                """
                SELECT actor, expires_at FROM claims
                WHERE leaf_id = ? AND released_at IS NULL AND expires_at > ?
                """,
                (leaf_key, now),
            ).fetchone()
            if active is not None:
                raise TaskTreeError(
                    ErrorCode.HAS_ACTIVE_CLAIM,
                    "The leaf has an active claim; release or finish it before blocking.",
                    details={
                        "leaf_id": leaf_key,
                        "held_by": active["actor"],
                        "expires_at": active["expires_at"],
                    },
                )
            conn.execute(
                """
                UPDATE nodes
                SET status = 'blocked', blocked_reason = ?, revision = revision + 1, updated_at = ?
                WHERE id = ?
                """,
                (reason_value, now, leaf_key),
            )
            self._event(
                conn,
                project["id"],
                "leaf.blocked",
                "node",
                leaf_key,
                {"reason": reason_value},
                now,
            )
            return self._node_dict(self._node_row(conn, leaf_key, now))

    def leaf_reopen(self, leaf_id: str) -> dict[str, Any]:
        leaf_key = _require_id(leaf_id, "leaf_id")
        with self.db.write_tx() as conn:
            _, now = self._now_pair()
            project = self._project(conn)
            row = self._require_leaf_unarchived(conn, leaf_key, now)
            if row["status"] not in ("blocked", "done", "dropped"):
                status = row["effective_status"]
                raise TaskTreeError(
                    ErrorCode.INVALID_STATE,
                    "Only blocked, done, or dropped leaves can be reopened; active claims must be released or finished first.",
                    details={"leaf_id": leaf_key, "status": status},
                )
            previous_status = row["status"]
            conn.execute(
                """
                UPDATE nodes
                SET status = 'open', blocked_reason = NULL, revision = revision + 1, updated_at = ?
                WHERE id = ?
                """,
                (now, leaf_key),
            )
            self._event(
                conn,
                project["id"],
                "leaf.reopened",
                "node",
                leaf_key,
                {"previous_status": previous_status},
                now,
            )
            return self._node_dict(self._node_row(conn, leaf_key, now))

    def leaf_promote(self, leaf_id: str) -> dict[str, Any]:
        leaf_key = _require_id(leaf_id, "leaf_id")
        with self.db.write_tx() as conn:
            _, now = self._now_pair()
            project = self._project(conn)
            raw = conn.execute("SELECT * FROM nodes WHERE id = ?", (leaf_key,)).fetchone()
            if raw is None:
                raise TaskTreeError(
                    ErrorCode.NOT_FOUND,
                    "Node was not found.",
                    details={"entity": "node", "id": leaf_key},
                )
            if raw["kind"] != "leaf":
                raise TaskTreeError(
                    ErrorCode.INVALID_NODE_KIND,
                    "Only a leaf node can be promoted to a branch.",
                    details={
                        "node_id": leaf_key,
                        "kind": raw["kind"],
                        "expected": "leaf",
                    },
                )
            if self._is_archived(conn, leaf_key):
                raise TaskTreeError(
                    ErrorCode.ARCHIVED,
                    "The leaf's branch is archived; restore it before promoting.",
                    details={"node_id": leaf_key},
                )

            expired_claim_closed = False
            open_claim = conn.execute(
                "SELECT id, actor, expires_at FROM claims WHERE leaf_id = ? AND released_at IS NULL",
                (leaf_key,),
            ).fetchone()
            if open_claim is not None:
                if open_claim["expires_at"] > now:
                    raise TaskTreeError(
                        ErrorCode.HAS_ACTIVE_CLAIM,
                        "The leaf has an active claim; release or finish it before promoting.",
                        details={
                            "leaf_id": leaf_key,
                            "held_by": open_claim["actor"],
                            "expires_at": open_claim["expires_at"],
                        },
                    )
                conn.execute(
                    "UPDATE claims SET released_at = ?, release_reason = 'expired' WHERE id = ?",
                    (now, open_claim["id"]),
                )
                expired_claim_closed = True

            previous_status = raw["status"]
            previous_origin = raw["origin"]
            previous_revision = raw["revision"]
            conn.execute(
                """
                UPDATE nodes
                SET kind = 'branch', status = NULL, blocked_reason = NULL, done_criteria = NULL,
                    origin = NULL, source_doc_id = NULL, source_revision = NULL, source_anchor = NULL,
                    promoted_at = ?, revision = revision + 1, updated_at = ?
                WHERE id = ?
                """,
                (now, now, leaf_key),
            )
            self._event(
                conn,
                project["id"],
                "leaf.promoted",
                "node",
                leaf_key,
                {
                    "previous_status": previous_status,
                    "previous_origin": previous_origin,
                    "previous_revision": previous_revision,
                    "expired_claim_closed": expired_claim_closed,
                    "promoted_at": now,
                },
                now,
            )
            return self._node_dict(self._node_row(conn, leaf_key, now))

    # ------------------------------------------------------------------
    # Branch visibility and search (P1)
    # ------------------------------------------------------------------

    def branch_archive(self, branch_id: str) -> dict[str, Any]:
        branch_key = _require_id(branch_id, "branch_id")
        with self.db.write_tx() as conn:
            _, now = self._now_pair()
            project = self._project(conn)
            row = self._node_row(conn, branch_key, now)
            if row["kind"] != "branch":
                raise TaskTreeError(
                    ErrorCode.INVALID_NODE_KIND,
                    "Only a branch node can be archived.",
                    details={
                        "node_id": branch_key,
                        "kind": row["kind"],
                        "expected": "branch",
                    },
                )
            if row["parent_id"] is None:
                raise TaskTreeError(
                    ErrorCode.INVALID_ARGUMENT,
                    "The trunk is permanent and cannot be archived.",
                    details={"node_id": branch_key},
                )
            if row["archived_at"] is not None:
                return self._node_dict(row)
            if self._is_archived(conn, branch_key):
                raise TaskTreeError(
                    ErrorCode.ARCHIVED,
                    "An ancestor branch is archived; restore it before archiving this branch.",
                    details={"node_id": branch_key},
                )
            active_claim = conn.execute(
                """
                WITH RECURSIVE descendants(id) AS (
                    SELECT id FROM nodes WHERE id = ?
                    UNION ALL
                    SELECT n.id FROM nodes n JOIN descendants d ON n.parent_id = d.id
                )
                SELECT c.leaf_id, c.actor, c.expires_at
                FROM claims c JOIN descendants d ON d.id = c.leaf_id
                WHERE c.released_at IS NULL AND c.expires_at > ?
                ORDER BY c.expires_at, c.leaf_id
                LIMIT 1
                """,
                (branch_key, now),
            ).fetchone()
            if active_claim is not None:
                raise TaskTreeError(
                    ErrorCode.HAS_ACTIVE_CLAIM,
                    "A branch in this subtree has an active claim; release or finish it before archiving.",
                    details={
                        "node_id": branch_key,
                        "leaf_id": active_claim["leaf_id"],
                        "held_by": active_claim["actor"],
                        "expires_at": active_claim["expires_at"],
                    },
                )
            conn.execute(
                """
                UPDATE nodes
                SET archived_at = ?, revision = revision + 1, updated_at = ?
                WHERE id = ?
                """,
                (now, now, branch_key),
            )
            self._event(
                conn,
                project["id"],
                "branch.archived",
                "node",
                branch_key,
                {"archived_at": now},
                now,
            )
            return self._node_dict(self._node_row(conn, branch_key, now))

    def branch_restore(self, branch_id: str) -> dict[str, Any]:
        branch_key = _require_id(branch_id, "branch_id")
        with self.db.write_tx() as conn:
            _, now = self._now_pair()
            project = self._project(conn)
            row = self._node_row(conn, branch_key, now)
            if row["kind"] != "branch":
                raise TaskTreeError(
                    ErrorCode.INVALID_NODE_KIND,
                    "Only a branch node can be restored.",
                    details={
                        "node_id": branch_key,
                        "kind": row["kind"],
                        "expected": "branch",
                    },
                )
            if row["parent_id"] is None:
                raise TaskTreeError(
                    ErrorCode.INVALID_ARGUMENT,
                    "The trunk is permanent and is never archived.",
                    details={"node_id": branch_key},
                )
            if row["archived_at"] is None:
                return self._node_dict(row)
            previous_archived_at = row["archived_at"]
            conn.execute(
                """
                UPDATE nodes
                SET archived_at = NULL, revision = revision + 1, updated_at = ?
                WHERE id = ?
                """,
                (now, branch_key),
            )
            self._event(
                conn,
                project["id"],
                "branch.restored",
                "node",
                branch_key,
                {"previous_archived_at": previous_archived_at},
                now,
            )
            return self._node_dict(self._node_row(conn, branch_key, now))

    def search(
        self,
        query: str,
        *,
        limit: int = DEFAULT_SEARCH_LIMIT,
        cursor: str | None = None,
        include_archived: bool = False,
        types: list[str] | tuple[str, ...] | set[str] | frozenset[str] | None = None,
        branch_id: str | None = None,
    ) -> dict[str, Any]:
        """Search knowledge with a cursor bound to the normalized query context.

        Repeat the same case-insensitive query, normalized types, branch and
        include-archived option when continuing. Changing them or using another
        list view's cursor is rejected; page size is not part of the binding.
        """
        query_value = require_text(
            query,
            "query",
            max_length=MAX_SEARCH_QUERY_LENGTH,
            single_line=True,
        )
        page_limit = require_int(limit, "limit", minimum=1, maximum=MAX_SEARCH_LIMIT)
        include_archived = require_bool(include_archived, "include_archived")
        needle = query_value.casefold()
        selected_types = SEARCH_RESULT_TYPES
        if types is not None:
            if not isinstance(types, (list, tuple, set, frozenset)) or not types:
                raise TaskTreeError(
                    ErrorCode.INVALID_ARGUMENT,
                    "types must be a non-empty list containing: "
                    + ", ".join(SEARCH_RESULT_TYPES)
                    + ".",
                    details={"field": "types"},
                )
            chosen_types = {require_choice(value, "types", SEARCH_RESULT_TYPES) for value in types}
            selected_types = tuple(item for item in SEARCH_RESULT_TYPES if item in chosen_types)
        selected_set = set(selected_types)
        branch_key = _require_id(branch_id, "branch_id") if branch_id is not None else None
        cursor_context = {
            "query": needle,
            "types": list(selected_types),
            "branch_id": branch_key,
            "include_archived": include_archived,
        }
        offset = _decode_scoped_cursor(
            cursor,
            "cursor",
            scope="search",
            context=cursor_context,
        )

        with self.db.read_tx() as conn:
            _, now = self._now_pair()
            project = self._project(conn)
            rows = conn.execute(
                _NODE_SELECT + " WHERE n.project_id = ? ORDER BY n.created_at, n.rowid",
                (now, project["id"]),
            ).fetchall()
            by_id = {row["id"]: row for row in rows}
            archived_cache: dict[str, bool] = {}

            def is_archived(node_id: str) -> bool:
                if node_id in archived_cache:
                    return archived_cache[node_id]
                trail: list[str] = []
                current: str | None = node_id
                archived = False
                while current is not None:
                    if current in archived_cache:
                        archived = archived_cache[current]
                        break
                    trail.append(current)
                    current_row = by_id[current]
                    if current_row["archived_at"] is not None:
                        archived = True
                        break
                    current = current_row["parent_id"]
                for visited in trail:
                    archived_cache[visited] = archived
                return archived

            def visible(node_id: str) -> bool:
                return include_archived or not is_archived(node_id)

            children: dict[str, list[str]] = {}
            for row in rows:
                if row["parent_id"] is not None:
                    children.setdefault(row["parent_id"], []).append(row["id"])
            subtree_ids: set[str] | None = None
            if branch_key is not None:
                branch = by_id.get(branch_key)
                if branch is None:
                    raise TaskTreeError(
                        ErrorCode.NOT_FOUND,
                        "Node was not found.",
                        details={"entity": "node", "id": branch_key},
                    )
                if branch["kind"] != "branch":
                    raise TaskTreeError(
                        ErrorCode.INVALID_NODE_KIND,
                        "branch_id must refer to a branch node.",
                        details={
                            "field": "branch_id",
                            "node_id": branch_key,
                            "kind": branch["kind"],
                            "expected": "branch",
                        },
                    )
                if not include_archived and is_archived(branch_key):
                    raise TaskTreeError(
                        ErrorCode.ARCHIVED,
                        "The branch is archived. Re-read with include_archived=true to search its subtree.",
                        details={"node_id": branch_key},
                    )
                subtree_ids = set()
                stack = [branch_key]
                while stack:
                    current_id = stack.pop()
                    if current_id in subtree_ids:
                        continue
                    subtree_ids.add(current_id)
                    stack.extend(children.get(current_id, []))
            else:
                subtree_ids = None

            def in_scope(node_id: str) -> bool:
                return subtree_ids is None or node_id in subtree_ids

            def contains(*values: str) -> bool:
                return any(needle in value.casefold() for value in values)

            def location(node_id: str) -> dict[str, Any]:
                owner = by_id[node_id]
                return {
                    "node_id": node_id,
                    "node_title": owner["title"],
                    "node_kind": owner["kind"],
                    "archived": is_archived(node_id),
                }

            matches: list[dict[str, Any]] = []
            for row in rows:
                if (
                    not in_scope(row["id"])
                    or not visible(row["id"])
                    or not contains(row["title"], row["brief"])
                ):
                    continue
                source_text = row["title"] if needle in row["title"].casefold() else row["brief"]
                matches.append(
                    {
                        "type": "node",
                        "id": row["id"],
                        **location(row["id"]),
                        "title": row["title"],
                        "snippet": _make_snippet(source_text, query_value),
                        "created_at": row["created_at"],
                    }
                )

            documents = conn.execute(
                """
                SELECT d.id AS document_id, d.node_id, d.role, r.id AS revision_id,
                       r.revision_no, r.title, r.content, r.created_at AS revision_created_at
                FROM documents d
                JOIN document_revisions r ON r.document_id = d.id
                JOIN nodes n ON n.id = d.node_id
                WHERE n.project_id = ?
                  AND r.revision_no = (
                      SELECT MAX(r2.revision_no) FROM document_revisions r2
                      WHERE r2.document_id = d.id
                  )
                ORDER BY r.created_at, d.id
                """,
                (project["id"],),
            ).fetchall()
            for row in documents:
                if (
                    not in_scope(row["node_id"])
                    or not visible(row["node_id"])
                    or not contains(row["title"], row["content"])
                ):
                    continue
                source_text = row["title"] if needle in row["title"].casefold() else row["content"]
                matches.append(
                    {
                        "type": "document",
                        "id": row["document_id"],
                        **location(row["node_id"]),
                        "title": row["title"],
                        "role": row["role"],
                        "revision_id": row["revision_id"],
                        "revision_no": row["revision_no"],
                        "snippet": _make_snippet(source_text, query_value),
                        "created_at": row["revision_created_at"],
                    }
                )

            outputs = conn.execute(
                """
                SELECT o.id, o.node_id, o.kind, o.title, o.summary, o.created_at
                FROM outputs o JOIN nodes n ON n.id = o.node_id
                WHERE n.project_id = ?
                ORDER BY o.created_at, o.id
                """,
                (project["id"],),
            ).fetchall()
            for row in outputs:
                if (
                    not in_scope(row["node_id"])
                    or not visible(row["node_id"])
                    or not contains(row["title"], row["summary"])
                ):
                    continue
                source_text = row["title"] if needle in row["title"].casefold() else row["summary"]
                matches.append(
                    {
                        "type": "output",
                        "id": row["id"],
                        **location(row["node_id"]),
                        "title": row["title"],
                        "output_kind": row["kind"],
                        "snippet": _make_snippet(source_text, query_value),
                        "created_at": row["created_at"],
                    }
                )

            sediments = conn.execute(
                """
                SELECT s.id, s.target_node_id, s.source_node_id, s.summary, s.created_at
                FROM sediments s JOIN nodes n ON n.id = s.target_node_id
                WHERE n.project_id = ?
                ORDER BY s.created_at, s.id
                """,
                (project["id"],),
            ).fetchall()
            for row in sediments:
                if (
                    not in_scope(row["target_node_id"])
                    or not visible(row["target_node_id"])
                    or not contains(row["summary"])
                ):
                    continue
                matches.append(
                    {
                        "type": "sediment",
                        "id": row["id"],
                        **location(row["target_node_id"]),
                        "title": None,
                        "source_node_id": row["source_node_id"],
                        "snippet": _make_snippet(row["summary"], query_value),
                        "created_at": row["created_at"],
                    }
                )

            matches = [item for item in matches if item["type"] in selected_set]
            page = matches[offset : offset + page_limit]
            has_more = offset + len(page) < len(matches)
            return {
                "query": query_value,
                "limit": page_limit,
                "include_archived": include_archived,
                "types": list(selected_types),
                "branch_id": branch_key,
                "total_matches": len(matches),
                "items": page,
                "truncated": has_more,
                "next_cursor": (
                    _encode_scoped_cursor(
                        offset + page_limit,
                        scope="search",
                        context=cursor_context,
                    )
                    if has_more
                    else None
                ),
            }

    # ------------------------------------------------------------------
    # Documents (append-only revisions)
    # ------------------------------------------------------------------

    def doc_create(
        self,
        node_id: str,
        *,
        title: str,
        content: str,
        role: str = "material",
        note: str | None = None,
    ) -> dict[str, Any]:
        node_key = _require_id(node_id, "node_id")
        role_value = require_choice(role, "role", ("material", "summary"))
        title_value = require_text(title, "title", max_length=MAX_TITLE_LENGTH, single_line=True)
        content_value = require_text(
            content,
            "content",
            max_length=MAX_DOC_CONTENT_LENGTH,
            allow_empty=True,
            strip=False,
        )
        note_value = optional_text(note, "note", max_length=MAX_DOC_NOTE_LENGTH)

        with self.db.write_tx() as conn:
            _, now = self._now_pair()
            project = self._project(conn)
            node = self._node_row(conn, node_key, now)
            if self._is_archived(conn, node_key):
                raise TaskTreeError(
                    ErrorCode.ARCHIVED,
                    "The node's branch is archived; restore it before adding documents.",
                    details={"node_id": node_key},
                )
            if role_value == "summary":
                if node["kind"] != "branch":
                    raise TaskTreeError(
                        ErrorCode.INVALID_ARGUMENT,
                        "Summary documents can only be attached to branches.",
                        details={
                            "field": "role",
                            "role": "summary",
                            "node_kind": node["kind"],
                        },
                    )
                existing = conn.execute(
                    """
                    SELECT d.id, MAX(r.revision_no) AS latest_revision
                    FROM documents d JOIN document_revisions r ON r.document_id = d.id
                    WHERE d.node_id = ? AND d.role = 'summary'
                    GROUP BY d.id LIMIT 1
                    """,
                    (node_key,),
                ).fetchone()
                if existing is not None:
                    raise TaskTreeError(
                        ErrorCode.REVISION_CONFLICT,
                        "This branch already has a summary document; create a new revision instead.",
                        details={
                            "node_id": node_key,
                            "existing_document_id": existing["id"],
                            "latest_revision": existing["latest_revision"],
                            "role": "summary",
                        },
                    )

            document_id = str(uuid.uuid4())
            revision_id = str(uuid.uuid4())
            digest = _content_sha256(content_value)
            conn.execute(
                "INSERT INTO documents(id, node_id, role, created_by, created_at) VALUES (?, ?, ?, ?, ?)",
                (document_id, node_key, role_value, self.actor, now),
            )
            conn.execute(
                """
                INSERT INTO document_revisions(
                    id, document_id, revision_no, title, content, content_sha256, note, created_by, created_at
                ) VALUES (?, ?, 1, ?, ?, ?, ?, ?, ?)
                """,
                (
                    revision_id,
                    document_id,
                    title_value,
                    content_value,
                    digest,
                    note_value,
                    self.actor,
                    now,
                ),
            )
            self._event(
                conn,
                project["id"],
                "document.created",
                "document",
                document_id,
                {
                    "node_id": node_key,
                    "role": role_value,
                    "revision_no": 1,
                    "content_sha256": digest,
                },
                now,
            )
            doc_row = conn.execute(
                "SELECT id, node_id, role, created_by, created_at FROM documents WHERE id = ?",
                (document_id,),
            ).fetchone()
            rev_row = conn.execute(
                """
                SELECT id, revision_no, title, content_sha256, note, created_by, created_at
                FROM document_revisions WHERE id = ?
                """,
                (revision_id,),
            ).fetchone()
            return self._doc_result(doc_row, rev_row)

    def doc_revise(
        self,
        document_id: str,
        *,
        base_revision: int,
        title: str,
        content: str,
        note: str | None = None,
    ) -> dict[str, Any]:
        doc_key = _require_id(document_id, "document_id")
        base = require_int(base_revision, "base_revision", minimum=1)
        title_value = require_text(title, "title", max_length=MAX_TITLE_LENGTH, single_line=True)
        content_value = require_text(
            content,
            "content",
            max_length=MAX_DOC_CONTENT_LENGTH,
            allow_empty=True,
            strip=False,
        )
        note_value = optional_text(note, "note", max_length=MAX_DOC_NOTE_LENGTH)

        with self.db.write_tx() as conn:
            _, now = self._now_pair()
            project = self._project(conn)
            doc = conn.execute(
                "SELECT id, node_id, role, created_by, created_at FROM documents WHERE id = ?",
                (doc_key,),
            ).fetchone()
            if doc is None:
                raise TaskTreeError(
                    ErrorCode.NOT_FOUND,
                    "Document was not found.",
                    details={"entity": "document", "id": doc_key},
                )
            if self._is_archived(conn, doc["node_id"]):
                raise TaskTreeError(
                    ErrorCode.ARCHIVED,
                    "The document's branch is archived; restore it before revising.",
                    details={"node_id": doc["node_id"]},
                )
            current = int(
                conn.execute(
                    "SELECT MAX(revision_no) FROM document_revisions WHERE document_id = ?",
                    (doc_key,),
                ).fetchone()[0]
            )
            if base != current:
                raise TaskTreeError(
                    ErrorCode.REVISION_CONFLICT,
                    "The document has a newer revision; read it and rebase the change.",
                    details={
                        "document_id": doc_key,
                        "base_revision": base,
                        "latest_revision": current,
                    },
                )
            new_number = current + 1
            revision_id = str(uuid.uuid4())
            digest = _content_sha256(content_value)
            conn.execute(
                """
                INSERT INTO document_revisions(
                    id, document_id, revision_no, title, content, content_sha256, note, created_by, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    revision_id,
                    doc_key,
                    new_number,
                    title_value,
                    content_value,
                    digest,
                    note_value,
                    self.actor,
                    now,
                ),
            )
            self._event(
                conn,
                project["id"],
                "document.revised",
                "document",
                doc_key,
                {
                    "role": doc["role"],
                    "revision_no": new_number,
                    "previous_revision": current,
                    "content_sha256": digest,
                },
                now,
            )
            rev_row = conn.execute(
                """
                SELECT id, revision_no, title, content_sha256, note, created_by, created_at
                FROM document_revisions WHERE id = ?
                """,
                (revision_id,),
            ).fetchone()
            return self._doc_result(doc, rev_row)

    # ------------------------------------------------------------------
    # Claims, outputs, and sedimentation
    # ------------------------------------------------------------------

    def leaf_claim(
        self, leaf_id: str, *, lease_seconds: int = DEFAULT_LEASE_SECONDS
    ) -> dict[str, Any]:
        leaf_key = _require_id(leaf_id, "leaf_id")
        ttl = require_int(
            lease_seconds,
            "lease_seconds",
            minimum=MIN_LEASE_SECONDS,
            maximum=MAX_LEASE_SECONDS,
        )
        with self.db.write_tx() as conn:
            now_dt, now = self._now_pair()
            project = self._project(conn)
            row = self._node_row(conn, leaf_key, now)
            if self._is_archived(conn, leaf_key):
                raise TaskTreeError(
                    ErrorCode.NOT_CLAIMABLE,
                    "Archived leaves cannot be claimed.",
                    details={"leaf_id": leaf_key, "status": "archived"},
                )
            if row["kind"] != "leaf":
                raise TaskTreeError(
                    ErrorCode.NOT_CLAIMABLE,
                    "Only leaf nodes can be claimed.",
                    details={"leaf_id": leaf_key, "kind": row["kind"]},
                )
            if row["status"] != "open":
                raise TaskTreeError(
                    ErrorCode.NOT_CLAIMABLE,
                    "The leaf is not open for claiming.",
                    details={"leaf_id": leaf_key, "status": row["effective_status"]},
                )

            open_claim = conn.execute(
                "SELECT id, actor, expires_at FROM claims WHERE leaf_id = ? AND released_at IS NULL",
                (leaf_key,),
            ).fetchone()
            if open_claim is not None:
                if open_claim["expires_at"] > now:
                    raise TaskTreeError(
                        ErrorCode.CLAIM_HELD,
                        "The leaf is already claimed by another active lease.",
                        details={
                            "leaf_id": leaf_key,
                            "held_by": open_claim["actor"],
                            "expires_at": open_claim["expires_at"],
                        },
                    )
                conn.execute(
                    "UPDATE claims SET released_at = ?, release_reason = 'expired' WHERE id = ?",
                    (now, open_claim["id"]),
                )

            fence = int(row["fence_seq"]) + 1
            claim_id = str(uuid.uuid4())
            expires_at = format_time(now_dt + timedelta(seconds=ttl))
            conn.execute(
                "UPDATE nodes SET fence_seq = ?, updated_at = ? WHERE id = ?",
                (fence, now, leaf_key),
            )
            conn.execute(
                """
                INSERT INTO claims(
                    id, leaf_id, actor, fence, lease_seconds, acquired_at,
                    last_renewed_at, expires_at, released_at, release_reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL)
                """,
                (claim_id, leaf_key, self.actor, fence, ttl, now, now, expires_at),
            )
            self._event(
                conn,
                project["id"],
                "leaf.claimed",
                "claim",
                claim_id,
                {
                    "leaf_id": leaf_key,
                    "fence": fence,
                    "lease_seconds": ttl,
                    "expires_at": expires_at,
                },
                now,
            )
            claim_row = conn.execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()
            result = self._claim_dict(claim_row)
            result["effective_status"] = "in_progress"
            return result

    def _require_claim(
        self,
        conn: Any,
        leaf_id: str,
        claim_id: str,
        fence: int,
        now: str,
    ) -> tuple[Any, Any]:
        claim = conn.execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()
        node = conn.execute("SELECT * FROM nodes WHERE id = ?", (leaf_id,)).fetchone()
        if (
            claim is None
            or node is None
            or claim["leaf_id"] != leaf_id
            or claim["fence"] != fence
            or claim["actor"] != self.actor
        ):
            raise TaskTreeError(
                ErrorCode.INVALID_CLAIM,
                "Claim credentials do not match the active claim.",
            )
        if node["kind"] != "leaf":
            raise TaskTreeError(
                ErrorCode.FENCE_STALE,
                "These claim credentials have been superseded by a newer claim or lifecycle state.",
            )
        if claim["released_at"] is not None:
            if claim["release_reason"] == "expired" and node["fence_seq"] == claim["fence"]:
                raise TaskTreeError(
                    ErrorCode.CLAIM_EXPIRED,
                    "The claim lease expired. Claim the leaf again to obtain a new fence.",
                )
            raise TaskTreeError(
                ErrorCode.FENCE_STALE,
                "These claim credentials have been superseded by a newer claim or lifecycle state.",
            )
        if claim["expires_at"] <= now:
            raise TaskTreeError(
                ErrorCode.CLAIM_EXPIRED,
                "The claim lease has expired. Claim the leaf again to obtain a new fence.",
                details={"expires_at": claim["expires_at"]},
            )
        return claim, node

    @staticmethod
    def _credential_args(leaf_id: Any, claim_id: Any, fence: Any) -> tuple[str, str, int]:
        return (
            _require_id(leaf_id, "leaf_id"),
            require_text(claim_id, "claim_id", max_length=MAX_ID_LENGTH, single_line=True),
            require_int(fence, "fence", minimum=1),
        )

    def leaf_renew(
        self,
        leaf_id: str,
        *,
        claim_id: str,
        fence: int,
        lease_seconds: int | None = None,
    ) -> dict[str, Any]:
        leaf_key, claim_key, fence_value = self._credential_args(leaf_id, claim_id, fence)
        if lease_seconds is not None:
            lease_seconds = require_int(
                lease_seconds,
                "lease_seconds",
                minimum=MIN_LEASE_SECONDS,
                maximum=MAX_LEASE_SECONDS,
            )
        with self.db.write_tx() as conn:
            now_dt, now = self._now_pair()
            project = self._project(conn)
            claim, _ = self._require_claim(conn, leaf_key, claim_key, fence_value, now)
            ttl = int(lease_seconds if lease_seconds is not None else claim["lease_seconds"])
            expires_at = format_time(now_dt + timedelta(seconds=ttl))
            conn.execute(
                "UPDATE claims SET last_renewed_at = ?, expires_at = ?, lease_seconds = ? WHERE id = ?",
                (now, expires_at, ttl, claim_key),
            )
            self._event(
                conn,
                project["id"],
                "leaf.renewed",
                "claim",
                claim_key,
                {
                    "leaf_id": leaf_key,
                    "fence": fence_value,
                    "lease_seconds": ttl,
                    "expires_at": expires_at,
                },
                now,
            )
            return self._claim_dict(
                conn.execute("SELECT * FROM claims WHERE id = ?", (claim_key,)).fetchone()
            )

    def leaf_release(self, leaf_id: str, *, claim_id: str, fence: int) -> dict[str, Any]:
        leaf_key, claim_key, fence_value = self._credential_args(leaf_id, claim_id, fence)
        with self.db.write_tx() as conn:
            _, now = self._now_pair()
            project = self._project(conn)
            self._require_claim(conn, leaf_key, claim_key, fence_value, now)
            conn.execute(
                "UPDATE claims SET released_at = ?, release_reason = 'released' WHERE id = ?",
                (now, claim_key),
            )
            self._event(
                conn,
                project["id"],
                "leaf.released",
                "claim",
                claim_key,
                {"leaf_id": leaf_key, "fence": fence_value},
                now,
            )
            return self._claim_dict(
                conn.execute("SELECT * FROM claims WHERE id = ?", (claim_key,)).fetchone()
            )

    def leaf_finish(
        self,
        leaf_id: str,
        *,
        claim_id: str,
        fence: int,
        outcome: str,
        closing_note: str | None = None,
    ) -> dict[str, Any]:
        leaf_key, claim_key, fence_value = self._credential_args(leaf_id, claim_id, fence)
        outcome_value = require_choice(outcome, "outcome", TERMINAL_STATUSES)
        note_value = optional_text(closing_note, "closing_note", max_length=MAX_CLOSING_NOTE_LENGTH)
        with self.db.write_tx() as conn:
            _, now = self._now_pair()
            project = self._project(conn)
            _, node = self._require_claim(conn, leaf_key, claim_key, fence_value, now)
            reason = "completed" if outcome_value == "done" else "dropped"
            conn.execute(
                "UPDATE claims SET released_at = ?, release_reason = ? WHERE id = ?",
                (now, reason, claim_key),
            )
            new_revision = int(node["revision"]) + 1
            conn.execute(
                """
                UPDATE nodes
                SET status = ?, blocked_reason = NULL, revision = ?, updated_at = ?
                WHERE id = ?
                """,
                (outcome_value, new_revision, now, leaf_key),
            )
            self._event(
                conn,
                project["id"],
                "leaf.finished",
                "node",
                leaf_key,
                {
                    "claim_id": claim_key,
                    "fence": fence_value,
                    "outcome": outcome_value,
                    "closing_note": note_value,
                    "previous_revision": node["revision"],
                    "revision": new_revision,
                },
                now,
            )
            return {
                "leaf_id": leaf_key,
                "claim_id": claim_key,
                "fence": fence_value,
                "outcome": outcome_value,
                "effective_status": outcome_value,
                "revision": new_revision,
                "closed_at": now,
                "closing_note": note_value,
            }

    @staticmethod
    def _replay_idempotent(
        conn: Any,
        *,
        project_id: str,
        actor: str,
        operation: str,
        key: str | None,
        request_sha256: str,
    ) -> dict[str, Any] | None:
        if key is None:
            return None
        row = conn.execute(
            """
            SELECT request_sha256, result_json FROM idempotency_keys
            WHERE project_id = ? AND actor = ? AND operation = ? AND key = ?
            """,
            (project_id, actor, operation, key),
        ).fetchone()
        if row is None:
            return None
        if row["request_sha256"] != request_sha256:
            raise TaskTreeError(
                ErrorCode.IDEMPOTENCY_CONFLICT,
                "This idempotency_key was already used for a different request.",
                details={"operation": operation, "idempotency_key": key},
            )
        return dict(json.loads(row["result_json"]))

    @staticmethod
    def _remember_idempotent(
        conn: Any,
        *,
        project_id: str,
        actor: str,
        operation: str,
        key: str | None,
        request_sha256: str,
        result: dict[str, Any],
        now: str,
    ) -> None:
        if key is None:
            return
        conn.execute(
            """
            INSERT INTO idempotency_keys(
                project_id, actor, operation, key, request_sha256, result_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                project_id,
                actor,
                operation,
                key,
                request_sha256,
                json.dumps(result, ensure_ascii=False, separators=(",", ":")),
                now,
            ),
        )

    def output_add(
        self,
        leaf_id: str,
        *,
        claim_id: str,
        fence: int,
        kind: str,
        title: str,
        summary: str | None = None,
        ref: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        leaf_key, claim_key, fence_value = self._credential_args(leaf_id, claim_id, fence)
        kind_value = require_text(kind, "kind", max_length=MAX_OUTPUT_KIND_LENGTH, single_line=True)
        title_value = require_text(title, "title", max_length=MAX_TITLE_LENGTH, single_line=True)
        summary_value = (
            ""
            if summary is None
            else require_text(
                summary,
                "summary",
                max_length=MAX_OUTPUT_SUMMARY_LENGTH,
                allow_empty=True,
            )
        )
        ref_value = optional_text(ref, "ref", max_length=MAX_OUTPUT_REF_LENGTH)
        idempotency_value = (
            None
            if idempotency_key is None
            else require_text(
                idempotency_key,
                "idempotency_key",
                max_length=MAX_IDEMPOTENCY_KEY_LENGTH,
                single_line=True,
            )
        )
        request_sha256 = _request_sha256(
            {
                "leaf_id": leaf_key,
                "claim_id": claim_key,
                "fence": fence_value,
                "kind": kind_value,
                "title": title_value,
                "summary": summary_value,
                "ref": ref_value,
            }
        )

        with self.db.write_tx() as conn:
            _, now = self._now_pair()
            project = self._project(conn)
            replayed = self._replay_idempotent(
                conn,
                project_id=project["id"],
                actor=self.actor,
                operation="output_add",
                key=idempotency_value,
                request_sha256=request_sha256,
            )
            if replayed is not None:
                return replayed
            node = conn.execute("SELECT id FROM nodes WHERE id = ?", (leaf_key,)).fetchone()
            if node is None:
                raise TaskTreeError(
                    ErrorCode.NOT_FOUND,
                    "Node was not found.",
                    details={"entity": "node", "id": leaf_key},
                )
            self._require_claim(conn, leaf_key, claim_key, fence_value, now)
            output_id = str(uuid.uuid4())
            conn.execute(
                """
                INSERT INTO outputs(id, node_id, claim_id, kind, title, summary, ref, created_by, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    output_id,
                    leaf_key,
                    claim_key,
                    kind_value,
                    title_value,
                    summary_value,
                    ref_value,
                    self.actor,
                    now,
                ),
            )
            self._event(
                conn,
                project["id"],
                "output.created",
                "output",
                output_id,
                {
                    "leaf_id": leaf_key,
                    "claim_id": claim_key,
                    "fence": fence_value,
                    "kind": kind_value,
                    "title": title_value,
                },
                now,
            )
            result = {
                "id": output_id,
                "node_id": leaf_key,
                "kind": kind_value,
                "title": title_value,
                "summary": summary_value,
                "ref": ref_value,
                "created_by": self.actor,
                "created_at": now,
            }
            self._remember_idempotent(
                conn,
                project_id=project["id"],
                actor=self.actor,
                operation="output_add",
                key=idempotency_value,
                request_sha256=request_sha256,
                result=result,
                now=now,
            )
            return result

    def output_get(self, output_id: str, *, include_archived: bool = False) -> dict[str, Any]:
        """Return one output's complete record, including its full summary and ref.

        This is a read-only lookup for an id returned by search or node_get. It never
        exposes the claim credential that authorized creation of the output.
        """

        output_key = _require_id(output_id, "output_id")
        include_archived = require_bool(include_archived, "include_archived")
        with self.db.read_tx() as conn:
            row = conn.execute(
                """
                SELECT id, node_id, kind, title, summary, ref, created_by, created_at
                FROM outputs WHERE id = ?
                """,
                (output_key,),
            ).fetchone()
            if row is None:
                raise TaskTreeError(
                    ErrorCode.NOT_FOUND,
                    "Output was not found.",
                    details={"entity": "output", "id": output_key},
                )
            if not include_archived and self._is_archived(conn, row["node_id"]):
                raise TaskTreeError(
                    ErrorCode.ARCHIVED,
                    "The output's leaf is archived. Re-read with include_archived=true to inspect it.",
                    details={"node_id": row["node_id"]},
                )
            return {"output": dict(row)}

    def sediment_add(
        self,
        target_node_id: str,
        *,
        source_node_id: str,
        summary: str,
        source_output_id: str | None = None,
        source_doc_revision_id: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        target_key = _require_id(target_node_id, "target_node_id")
        source_key = _require_id(source_node_id, "source_node_id")
        summary_value = require_text(summary, "summary", max_length=MAX_SEDIMENT_SUMMARY_LENGTH)
        if (source_output_id is None) == (source_doc_revision_id is None):
            raise TaskTreeError(
                ErrorCode.INVALID_ARGUMENT,
                "Provide exactly one of source_output_id or source_doc_revision_id.",
                details={"field": "source_output_id"},
            )
        output_key = (
            None if source_output_id is None else _require_id(source_output_id, "source_output_id")
        )
        revision_key = (
            None
            if source_doc_revision_id is None
            else _require_id(source_doc_revision_id, "source_doc_revision_id")
        )
        idempotency_value = (
            None
            if idempotency_key is None
            else require_text(
                idempotency_key,
                "idempotency_key",
                max_length=MAX_IDEMPOTENCY_KEY_LENGTH,
                single_line=True,
            )
        )
        request_sha256 = _request_sha256(
            {
                "target_node_id": target_key,
                "source_node_id": source_key,
                "summary": summary_value,
                "source_output_id": output_key,
                "source_doc_revision_id": revision_key,
            }
        )

        with self.db.write_tx() as conn:
            _, now = self._now_pair()
            project = self._project(conn)
            replayed = self._replay_idempotent(
                conn,
                project_id=project["id"],
                actor=self.actor,
                operation="sediment_add",
                key=idempotency_value,
                request_sha256=request_sha256,
            )
            if replayed is not None:
                return replayed
            target = self._node_row(conn, target_key, now)
            if target["kind"] != "branch":
                raise TaskTreeError(
                    ErrorCode.INVALID_NODE_KIND,
                    "Sediment can only be added to a branch node.",
                    details={
                        "node_id": target_key,
                        "kind": target["kind"],
                        "expected": "branch",
                    },
                )
            if self._is_archived(conn, target_key):
                raise TaskTreeError(
                    ErrorCode.ARCHIVED,
                    "The target branch is archived; restore it before adding sediment.",
                    details={"node_id": target_key},
                )
            source = conn.execute("SELECT * FROM nodes WHERE id = ?", (source_key,)).fetchone()
            if source is None:
                raise TaskTreeError(
                    ErrorCode.NOT_FOUND,
                    "Source node was not found.",
                    details={"entity": "node", "id": source_key},
                )
            if source["kind"] != "leaf" and source["promoted_at"] is None:
                raise TaskTreeError(
                    ErrorCode.INVALID_ARGUMENT,
                    "Sediment source must be a leaf or a branch promoted from a leaf.",
                    details={
                        "field": "source_node_id",
                        "source_node_id": source_key,
                        "source_kind": source["kind"],
                    },
                )
            if output_key is not None:
                source_obj = conn.execute(
                    "SELECT id, node_id FROM outputs WHERE id = ?", (output_key,)
                ).fetchone()
                if source_obj is None:
                    raise TaskTreeError(
                        ErrorCode.NOT_FOUND,
                        "Source output was not found.",
                        details={"entity": "output", "id": output_key},
                    )
                if source_obj["node_id"] != source_key:
                    raise TaskTreeError(
                        ErrorCode.INVALID_ARGUMENT,
                        "The source output does not belong to source_node_id.",
                        details={
                            "field": "source_output_id",
                            "output_node_id": source_obj["node_id"],
                            "source_node_id": source_key,
                        },
                    )
            else:
                source_obj = conn.execute(
                    """
                    SELECT r.id, r.revision_no, d.node_id
                    FROM document_revisions r JOIN documents d ON d.id = r.document_id
                    WHERE r.id = ?
                    """,
                    (revision_key,),
                ).fetchone()
                if source_obj is None:
                    raise TaskTreeError(
                        ErrorCode.NOT_FOUND,
                        "Source document revision was not found.",
                        details={"entity": "document_revision", "id": revision_key},
                    )
                if source_obj["node_id"] != source_key:
                    raise TaskTreeError(
                        ErrorCode.INVALID_ARGUMENT,
                        "The source document revision does not belong to source_node_id.",
                        details={
                            "field": "source_doc_revision_id",
                            "document_node_id": source_obj["node_id"],
                            "source_node_id": source_key,
                        },
                    )

            sediment_id = str(uuid.uuid4())
            conn.execute(
                """
                INSERT INTO sediments(
                    id, target_node_id, source_node_id, source_output_id,
                    source_doc_revision_id, summary, created_by, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sediment_id,
                    target_key,
                    source_key,
                    output_key,
                    revision_key,
                    summary_value,
                    self.actor,
                    now,
                ),
            )
            self._event(
                conn,
                project["id"],
                "sediment.created",
                "sediment",
                sediment_id,
                {
                    "target_node_id": target_key,
                    "source_node_id": source_key,
                    "source_output_id": output_key,
                    "source_doc_revision_id": revision_key,
                    "summary": summary_value,
                },
                now,
            )
            result = {
                "id": sediment_id,
                "target_node_id": target_key,
                "source_node_id": source_key,
                "source_output_id": output_key,
                "source_doc_revision_id": revision_key,
                "summary": summary_value,
                "created_by": self.actor,
                "created_at": now,
            }
            self._remember_idempotent(
                conn,
                project_id=project["id"],
                actor=self.actor,
                operation="sediment_add",
                key=idempotency_value,
                request_sha256=request_sha256,
                result=result,
                now=now,
            )
            return result

    def sediment_get(self, sediment_id: str, *, include_archived: bool = False) -> dict[str, Any]:
        """Return one sediment's complete record without loading its source bodies.

        Visibility follows the target node. References to evidence remain readable even
        when a source node is archived or has since been promoted.
        """

        sediment_key = _require_id(sediment_id, "sediment_id")
        include_archived = require_bool(include_archived, "include_archived")
        with self.db.read_tx() as conn:
            row = conn.execute(
                """
                SELECT id, target_node_id, source_node_id, source_output_id,
                       source_doc_revision_id, summary, created_by, created_at
                FROM sediments WHERE id = ?
                """,
                (sediment_key,),
            ).fetchone()
            if row is None:
                raise TaskTreeError(
                    ErrorCode.NOT_FOUND,
                    "Sediment was not found.",
                    details={"entity": "sediment", "id": sediment_key},
                )
            if not include_archived and self._is_archived(conn, row["target_node_id"]):
                raise TaskTreeError(
                    ErrorCode.ARCHIVED,
                    "The sediment's target branch is archived. Re-read with include_archived=true to inspect it.",
                    details={"node_id": row["target_node_id"]},
                )
            return {"sediment": dict(row)}

    # ------------------------------------------------------------------
    # Portable snapshots (M3)
    # ------------------------------------------------------------------

    def export_snapshot(self) -> dict[str, Any]:
        """Return one consistent, self-contained JSON snapshot of the project."""

        from .. import __version__

        with self.db.read_tx() as conn:
            project = self._project(conn)
            node_rows = [
                dict(row)
                for row in conn.execute("SELECT * FROM nodes ORDER BY created_at, id").fetchall()
            ]
            node_map = {row["id"]: row for row in node_rows}
            child_ids: dict[str, list[str]] = defaultdict(list)
            for row in node_rows:
                if row["parent_id"] is not None:
                    child_ids[row["parent_id"]].append(row["id"])
            for values in child_ids.values():
                values.sort(key=lambda node_id: (node_map[node_id]["created_at"], node_id))
            ordered_nodes: list[dict[str, Any]] = []
            seen: set[str] = set()
            stack = [project["root_node_id"]]
            while stack:
                node_id = stack.pop()
                if node_id in seen or node_id not in node_map:
                    continue
                seen.add(node_id)
                ordered_nodes.append(node_map[node_id])
                stack.extend(reversed(child_ids.get(node_id, [])))
            # Never drop an unexpected detached row from the export; import will
            # reject a structurally invalid tree with a clear error.
            ordered_nodes.extend(row for row in node_rows if row["id"] not in seen)

            def rows(sql: str) -> list[dict[str, Any]]:
                return [dict(row) for row in conn.execute(sql).fetchall()]

            data: dict[str, Any] = {
                "project": project,
                "nodes": ordered_nodes,
                "documents": rows("SELECT * FROM documents ORDER BY created_at, id"),
                "document_revisions": rows(
                    "SELECT * FROM document_revisions ORDER BY document_id, revision_no, id"
                ),
                "claims": rows("SELECT * FROM claims ORDER BY leaf_id, fence, id"),
                "outputs": rows("SELECT * FROM outputs ORDER BY created_at, id"),
                "sediments": rows("SELECT * FROM sediments ORDER BY created_at, id"),
                "events": rows("SELECT * FROM events ORDER BY seq"),
                "idempotency_keys": rows(
                    "SELECT * FROM idempotency_keys "
                    "ORDER BY created_at, project_id, actor, operation, key"
                ),
            }
            _, exported_at = self._now_pair()
            return build_snapshot_envelope(
                data,
                exported_at=exported_at,
                generator_version=__version__,
            )

    def export_markdown(self) -> str:
        """Render a human-review Markdown view; JSON remains the restore format."""

        return render_snapshot_markdown(self.export_snapshot())

    @classmethod
    def import_snapshot(
        cls,
        workspace: str | Path,
        *,
        actor: str,
        snapshot: dict[str, Any],
        clock: Clock | None = None,
        busy_timeout_ms: int = DEFAULT_BUSY_TIMEOUT_MS,
    ) -> dict[str, Any]:
        """Restore a validated snapshot into a new workspace, never overwriting one."""

        actor_value = _normalize_actor(actor)
        timeout = require_int(busy_timeout_ms, "busy_timeout_ms", minimum=0, maximum=600_000)
        clock_obj: Clock = clock if clock is not None else SystemClock()
        _, now = cls._now_from_clock(clock_obj)
        data = validate_snapshot(snapshot)

        ws = Path(workspace)
        if ws.exists() and not ws.is_dir():
            raise TaskTreeError(
                ErrorCode.INVALID_ARGUMENT,
                "workspace must be a directory.",
                details={"field": "workspace"},
            )
        db_path = workspace_db_path(ws)
        if db_path.exists():
            raise TaskTreeError(
                ErrorCode.PROJECT_EXISTS,
                "The workspace already has a task-tree database; import never overwrites it.",
            )
        temp_path = db_path.parent / f".tree.db.import-{uuid.uuid4().hex}.tmp"
        temp_db: Database | None = None
        schema_version = 0
        created_dirs: list[Path] = []
        published = False
        try:
            # Create only missing directories, shallowest first, and remember
            # exactly which ones this call created so a failed import can put
            # the filesystem back the way it found it.
            missing: set[Path] = set()
            for directory in (ws, db_path.parent):
                cursor = directory
                while not cursor.exists():
                    missing.add(cursor)
                    if cursor.parent == cursor:
                        break
                    cursor = cursor.parent
            for directory in sorted(missing, key=lambda item: len(item.parts)):
                try:
                    directory.mkdir()
                except FileExistsError:
                    if not directory.is_dir():
                        raise OSError("workspace path component is not a directory") from None
                else:
                    created_dirs.append(directory)
            if not ws.is_dir():
                raise TaskTreeError(
                    ErrorCode.INVALID_ARGUMENT,
                    "workspace must be a directory.",
                    details={"field": "workspace"},
                )
            temp_db = Database.open(temp_path, now=now, busy_timeout_ms=timeout)
            temp_tree = cls(temp_db, actor=actor_value, clock=clock_obj)
            with temp_db.write_tx(integrity_code=ErrorCode.SNAPSHOT_INVALID) as conn:
                temp_tree._write_snapshot_data(conn, data)
                if conn.execute("PRAGMA foreign_key_check").fetchall():
                    raise TaskTreeError(
                        ErrorCode.SNAPSHOT_INVALID,
                        "Snapshot references an entity that does not exist.",
                    )
            try:
                temp_db.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            except sqlite3.Error as exc:
                raise TaskTreeError(
                    ErrorCode.STORAGE_ERROR,
                    "The imported workspace could not be finalized.",
                ) from exc
            schema_version = temp_db.schema_version()
            temp_db.close()
            temp_db = None
            if os.name == "nt":
                os.rename(temp_path, db_path)
            else:
                os.link(temp_path, db_path)
                os.unlink(temp_path)
            published = True
        except FileExistsError:
            raise TaskTreeError(
                ErrorCode.PROJECT_EXISTS,
                "The workspace already has a task-tree database; import never overwrites it.",
            ) from None
        except TaskTreeError:
            raise
        except OSError as exc:
            raise TaskTreeError(
                ErrorCode.STORAGE_ERROR,
                "The imported snapshot could not be published to the workspace.",
            ) from exc
        finally:
            if temp_db is not None:
                temp_db.close()
            if not published:
                for suffix in ("", "-wal", "-shm"):
                    with contextlib.suppress(OSError):
                        Path(str(temp_path) + suffix).unlink()
                for directory in reversed(created_dirs):
                    with contextlib.suppress(OSError):
                        directory.rmdir()

        return {
            "project": dict(data["project"]),
            "schema_version": schema_version,
            "format_version": snapshot["format_version"],
            "digest": snapshot["integrity"]["digest"],
            "counts": {
                table: len(data[table])
                for table in (
                    "nodes",
                    "documents",
                    "document_revisions",
                    "claims",
                    "outputs",
                    "sediments",
                    "events",
                    "idempotency_keys",
                )
            },
        }

    def _write_snapshot_data(self, conn: Any, data: dict[str, Any]) -> None:
        """Replay snapshot rows through the schema using lifecycle-safe ordering.

        Existing integrity triggers assume normal forward lifecycle operations.
        Import therefore inserts leaves, claims, outputs and promotions in that
        order, keeps branches unarchived until their descendants exist, and
        applies archive flags at the end of the same transaction.
        """

        def insert_row(table: str, row: dict[str, Any]) -> None:
            columns = list(row)
            quoted = ", ".join(f'"{column}"' for column in columns)
            placeholders = ", ".join("?" for _ in columns)
            conn.execute(
                f"INSERT INTO {table} ({quoted}) VALUES ({placeholders})",
                [row[column] for column in columns],
            )

        project = data["project"]
        nodes = {node["id"]: node for node in data["nodes"]}
        children: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for node in data["nodes"]:
            if node["parent_id"] is not None:
                children[node["parent_id"]].append(node)
        for items in children.values():
            items.sort(key=lambda node: (node["created_at"], node["id"]))
        docs_by_node: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for doc in sorted(data["documents"], key=lambda item: (item["created_at"], item["id"])):
            docs_by_node[doc["node_id"]].append(doc)
        revisions_by_doc: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for revision in sorted(
            data["document_revisions"],
            key=lambda item: (item["document_id"], item["revision_no"], item["id"]),
        ):
            revisions_by_doc[revision["document_id"]].append(revision)
        claims_by_leaf: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for claim in sorted(data["claims"], key=lambda item: (item["leaf_id"], item["fence"])):
            claims_by_leaf[claim["leaf_id"]].append(claim)
        outputs_by_node: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for output in sorted(data["outputs"], key=lambda item: (item["created_at"], item["id"])):
            outputs_by_node[output["node_id"]].append(output)

        insert_row("projects", project)

        def insert_claims_and_outputs(node: dict[str, Any]) -> None:
            for claim in claims_by_leaf.get(node["id"], []):
                conn.execute(
                    "UPDATE nodes SET fence_seq = ? WHERE id = ?",
                    (claim["fence"], node["id"]),
                )
                insert_row("claims", claim)
            conn.execute(
                "UPDATE nodes SET fence_seq = ? WHERE id = ?",
                (node["fence_seq"], node["id"]),
            )
            for output in outputs_by_node.get(node["id"], []):
                insert_row("outputs", output)

        def insert_documents(node: dict[str, Any]) -> None:
            for doc in docs_by_node.get(node["id"], []):
                insert_row("documents", doc)
                for revision in revisions_by_doc.get(doc["id"], []):
                    insert_row("document_revisions", revision)

        def insert_node(node: dict[str, Any]) -> None:
            promoted_branch = node["kind"] == "branch" and node["promoted_at"] is not None
            if promoted_branch:
                temporary = dict(node)
                temporary.update(
                    kind="leaf",
                    status="done",
                    blocked_reason=None,
                    origin="adhoc",
                    source_doc_id=None,
                    source_revision=None,
                    source_anchor=None,
                    fence_seq=0,
                    archived_at=None,
                    promoted_at=None,
                )
                insert_row("nodes", temporary)
                insert_claims_and_outputs(node)
                conn.execute(
                    """
                    UPDATE nodes
                    SET kind = 'branch', status = NULL, blocked_reason = NULL,
                        done_criteria = NULL, origin = NULL, source_doc_id = NULL,
                        source_revision = NULL, source_anchor = NULL,
                        promoted_at = ?, archived_at = NULL
                    WHERE id = ?
                    """,
                    (node["promoted_at"], node["id"]),
                )
            elif node["kind"] == "leaf":
                temporary = dict(node)
                temporary.update(
                    origin="adhoc",
                    source_doc_id=None,
                    source_revision=None,
                    source_anchor=None,
                    fence_seq=0,
                    archived_at=None,
                    promoted_at=None,
                )
                insert_row("nodes", temporary)
                insert_claims_and_outputs(node)
            else:
                temporary = dict(node)
                temporary.update(archived_at=None, promoted_at=None)
                insert_row("nodes", temporary)

            insert_documents(node)
            for child in children.get(node["id"], []):
                insert_node(child)

        insert_node(nodes[project["root_node_id"]])

        # Source fields and archive flags need their target rows to exist first.
        for node in data["nodes"]:
            if node["kind"] == "leaf" and node["origin"] == "document":
                conn.execute(
                    """
                    UPDATE nodes
                    SET origin = ?, source_doc_id = ?, source_revision = ?, source_anchor = ?
                    WHERE id = ?
                    """,
                    (
                        node["origin"],
                        node["source_doc_id"],
                        node["source_revision"],
                        node["source_anchor"],
                        node["id"],
                    ),
                )
            if node["kind"] == "branch" and node["archived_at"] is not None:
                conn.execute(
                    "UPDATE nodes SET archived_at = ? WHERE id = ?",
                    (node["archived_at"], node["id"]),
                )

        for sediment in sorted(
            data["sediments"], key=lambda item: (item["created_at"], item["id"])
        ):
            insert_row("sediments", sediment)
        for event in sorted(data["events"], key=lambda item: item["seq"]):
            insert_row("events", event)
        for record in sorted(
            data["idempotency_keys"],
            key=lambda item: (
                item["created_at"],
                item["project_id"],
                item["actor"],
                item["operation"],
                item["key"],
            ),
        ):
            insert_row("idempotency_keys", record)
