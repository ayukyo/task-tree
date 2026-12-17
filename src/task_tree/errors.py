"""Stable domain errors shared by the kernel, CLI and future adapters."""

from __future__ import annotations

from typing import Any


class ErrorCode:
    """Stable machine-readable error codes.

    These are intentionally plain strings so both Python callers and MCP
    clients can compare them without depending on exception types.
    """

    INVALID_ARGUMENT = "INVALID_ARGUMENT"
    INVALID_NODE_KIND = "INVALID_NODE_KIND"
    INVALID_STATE = "INVALID_STATE"
    NOT_FOUND = "NOT_FOUND"
    CLAIM_HELD = "CLAIM_HELD"
    NOT_CLAIMABLE = "NOT_CLAIMABLE"
    INVALID_CLAIM = "INVALID_CLAIM"
    CLAIM_EXPIRED = "CLAIM_EXPIRED"
    FENCE_STALE = "FENCE_STALE"
    REVISION_CONFLICT = "REVISION_CONFLICT"
    NODE_REVISION_CONFLICT = "NODE_REVISION_CONFLICT"
    HAS_ACTIVE_CLAIM = "HAS_ACTIVE_CLAIM"
    ARCHIVED = "ARCHIVED"
    IDEMPOTENCY_CONFLICT = "IDEMPOTENCY_CONFLICT"
    SNAPSHOT_INVALID = "SNAPSHOT_INVALID"
    SNAPSHOT_TOO_NEW = "SNAPSHOT_TOO_NEW"
    PROJECT_EXISTS = "PROJECT_EXISTS"
    CYCLE_DETECTED = "CYCLE_DETECTED"
    STORE_BUSY = "STORE_BUSY"
    SCHEMA_TOO_NEW = "SCHEMA_TOO_NEW"
    STORAGE_ERROR = "STORAGE_ERROR"


ERROR_HINTS = {
    ErrorCode.INVALID_ARGUMENT: "Fix the arguments and retry.",
    ErrorCode.INVALID_NODE_KIND: "Use a node of the required kind.",
    ErrorCode.INVALID_STATE: "Read the current state and choose a valid next action.",
    ErrorCode.NOT_FOUND: "Read the requested entity again; do not blindly repeat writes.",
    ErrorCode.CLAIM_HELD: "Wait for the current holder or work on another leaf.",
    ErrorCode.NOT_CLAIMABLE: "Read the leaf state; unblock or reopen it if appropriate.",
    ErrorCode.INVALID_CLAIM: "Re-read the leaf and use the exact active credentials.",
    ErrorCode.CLAIM_EXPIRED: "Stop writing and claim the leaf again to obtain a new fence.",
    ErrorCode.FENCE_STALE: "Stop writing. Another claim has superseded these credentials.",
    ErrorCode.REVISION_CONFLICT: "Read the latest revision and submit a new revision based on it.",
    ErrorCode.NODE_REVISION_CONFLICT: "Read the latest node metadata and retry the edit.",
    ErrorCode.HAS_ACTIVE_CLAIM: "Wait for, release, or finish the active claim first.",
    ErrorCode.ARCHIVED: "Restore the archived branch before operating on it.",
    ErrorCode.IDEMPOTENCY_CONFLICT: "Use a new idempotency_key for a different request.",
    ErrorCode.SNAPSHOT_INVALID: "Check that the snapshot is a complete, unmodified task-tree export.",
    ErrorCode.SNAPSHOT_TOO_NEW: "Upgrade task-tree to a version that supports this snapshot format.",
    ErrorCode.PROJECT_EXISTS: "Import only into an empty workspace; export the existing tree for review instead.",
    ErrorCode.CYCLE_DETECTED: "Remove the dependency that creates a cycle.",
    ErrorCode.STORE_BUSY: "Back off briefly and retry the same operation.",
    ErrorCode.SCHEMA_TOO_NEW: "Use a newer task-tree version that supports this workspace database.",
    ErrorCode.STORAGE_ERROR: "Check the workspace database and retry; avoid repeating destructive actions.",
}


class TaskTreeError(Exception):
    """A stable, agent-readable domain or storage error."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        details: dict[str, Any] | None = None,
        hint: str | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = dict(details) if details else {}
        self.hint = hint if hint is not None else ERROR_HINTS.get(code)

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {"code": self.code, "message": self.message}
        if self.hint:
            result["hint"] = self.hint
        if self.details:
            result["details"] = self.details
        return result

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"TaskTreeError(code={self.code!r}, message={self.message!r})"
