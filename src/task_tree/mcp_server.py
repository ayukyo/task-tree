"""MCP adapter for task-tree.

This module is intentionally a thin transport layer: every operation delegates
to :class:`task_tree.core.service.TaskTree`, and actor identity is fixed by the
server configuration rather than accepted from tool arguments.
"""

from __future__ import annotations

import json
import logging
import os
import secrets
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any, Literal

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError, UnexpectedToolError
from mcp.types import CallToolResult, TextContent, ToolAnnotations
from pydantic import Field, ValidationError

from . import __version__
from .core.service import TaskTree
from .errors import ErrorCode, TaskTreeError
from .limits import (
    DEFAULT_DOC_EXCERPT_LINES,
    DEFAULT_DOC_FIND_CONTEXT_LINES,
    DEFAULT_DOC_FIND_LIMIT,
    DEFAULT_DOC_OUTLINE_LIMIT,
    MAX_ACTOR_LENGTH,
)

logger = logging.getLogger("task_tree.mcp")

INTERNAL_ERROR = "INTERNAL_ERROR"


def _clean_actor(raw: str) -> str:
    actor = raw.strip()
    if (
        not actor
        or len(actor) > MAX_ACTOR_LENGTH
        or any(ord(char) < 32 or ord(char) == 127 for char in actor)
    ):
        raise ValueError(
            f"actor must be a non-empty single line of at most {MAX_ACTOR_LENGTH} characters"
        )
    return actor


def resolve_actor(actor: str | None = None) -> tuple[str, bool]:
    """Return ``(actor, is_temporary)`` without ever inventing a stable identity."""

    if actor is not None:
        return _clean_actor(actor), False
    configured = os.environ.get("TASK_TREE_ACTOR", "")
    if configured.strip():
        return _clean_actor(configured), False
    return f"agent-{secrets.token_hex(3)}", True


def resolve_workspace(workspace: str | Path | None = None) -> Path:
    """Resolve explicit workspace, then TASK_TREE_WORKSPACE, then the cwd."""

    if workspace is not None:
        if isinstance(workspace, str) and not workspace.strip():
            raise ValueError("workspace must not be blank")
        raw: str | Path = workspace
    else:
        configured = os.environ.get("TASK_TREE_WORKSPACE", "")
        raw = configured if configured.strip() else "."
    return Path(raw).expanduser().resolve()


def _read_annotations(title: str) -> ToolAnnotations:
    return ToolAnnotations(
        title=title,
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    )


def _write_annotations(
    title: str, *, idempotent: bool = False, destructive: bool = False
) -> ToolAnnotations:
    """Describe a write conservatively.

    Most mutators either append history or can be reversed without losing data,
    so only tools with an explicit no-op retry guarantee opt into ``idempotent``.
    Promotion is the one-way transition that drops leaf-only metadata, so it
    opts into ``destructive``. Optional user-supplied idempotency keys do not
    make a whole tool idempotent: callers may omit them.
    """

    return ToolAnnotations(
        title=title,
        readOnlyHint=False,
        destructiveHint=destructive,
        idempotentHint=idempotent,
        openWorldHint=False,
    )


class TaskTreeMCPServer(MCPServer):
    """MCPServer with structured task-tree results and a fixed actor."""

    def __init__(
        self,
        *,
        workspace: str | Path | None = None,
        actor: str | None = None,
        version: str = __version__,
    ) -> None:
        self.workspace = resolve_workspace(workspace)
        self.actor, self.temporary_actor = resolve_actor(actor)
        self._server_version = version
        self.db_path = self.workspace / ".task-tree" / "tree.db"
        super().__init__(
            name="task-tree",
            title="task-tree",
            description="Local-first task tree and project knowledge base for humans and agents.",
            instructions=self._instructions(),
            version=version,
            log_level="WARNING",
        )
        self._register_tools()

    def _instructions(self) -> str:
        identity = (
            "This process has NO configured actor and uses a process-local temporary label "
            "shown in meta.actor. Tell the user that temporary label before claiming work "
            "that a human must later recognize."
            if self.temporary_actor
            else "Writes are recorded under the stable actor label shown in meta.actor."
        )
        return (
            "task-tree is a local-first project knowledge and task tree. Start with "
            "tree_overview or search to locate work; use leaf_list to filter leaves by "
            "effective status, active claimant or branch scope. Read a node with node_get before "
            "changing its children or documents. node_get returns document metadata only; "
            "use doc_get for full content. Archived branches are hidden by default; pass "
            "include_archived when historical context is needed. "
            "Call leaf_claim before working a leaf, and keep claim_id and fence for renew, "
            "output_add, release and finish. Errors carry a stable error.code; after a claim, "
            "fence or revision conflict, re-read state before retrying. "
            f"{identity}"
        )

    def _meta(self, schema_version: int | None = None) -> dict[str, Any]:
        return {
            "server": "task-tree",
            "version": self._server_version,
            "actor": self.actor,
            "temporary_actor": self.temporary_actor,
            "schema_version": schema_version,
        }

    @staticmethod
    def _result(payload: dict[str, Any], *, is_error: bool) -> CallToolResult:
        text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), default=str)
        return CallToolResult(
            content=[TextContent(type="text", text=text)],
            structured_content=payload,
            is_error=is_error,
        )

    def _success(self, data: Any, *, schema_version: int) -> CallToolResult:
        return self._result(
            {"ok": True, "data": data, "meta": self._meta(schema_version)},
            is_error=False,
        )

    def _error(
        self,
        code: str,
        message: str,
        *,
        hint: str | None = None,
        details: dict[str, Any] | None = None,
        schema_version: int | None = None,
    ) -> CallToolResult:
        error: dict[str, Any] = {"code": code, "message": message}
        if hint is not None:
            error["hint"] = hint
        if details:
            error["details"] = details
        return self._result(
            {"ok": False, "error": error, "meta": self._meta(schema_version)},
            is_error=True,
        )

    def _operation(self, operation: Callable[[TaskTree], Any]) -> CallToolResult:
        """Run one core call and convert every failure into a stable envelope."""

        schema_version: int | None = None
        try:
            if not self.workspace.is_dir():
                raise TaskTreeError(
                    ErrorCode.NOT_FOUND,
                    "The configured workspace directory does not exist.",
                    hint=(
                        "Check the server's --workspace option or TASK_TREE_WORKSPACE "
                        "environment variable."
                    ),
                )
            if not self.db_path.is_file():
                raise TaskTreeError(
                    ErrorCode.NOT_FOUND,
                    "No task tree is initialized in the configured workspace.",
                    hint="Run 'task-tree init <workspace>' before using the MCP tools.",
                )
            with TaskTree.open(self.db_path, actor=self.actor) as tree:
                schema_version = tree.db.schema_version()
                data = operation(tree)
        except TaskTreeError as exc:
            error = exc.to_dict()
            return self._error(
                str(error["code"]),
                str(error["message"]),
                hint=error.get("hint"),
                details=error.get("details"),
                schema_version=schema_version,
            )
        except Exception:
            logger.exception("Unhandled error while executing a task-tree MCP tool")
            return self._error(
                INTERNAL_ERROR,
                "The task-tree server could not complete the request.",
                hint="The server logged the failure. Retry once; if it persists, report the "
                "server logs.",
            )
        return self._success(data, schema_version=schema_version)

    async def call_tool(
        self,
        name: str,
        arguments: dict[str, Any],
        context: Any = None,
    ) -> CallToolResult:
        """Wrap SDK validation failures in the same structured error envelope."""

        tool = self._tool_manager.get_tool(name)
        if tool is None:
            return self._error(
                ErrorCode.NOT_FOUND,
                f"Unknown tool: {name}.",
                hint="Call tools/list to discover the available task-tree tools.",
            )
        allowed = set((tool.parameters or {}).get("properties", {}))
        unexpected = sorted(set(arguments) - allowed)
        if unexpected:
            return self._error(
                ErrorCode.INVALID_ARGUMENT,
                f"Unexpected argument(s) for tool '{name}': {', '.join(unexpected)}.",
                hint="Remove unsupported arguments. Identity and workspace are configured on "
                "the server, not per tool call.",
                details={"tool": name, "unexpected": unexpected},
            )
        try:
            result = await super().call_tool(name, arguments, context)
        except ToolError as exc:
            cause = exc.__cause__
            if isinstance(cause, ValidationError):
                errors = [
                    {
                        "location": ".".join(str(part) for part in error["loc"]),
                        "message": error["msg"],
                        "type": error["type"],
                    }
                    for error in cause.errors()
                ]
                return self._error(
                    ErrorCode.INVALID_ARGUMENT,
                    f"Invalid arguments for tool '{name}'.",
                    hint="Check the tool's input schema for required fields and value types.",
                    details={"tool": name, "errors": errors},
                )
            logger.info("Task-tree MCP tool %r rejected the request: %s", name, exc)
            return self._error(
                ErrorCode.INVALID_ARGUMENT,
                f"The request to tool '{name}' was rejected.",
                hint="Check the tool's input schema and retry.",
                details={"tool": name},
            )
        except UnexpectedToolError:
            logger.exception("Unexpected failure in task-tree MCP tool %r", name)
            return self._error(
                INTERNAL_ERROR,
                "The task-tree server could not complete the request.",
                hint="The server logged the failure. Retry once; if it persists, report the "
                "server logs.",
            )
        # Tools return CallToolResult directly; pass InputRequiredResult through unchanged.
        return result  # type: ignore[return-value]

    def _register_tools(self) -> None:
        server = self

        @server.tool(
            name="tree_overview",
            description=(
                "Read an overview of the task tree: project identity, schema version, a "
                "bounded depth-limited view of visible nodes, leaf status counts, and "
                "pagination metadata. Optionally set branch_id to focus one branch subtree: "
                "depth starts at zero for that branch, and totals and leaf counts cover only "
                "that subtree. Archived subtrees are hidden by default. Long-inactive branches "
                "are flagged dormant from activity across their whole subtree; dormancy is only "
                "a display hint and never blocks work. Sibling order defaults to stable creation "
                "order; sort='recent' places siblings with the latest whole-subtree activity "
                "first without changing counts or depth. Each returned node also carries "
                "subtree_leaf_status_counts for all visible descendant leaves (including the "
                "node itself when it is a leaf), even beyond the current depth or page; "
                "archived subtrees are excluded unless include_archived is true. Top-level "
                "scope_leaf_status_counts summarizes that whole visible subtree at the scope "
                "root even when depth, paging, or leaf_statuses omit nodes; the older top-level "
                "leaf_status_counts still summarizes only leaves in the returned traversal. Start here."
                " Optionally pass leaf_statuses to keep only nodes whose whole visible "
                "subtree contains at least one leaf in any chosen effective status; each "
                "returned node's subtree counts remain complete, while totals and pagination "
                "describe the filtered view. Omitted returns every node."
            ),
            annotations=_read_annotations("Task tree overview"),
            structured_output=False,
        )
        def tree_overview(
            branch_id: Annotated[
                str | None,
                Field(
                    description=(
                        "Optional branch UUID to focus its subtree, including descendant branches. "
                        "Unknown, leaf, or archived branches without include_archived are rejected."
                    )
                ),
            ] = None,
            max_depth: Annotated[
                int,
                Field(
                    description=(
                        "Maximum depth below the selected branch (0-10), or the trunk when unfiltered (1-10)."
                    )
                ),
            ] = 2,
            limit: Annotated[int, Field(description="Maximum nodes in this page (1-500).")] = 100,
            cursor: Annotated[
                str | None,
                Field(
                    description=(
                        "Opaque next_cursor from the same overview focus and options. "
                        "Repeat branch_id, max_depth, include_archived, dormant_after_days and "
                        "sort, plus the same leaf_statuses when filtering; limit may change."
                    )
                ),
            ] = None,
            include_archived: Annotated[
                bool, Field(description="Include archived branches and their subtrees.")
            ] = False,
            dormant_after_days: Annotated[
                int,
                Field(
                    description="Days without subtree activity before a branch is shown as dormant (1-3650)."
                ),
            ] = 30,
            sort: Annotated[
                Literal["created", "recent"],
                Field(
                    description=(
                        "Sibling order: created keeps stable creation order (default); recent sorts "
                        "siblings by latest whole-subtree activity, descending, with creation order for ties."
                    )
                ),
            ] = "created",
            leaf_statuses: Annotated[
                list[str] | None,
                Field(
                    description=(
                        "Optional non-empty list of effective leaf statuses: open, in_progress, "
                        "blocked, done or dropped. Keeps only nodes whose whole visible subtree "
                        "contains any selected status; duplicates are ignored. Omit for all nodes."
                    )
                ),
            ] = None,
        ) -> CallToolResult:
            return server._operation(
                lambda tree: tree.tree_overview(
                    branch_id=branch_id,
                    max_depth=max_depth,
                    limit=limit,
                    cursor=cursor,
                    include_archived=include_archived,
                    dormant_after_days=dormant_after_days,
                    sort=sort,
                    leaf_statuses=leaf_statuses,
                )
            )

        @server.tool(
            name="leaf_list",
            description=(
                "List visible leaves as a compact work queue without loading full node "
                "details. Filters by one or several effective statuses, current active claimant, "
                "current active claims (claimed=true), no active claim (unclaimed=true), a branch and all its descendant branches, "
                "currently claimable work (claimable=true), title_contains or parent_title_contains; filters are "
                "AND-combined. title_contains is one contiguous substring of the leaf's own "
                "title after Unicode NFKC, casefold and a final NFKC normalization, with "
                "surrounding whitespace ignored; after trimming it must be one line without "
                "control or line-separator characters. It does not search parent titles or "
                "other fields or split on whitespace. parent_title_contains applies the same "
                "rules to the current title of the leaf's direct parent branch only, not its "
                "ancestors, leaf titles or other fields; both filters can be combined. "
                "claimable=true keeps only non-archived leaves whose current effective_status "
                "is open, matching the state required by leaf_claim without reserving or "
                "claiming them; it excludes archived leaves even with include_archived=true. "
                "claimed=true keeps only leaves with an unexpired, unreleased active claim at "
                "the read instant; released and expired claims do not count. It excludes "
                "leaves without an active claim, including blocked or terminal leaves, and "
                "cannot be combined with unclaimed=true. claimed=false disables this filter "
                "without requiring or forbidding a claim. Neither option reserves, renews or "
                "releases work. "
                "unclaimed=true still only means no active claim and can include blocked or "
                "terminal leaves. Set include_details=true to add each returned "
                "leaf's stored brief and done_criteria verbatim to the current page, "
                "without truncation or loading documents or sediments. Empty briefs are "
                "strings and absent criteria are null. include_details is a projection, "
                "not a filter or cursor option; switching it does not change matched "
                "leaves or continuation. "
                "Set include_ancestor_path=true to add ancestor_path to each leaf on the "
                "current page: an ordered compact list from the trunk root through the "
                "direct parent branch, each entry containing only id and current title "
                "from the same read snapshot. It excludes the leaf itself, preserves "
                "titles verbatim, reflects current names on each read and does not load "
                "documents. It is also an unbound projection, may be combined with "
                "include_details, and does not change filters, sort, counts or pagination. "
                "Returns blocked "
                "reasons and active-claim summaries (actor and expiry, never claim_id or fence), "
                "plus parent_title with the direct parent branch's current title for queue context, "
                "and created_at verbatim as the leaf's immutable stored creation timestamp, "
                "independent of updates, claims or finish receipts; "
                "with stable creation-order pagination by default; sort='created_desc' orders "
                "filtered leaves by their own stored created_at descending, preserving creation "
                "order for equal timestamps rather than reversing ties; sort='updated' orders filtered "
                "leaves by their latest update, descending, preserving creation order for ties. "
                "sort='updated_asc' orders the same own-update timestamp ascending so the least "
                "recently updated leaves come first, with creation order for ties; it does not "
                "imply open, unclaimed or actionable status. "
                "sort='title' orders filtered leaves ascending by Unicode code-point order of "
                "each leaf title folded with NFKC, casefold and a final NFKC; equal folded keys "
                "preserve creation order, titles are not trimmed, and ordering is not locale-aware, "
                "pinyin-based or numeric-natural. Original titles are returned. "
                "sort='parent_title' groups filtered leaves ascending by Unicode "
                "code-point order of each direct parent branch's current title folded "
                "with NFKC, casefold and a final NFKC; equal folded parent titles share "
                "a group, creation order is preserved within each group and for ties, "
                "and parent titles are not trimmed, rewritten or locale-sorted. "
                "sort='closed' puts terminal leaves with closed_at first by latest finish, "
                "descending, then leaves without closed_at; ties, and the trailing group, preserve "
                "creation order. sort='closed_asc' uses the same current derived closed_at "
                "with dated leaves ascending, so the earliest finish comes first; leaves "
                "without closed_at still follow, and ties and the trailing group preserve "
                "creation order rather than reversing it. "
                "sort='lease_expires_asc' puts leaves with a current active claim first, "
                "ascending by that claim's expiry, so the soonest current expiry comes first; "
                "leaves without an active claim, including unclaimed, released or expired "
                "claims, follow in creation order. Ties and the trailing group preserve "
                "creation order rather than reversing it. It only reads the claim active "
                "at the read instant and never renews, extends or releases a claim. "
                "created_since/created_before bound the leaf's immutable stored "
                "created_at as a half-open UTC window; either bound may be omitted, "
                "equal bounds select no leaves, and a lower bound later than the upper "
                "bound is rejected. They use explicit-offset ISO 8601 inputs truncated "
                "to milliseconds and echoed normalized to UTC. They never inspect "
                "updates, claims or finish times. "
                "updated_since/updated_before bound the leaf's own updated_at; "
                "closed_since/closed_before bound its current derived closed_at as a "
                "half-open UTC window and keep only currently done or dropped leaves "
                "with the corresponding latest finish. All bounds AND-combine with "
                "other filters before sorting, pagination and status_counts. "
                "lease_expires_before is an exclusive UTC upper bound on the current "
                "active claim's expiry; already expired or released claims are not "
                "active and leaves without an active claim never match. It does not "
                "renew or release a claim and AND-combines with other filters. "
                "Each item also carries closed_at: the "
                "latest leaf.finished event time for currently done or dropped leaves, otherwise "
                "null. Archived leaves and subtrees are hidden "
                "by default; dormant hints are not included. By default each item omits "
                "brief and done_criteria. The top-level status_counts always has open, "
                "in_progress, blocked, done and dropped keys (zero values included), counting "
                "all leaves matching every active filter before pagination; its values sum "
                "to total_matches and do not change with sort, limit, cursor or include_details."
            ),
            annotations=_read_annotations("List leaves"),
            structured_output=False,
        )
        def leaf_list(
            status: Annotated[
                str | None,
                Field(
                    description=(
                        "Filter by one effective status: open, in_progress, blocked, done or dropped. "
                        "Cannot be combined with statuses."
                    )
                ),
            ] = None,
            statuses: Annotated[
                list[str] | None,
                Field(
                    description=(
                        "Filter by one or more effective statuses: open, in_progress, blocked, "
                        "done or dropped. Duplicates are ignored; cannot be combined with status."
                    )
                ),
            ] = None,
            claimed_by: Annotated[
                str | None,
                Field(
                    description=(
                        "Only leaves with an unexpired active claim held by this exact actor."
                    )
                ),
            ] = None,
            claimed: Annotated[
                bool,
                Field(
                    description=(
                        "When true, only leaves with an unexpired, unreleased active claim at "
                        "the read instant; released and expired claims do not count. Does not "
                        "reserve, renew, release or alter work. Cannot be combined with "
                        "unclaimed=true. False disables this filter and neither requires nor "
                        "forbids a claim; other filters remain AND-combined."
                    )
                ),
            ] = False,
            unclaimed: Annotated[
                bool,
                Field(
                    description=(
                        "When true, only leaves without an unexpired, unreleased active claim. "
                        "Expired and released claims do not hide a leaf. False disables this "
                        "filter and does not require a claim; other filters remain AND-combined."
                    )
                ),
            ] = False,
            claimable: Annotated[
                bool,
                Field(
                    description=(
                        "When true, only non-archived leaves whose current effective_status is "
                        "open. This matches the state required by leaf_claim without claiming or "
                        "reserving work; archived leaves are excluded even with "
                        "include_archived=true. False disables this filter without requiring "
                        "open status. Unlike unclaimed, terminal and blocked leaves are excluded."
                    )
                ),
            ] = False,
            branch_id: Annotated[
                str | None,
                Field(
                    description=("Only leaves under this branch, including descendant branches.")
                ),
            ] = None,
            title_contains: Annotated[
                str | None,
                Field(
                    description=(
                        "Only leaves whose own title contains this text as one contiguous "
                        "substring after Unicode NFKC, casefold and a final NFKC normalization. "
                        "Leading and trailing whitespace is stripped before matching; after "
                        "trimming it must be one line without control or line-separator "
                        "characters. Parent titles, briefs and other fields are not searched, "
                        "and internal whitespace is not split."
                    )
                ),
            ] = None,
            parent_title_contains: Annotated[
                str | None,
                Field(
                    description=(
                        "Only leaves whose direct parent branch's current title contains "
                        "this text as one contiguous substring after Unicode NFKC, "
                        "casefold and a final NFKC normalization. Leading and trailing "
                        "whitespace is stripped before matching; after trimming it must "
                        "be one line without control or line-separator characters. "
                        "Ancestors, leaf titles, briefs and other fields are not searched, "
                        "and internal whitespace is not split. Read-only; combines with "
                        "title_contains, branch_id and all other filters."
                    )
                ),
            ] = None,
            created_since: Annotated[
                str | None,
                Field(
                    description=(
                        "Only leaves whose own stored created_at is at or after this ISO 8601 "
                        "timestamp with an explicit UTC offset. Input is truncated to "
                        "milliseconds before comparison and echoed normalized to UTC; "
                        "used with created_before as a half-open [since, before) window. "
                        "Creation time is immutable; this read-only filter does not inspect "
                        "updates, claims or finish times."
                    )
                ),
            ] = None,
            created_before: Annotated[
                str | None,
                Field(
                    description=(
                        "Only leaves whose own stored created_at is strictly before this ISO 8601 "
                        "timestamp with an explicit UTC offset. Input is truncated to "
                        "milliseconds before comparison and echoed normalized to UTC. "
                        "Does not inspect updates, claim expiry or finish times or alter any "
                        "stored time."
                    )
                ),
            ] = None,
            updated_since: Annotated[
                str | None,
                Field(
                    description=(
                        "Only leaves whose own updated_at is at or after this ISO 8601 "
                        "timestamp with an explicit UTC offset. Input is truncated to "
                        "milliseconds before comparison and echoed normalized to UTC; "
                        "used with updated_before as a half-open [since, before) window."
                    )
                ),
            ] = None,
            updated_before: Annotated[
                str | None,
                Field(
                    description=(
                        "Only leaves whose own updated_at is strictly before this ISO 8601 "
                        "timestamp with an explicit UTC offset. Input is truncated to "
                        "milliseconds before comparison and echoed normalized to UTC. "
                        "Does not inspect claim expiry or alter any stored time."
                    )
                ),
            ] = None,
            closed_since: Annotated[
                str | None,
                Field(
                    description=(
                        "Only currently done or dropped leaves whose derived closed_at is at "
                        "or after this ISO 8601 timestamp with an explicit UTC offset. Uses "
                        "the latest leaf.finished time of the current terminal state only, "
                        "truncated to milliseconds before comparison and echoed normalized "
                        "to UTC; used with closed_before as a half-open [since, before) "
                        "window. Reopened, promoted or open leaves never match, even with "
                        "an older finish event; leaves without closed_at are excluded."
                    )
                ),
            ] = None,
            closed_before: Annotated[
                str | None,
                Field(
                    description=(
                        "Only currently done or dropped leaves whose derived closed_at is "
                        "strictly before this ISO 8601 timestamp with an explicit UTC "
                        "offset. Uses the latest leaf.finished time of the current terminal "
                        "state only, truncated to milliseconds before comparison and echoed "
                        "normalized to UTC. Does not inspect claim expiry or alter any "
                        "stored time; leaves without closed_at are excluded."
                    )
                ),
            ] = None,
            lease_expires_before: Annotated[
                str | None,
                Field(
                    description=(
                        "Only leaves whose current active claim expires strictly before "
                        "this ISO 8601 timestamp with an explicit UTC offset. Input is "
                        "truncated to milliseconds before comparison and echoed normalized "
                        "to UTC. Already expired or released claims are not active and "
                        "never match, even if their recorded expiry is earlier; leaves "
                        "without an active claim are excluded. This is read-only and does "
                        "not renew, release or alter a claim."
                    )
                ),
            ] = None,
            limit: Annotated[
                int, Field(description="Maximum leaves in this page (1-200; default 50).")
            ] = 50,
            cursor: Annotated[
                str | None,
                Field(
                    description=(
                        "Opaque next_cursor from this leaf_list view. Repeat the same "
                        "normalized filters (title_contains and parent_title_contains allow "
                        "query spellings with the same final NFKC→casefold→NFKC fold; update bounds allow "
                        "offsets resolving to the same UTC instant; created and closed bounds likewise "
                        "allow equivalent offsets; lease_expires_before has the same "
                        "normalization and must also stay the same), unclaimed, claimed, "
                        "claimable, include_archived and sort; changed context is rejected."
                    )
                ),
            ] = None,
            include_archived: Annotated[
                bool, Field(description="Include archived leaves and leaves in archived subtrees.")
            ] = False,
            sort: Annotated[
                Literal[
                    "created",
                    "created_desc",
                    "updated",
                    "updated_asc",
                    "title",
                    "parent_title",
                    "closed",
                    "closed_asc",
                    "lease_expires_asc",
                ],
                Field(
                    description=(
                        "Leaf order: created keeps stable creation order (default); created_desc shows "
                        "the newest created leaves first by stored creation time, preserving creation "
                        "order for equal timestamps rather than reversing ties; updated sorts "
                        "filtered leaves by latest leaf update, descending, with creation order for ties; "
                        "updated_asc sorts the same own-update timestamp ascending so the least "
                        "recently updated leaves come first, with creation order for ties, without "
                        "implying open, unclaimed or actionable status; "
                        "title orders filtered leaves ascending by Unicode code-point order of "
                        "their own titles folded with NFKC→casefold→NFKC, without trimming or "
                        "locale, pinyin or numeric-natural ordering, preserving creation order "
                        "for equal folded keys; parent_title groups filtered leaves ascending by "
                        "that same fold of their direct parent branch's current title, preserving "
                        "creation order within each group and for ties, without rewriting titles; closed puts terminal leaves first by latest terminal finish, descending, "
                        "closed_asc puts dated leaves first by that current finish ascending so the earliest comes first; "
                        "both then put leaves without closed_at last, and ties and the trailing group preserve "
                        "creation order; lease_expires_asc puts leaves with a current active claim first by "
                        "expiry ascending, so the soonest expiry comes first, and leaves without an active claim "
                        "follow in creation order; ties and the trailing group preserve creation order, and "
                        "this read-only sort never renews, extends or releases a claim."
                    )
                ),
            ] = "created",
            include_details: Annotated[
                bool,
                Field(
                    description=(
                        "Include stored brief and done_criteria for each returned leaf only; "
                        "defaults to false. Values are verbatim and not truncated; empty "
                        "briefs are strings and absent criteria are null. Does not read "
                        "documents or sediments and is not bound to the cursor."
                    )
                ),
            ] = False,
            include_ancestor_path: Annotated[
                bool,
                Field(
                    description=(
                        "Include a compact ordered ancestor_path for each leaf on the "
                        "current page, from the trunk root through the direct parent "
                        "branch, with id and current title only; defaults to false. "
                        "Not a filter or cursor option and does not load documents."
                    )
                ),
            ] = False,
        ) -> CallToolResult:
            return server._operation(
                lambda tree: tree.leaf_list(
                    status=status,
                    statuses=statuses,
                    claimed_by=claimed_by,
                    claimed=claimed,
                    unclaimed=unclaimed,
                    claimable=claimable,
                    branch_id=branch_id,
                    title_contains=title_contains,
                    parent_title_contains=parent_title_contains,
                    created_since=created_since,
                    created_before=created_before,
                    updated_since=updated_since,
                    updated_before=updated_before,
                    closed_since=closed_since,
                    closed_before=closed_before,
                    lease_expires_before=lease_expires_before,
                    limit=limit,
                    cursor=cursor,
                    include_archived=include_archived,
                    sort=sort,
                    include_details=include_details,
                    include_ancestor_path=include_ancestor_path,
                )
            )

        @server.tool(
            name="node_get",
            description=(
                "Read one node's metadata, ordered root-to-parent ancestor briefs, "
                "each with current summary-document metadata or null, "
                "effective status, terminal closure time (closed_at, derived without exposing "
                "event payloads; null for nonterminal nodes and branches), active claim summary, and "
                "paginated lists of child nodes, document metadata, outputs and sediments. "
                "Document bodies are not included; use doc_get with the returned summary "
                "document id. For a leaf created from a "
                "managed document, source_update reports whether the source has newer revisions."
            ),
            annotations=_read_annotations("Get task tree node"),
            structured_output=False,
        )
        def node_get(
            node_id: Annotated[str, Field(description="Node id (trunk, branch or leaf).")],
            children_limit: Annotated[int, Field(description="Children page size (1-100).")] = 50,
            children_cursor: Annotated[
                str | None,
                Field(description="Opaque next_cursor from this node's children section only."),
            ] = None,
            docs_limit: Annotated[int, Field(description="Documents page size (1-100).")] = 50,
            docs_cursor: Annotated[
                str | None,
                Field(description="Opaque next_cursor from this node's documents section only."),
            ] = None,
            outputs_limit: Annotated[int, Field(description="Outputs page size (1-100).")] = 20,
            outputs_cursor: Annotated[
                str | None,
                Field(description="Opaque next_cursor from this node's outputs section only."),
            ] = None,
            sediments_limit: Annotated[int, Field(description="Sediments page size (1-100).")] = 20,
            sediments_cursor: Annotated[
                str | None,
                Field(description="Opaque next_cursor from this node's sediments section only."),
            ] = None,
            include_archived: Annotated[
                bool, Field(description="Include archived children and related records.")
            ] = False,
        ) -> CallToolResult:
            return server._operation(
                lambda tree: tree.node_get(
                    node_id,
                    children_limit=children_limit,
                    children_cursor=children_cursor,
                    docs_limit=docs_limit,
                    docs_cursor=docs_cursor,
                    outputs_limit=outputs_limit,
                    outputs_cursor=outputs_cursor,
                    sediments_limit=sediments_limit,
                    sediments_cursor=sediments_cursor,
                    include_archived=include_archived,
                )
            )

        @server.tool(
            name="doc_get",
            description=(
                "Read a document revision's full content and metadata. Select by document_id "
                "(latest or revision_no), by immutable revision_id, or by a matching pair."
            ),
            annotations=_read_annotations("Get document revision"),
            structured_output=False,
        )
        def doc_get(
            document_id: Annotated[
                str | None,
                Field(
                    description=(
                        "Document id from node_get; omit when revision_id alone is supplied."
                    )
                ),
            ] = None,
            revision_no: Annotated[
                int | None,
                Field(
                    description=(
                        "Specific revision number; omit for the latest revision. "
                        "Cannot be combined with revision_id."
                    )
                ),
            ] = None,
            revision_id: Annotated[
                str | None,
                Field(
                    description=(
                        "Immutable revision UUID, such as a sediment's source_doc_revision_id. "
                        "Locates its owning document; when document_id is also supplied they "
                        "must match. Cannot be combined with revision_no."
                    )
                ),
            ] = None,
            include_archived: Annotated[
                bool, Field(description="Allow reading a document from an archived node.")
            ] = False,
        ) -> CallToolResult:
            return server._operation(
                lambda tree: tree.doc_get(
                    document_id,
                    revision_no=revision_no,
                    revision_id=revision_id,
                    include_archived=include_archived,
                )
            )

        @server.tool(
            name="doc_diff",
            description=(
                "Compare two numbered revisions of one document as a bounded, read-only "
                "unified line diff. Returns revision metadata without bodies, deterministic "
                "r<n> headers, and hunk statistics. Line endings and final-newline-only "
                "differences are ignored; compare content_sha256 for raw byte equality. "
                "Use doc_revisions to discover revision numbers and doc_get to read a body."
            ),
            annotations=_read_annotations("Compare document revisions"),
            structured_output=False,
        )
        def doc_diff(
            document_id: Annotated[str, Field(description="Document id from node_get.")],
            from_revision: Annotated[
                int, Field(description="Positive revision number for the left/old side.")
            ],
            to_revision: Annotated[
                int, Field(description="Positive revision number for the right/new side.")
            ],
            context_lines: Annotated[
                int,
                Field(description=("Unchanged lines shown around each change (0-20; default 3).")),
            ] = 3,
            max_lines: Annotated[
                int,
                Field(
                    description=(
                        "Maximum unified-diff lines returned, including headers and hunks "
                        "(1-500; default 80). A clipped result has truncated=true."
                    )
                ),
            ] = 80,
            include_archived: Annotated[
                bool,
                Field(description="Allow comparing revisions of a document on an archived node."),
            ] = False,
        ) -> CallToolResult:
            return server._operation(
                lambda tree: tree.doc_diff(
                    document_id,
                    from_revision=from_revision,
                    to_revision=to_revision,
                    context_lines=context_lines,
                    max_lines=max_lines,
                    include_archived=include_archived,
                )
            )

        @server.tool(
            name="doc_excerpt",
            description=(
                "Read a bounded window of logical lines from one document revision without "
                "returning the full body. Content uses LF newlines and omits the document's "
                "final newline. Use start_line and next_start_line to continue, or doc_get "
                "for the exact raw body. Returns revision metadata without a second content copy."
            ),
            annotations=_read_annotations("Read a bounded document line window"),
            structured_output=False,
        )
        def doc_excerpt(
            document_id: Annotated[str, Field(description="Document id from node_get.")],
            revision_no: Annotated[
                int | None,
                Field(description="Positive revision number; omit for the latest revision."),
            ] = None,
            start_line: Annotated[
                int,
                Field(description="First logical line to return (1-based; default 1)."),
            ] = 1,
            max_lines: Annotated[
                int,
                Field(
                    description=(
                        "Maximum logical lines returned in this window (1-500; default 80)."
                    )
                ),
            ] = DEFAULT_DOC_EXCERPT_LINES,
            include_archived: Annotated[
                bool,
                Field(description="Allow reading a document from an archived node."),
            ] = False,
        ) -> CallToolResult:
            return server._operation(
                lambda tree: tree.doc_excerpt(
                    document_id,
                    revision_no=revision_no,
                    start_line=start_line,
                    max_lines=max_lines,
                    include_archived=include_archived,
                )
            )

        @server.tool(
            name="doc_find",
            description=(
                "Locate case-insensitive text in the logical lines of one document revision "
                "without returning the full body. Returns line numbers and bounded single-line "
                "snippets, plus optional independently bounded before/after previews controlled "
                "by context_lines (0-5; default 0). Counts matching lines, not repeated "
                "occurrences within a line. Preview snippets are normalized, may repeat between "
                "nearby matches, and do not change match counts or paging. "
                "total_matches covers lines from start_line onward. Continue with "
                "next_start_line and, for a stable traversal across revisions, retain the "
                "returned revision number. Use doc_excerpt for exact full neighboring lines. "
                "This read creates no revision or event."
            ),
            annotations=_read_annotations("Locate text in a bounded document revision"),
            structured_output=False,
        )
        def doc_find(
            document_id: Annotated[str, Field(description="Document id from node_get.")],
            query: Annotated[
                str,
                Field(
                    description=(
                        "Case-insensitive single-line text to locate (trimmed; 1-200 characters)."
                    )
                ),
            ],
            revision_no: Annotated[
                int | None,
                Field(description="Positive revision number; omit for the latest revision."),
            ] = None,
            start_line: Annotated[
                int,
                Field(
                    description=("First logical line to search, inclusive (1-based; default 1).")
                ),
            ] = 1,
            limit: Annotated[
                int,
                Field(description=("Maximum matching lines returned (1-50; default 20).")),
            ] = DEFAULT_DOC_FIND_LIMIT,
            context_lines: Annotated[
                int,
                Field(
                    description=(
                        "Preview lines before and after each shown match (0-5; default 0)."
                    )
                ),
            ] = DEFAULT_DOC_FIND_CONTEXT_LINES,
            include_archived: Annotated[
                bool,
                Field(description="Allow searching a document from an archived node."),
            ] = False,
        ) -> CallToolResult:
            return server._operation(
                lambda tree: tree.doc_find(
                    document_id,
                    query,
                    revision_no=revision_no,
                    start_line=start_line,
                    limit=limit,
                    context_lines=context_lines,
                    include_archived=include_archived,
                )
            )

        @server.tool(
            name="doc_outline",
            description=(
                "List bounded Markdown ATX and single-line Setext headings from one document "
                "revision without returning the body. Each heading has a one-based logical line "
                "number, level (1-6), and a normalized single-line title preview (at most 200 "
                "characters, ellipsis when clipped). ATX uses its own line; Setext uses the "
                "preceding text line and levels 1/2 for equals/hyphen underlines. Each heading "
                "has parent_line_no, the line of its nearest preceding lower-level heading in "
                "the complete structure, or null when none exists. It remains unchanged even "
                "when filters or paging hide that parent. Each heading also has an inclusive "
                "section_end_line: the line before the next heading at the same or a higher "
                "level, or the document's final logical line. Both links are computed over the "
                "whole revision, so nested subsections remain inside a parent section and "
                "pagination does not truncate them. This lightweight structural preview ignores "
                "headings inside backtick or tilde fences, indented code, blockquotes, list "
                "items, and multi-line Setext headings; titles stay plain text rather than "
                "rendered inline Markdown. start_line is inclusive and must not exceed the "
                "document's logical lines (empty documents allow only 1). Counts cover headings "
                "from start_line onward that fall within the inclusive min_level to max_level "
                "range (each 1-6, defaults 1 and 6). Level filtering happens before counts and "
                "paging, but parent_line_no and section_end_line always use the complete "
                "unfiltered heading structure. Continue with next_start_line and retain the "
                "returned revision number plus both level bounds for a stable traversal; "
                "next_start_line is null at the end. revision_no pins history and omission reads "
                "the latest. This read creates no revision or event."
            ),
            annotations=_read_annotations("Outline headings in a bounded document revision"),
            structured_output=False,
        )
        def doc_outline(
            document_id: Annotated[str, Field(description="Document id from node_get.")],
            revision_no: Annotated[
                int | None,
                Field(description="Positive revision number; omit for the latest revision."),
            ] = None,
            start_line: Annotated[
                int,
                Field(
                    description=(
                        "First logical line whose headings are included (1-based; default 1)."
                    )
                ),
            ] = 1,
            limit: Annotated[
                int,
                Field(description="Maximum headings returned (1-100; default 20)."),
            ] = DEFAULT_DOC_OUTLINE_LIMIT,
            min_level: Annotated[
                int,
                Field(
                    description=(
                        "Lowest Markdown heading level included (1-6; default 1). "
                        "Must not exceed max_level."
                    )
                ),
            ] = 1,
            max_level: Annotated[
                int,
                Field(description="Highest Markdown heading level included (1-6; default 6)."),
            ] = 6,
            include_archived: Annotated[
                bool,
                Field(description="Allow reading a document from an archived node."),
            ] = False,
        ) -> CallToolResult:
            return server._operation(
                lambda tree: tree.doc_outline(
                    document_id,
                    revision_no=revision_no,
                    start_line=start_line,
                    limit=limit,
                    min_level=min_level,
                    max_level=max_level,
                    include_archived=include_archived,
                )
            )

        @server.tool(
            name="doc_revisions",
            description=(
                "List metadata for revisions of one document without returning change bodies. "
                "Supports newest-first or oldest-first replay, exclusive revision-number bounds, "
                "and bounded pagination. Use doc_get to read one revision's content."
            ),
            annotations=_read_annotations("List document revisions"),
            structured_output=False,
        )
        def doc_revisions(
            document_id: Annotated[str, Field(description="Document id from node_get.")],
            limit: Annotated[
                int, Field(description="Maximum revisions in this page (1-100; default 20).")
            ] = 20,
            before: Annotated[
                int | None,
                Field(
                    description=(
                        "Only include revisions with revision_no strictly less than this bound."
                    )
                ),
            ] = None,
            after: Annotated[
                int | None,
                Field(
                    description=(
                        "Only include revisions with revision_no strictly greater than this bound."
                    )
                ),
            ] = None,
            order: Annotated[
                str,
                Field(
                    description=(
                        "Replay order: desc (newest first, default) or asc (oldest first). "
                        "Pass desc or asc as a string."
                    )
                ),
            ] = "desc",
            include_archived: Annotated[
                bool,
                Field(description="Allow listing revisions of a document from an archived node."),
            ] = False,
        ) -> CallToolResult:
            return server._operation(
                lambda tree: tree.doc_revisions(
                    document_id,
                    limit=limit,
                    before=before,
                    after=after,
                    order=order,
                    include_archived=include_archived,
                )
            )

        @server.tool(
            name="event_list",
            description=(
                "List the sanitized audit timeline ordered by event sequence, without returning "
                "event payloads. Actor labels are self-asserted. Claim events expose only their "
                "leaf id under entity_type='leaf'; raw claim ids and fences are never shown or "
                "accepted as entity filters. Supports newest-first or oldest-first replay, "
                "exclusive sequence bounds, time windows, and single or multi-value event and "
                "actor filters. Use doc_revisions for document metadata."
            ),
            annotations=_read_annotations("List audit timeline"),
            structured_output=False,
        )
        def event_list(
            limit: Annotated[
                int, Field(description="Maximum events in this page (1-100; default 20).")
            ] = 20,
            before_seq: Annotated[
                int | None,
                Field(
                    description=(
                        "Only include events with seq strictly less than this exclusive upper bound."
                    )
                ),
            ] = None,
            after_seq: Annotated[
                int | None,
                Field(
                    description=(
                        "Only include events with seq strictly greater than this exclusive lower "
                        "bound (minimum 0). Combine with before_seq for a bounded new-event slice."
                    )
                ),
            ] = None,
            event_type: Annotated[
                str | None,
                Field(
                    description=(
                        "Filter by one exact event type, such as leaf.claimed. "
                        "Cannot be combined with event_types."
                    )
                ),
            ] = None,
            event_actor: Annotated[
                str | None,
                Field(
                    description=(
                        "Filter by one recorded actor label; does not select the MCP caller "
                        "identity. Cannot be combined with event_actors."
                    )
                ),
            ] = None,
            event_types: Annotated[
                list[str] | None,
                Field(
                    description=(
                        "Filter by one or more exact event types. Duplicates are ignored; "
                        "cannot be combined with event_type."
                    )
                ),
            ] = None,
            event_actors: Annotated[
                list[str] | None,
                Field(
                    description=(
                        "Filter by one or more recorded actor labels; does not select the MCP "
                        "caller identity. Duplicates are ignored; cannot be combined with "
                        "event_actor."
                    )
                ),
            ] = None,
            entity_type: Annotated[
                str | None,
                Field(
                    description=(
                        "Only show the displayed entity type, such as node, leaf or document. "
                        "Claim events use the sanitized type leaf."
                    )
                ),
            ] = None,
            entity_id: Annotated[
                str | None,
                Field(
                    description=(
                        "Only show events for this displayed entity id. Claim events match their "
                        "leaf id, never a raw claim id."
                    )
                ),
            ] = None,
            since: Annotated[
                str | None,
                Field(
                    description=(
                        "Inclusive lower time bound as an ISO-8601 timestamp normalized to UTC."
                    )
                ),
            ] = None,
            until: Annotated[
                str | None,
                Field(
                    description=(
                        "Exclusive upper time bound as an ISO-8601 timestamp normalized to UTC."
                    )
                ),
            ] = None,
            order: Annotated[
                str,
                Field(
                    description=(
                        "Replay order: desc (newest first, default) or asc (oldest first). "
                        "Pass desc or asc as a string."
                    )
                ),
            ] = "desc",
        ) -> CallToolResult:
            return server._operation(
                lambda tree: tree.event_list(
                    limit=limit,
                    before_seq=before_seq,
                    after_seq=after_seq,
                    event_type=event_type,
                    actor=event_actor,
                    event_types=event_types,
                    actors=event_actors,
                    entity_type=entity_type,
                    entity_id=entity_id,
                    since=since,
                    until=until,
                    order=order,
                )
            )

        @server.tool(
            name="output_get",
            description=(
                "Read one output's complete record by id, including its full summary and ref, "
                "without loading its parent node or exposing claim credentials. Archived "
                "evidence is hidden unless include_archived=true."
            ),
            annotations=_read_annotations("Read complete output record"),
            structured_output=False,
        )
        def output_get(
            output_id: Annotated[
                str, Field(description="Output id from task-tree search or show.")
            ],
            include_archived: Annotated[
                bool,
                Field(description="Allow reading an output whose leaf is archived."),
            ] = False,
        ) -> CallToolResult:
            return server._operation(
                lambda tree: tree.output_get(output_id, include_archived=include_archived)
            )

        @server.tool(
            name="sediment_get",
            description=(
                "Read one sediment's complete record by id, including its full summary and "
                "source references, without loading source bodies. Visibility follows only the "
                "target branch; archived sources or later promotions do not hide it. Archived "
                "targets require include_archived=true."
            ),
            annotations=_read_annotations("Read complete sediment record"),
            structured_output=False,
        )
        def sediment_get(
            sediment_id: Annotated[
                str, Field(description="Sediment id from task-tree search or show.")
            ],
            include_archived: Annotated[
                bool,
                Field(description="Allow reading a sediment whose target branch is archived."),
            ] = False,
        ) -> CallToolResult:
            return server._operation(
                lambda tree: tree.sediment_get(sediment_id, include_archived=include_archived)
            )

        @server.tool(
            name="branch_add",
            description=(
                "Add a branch below the trunk or another branch to group related task lines."
            ),
            annotations=_write_annotations("Add branch"),
            structured_output=False,
        )
        def branch_add(
            parent_id: Annotated[str, Field(description="Trunk or branch node id.")],
            title: Annotated[str, Field(description="Single-line branch title.")],
            brief: Annotated[str, Field(description="Optional branch brief.")] = "",
        ) -> CallToolResult:
            return server._operation(
                lambda tree: tree.branch_add(parent_id, title=title, brief=brief)
            )

        @server.tool(
            name="leaf_add",
            description=(
                "Add a small, executable leaf task below a branch (or the trunk; a branch "
                "is preferred). Use origin='document' with document_id or doc_revision_id "
                "and optional anchor when the leaf comes from a managed document; otherwise "
                "leave the document fields unset."
            ),
            annotations=_write_annotations("Add leaf"),
            structured_output=False,
        )
        def leaf_add(
            parent_id: Annotated[
                str,
                Field(
                    description="Branch node id (the trunk is accepted, but a branch is preferred)."
                ),
            ],
            title: Annotated[str, Field(description="Single-line leaf title.")],
            brief: Annotated[str, Field(description="Optional leaf brief.")] = "",
            done_criteria: Annotated[
                str | None, Field(description="Optional explicit completion criteria.")
            ] = None,
            origin: Annotated[str, Field(description="'adhoc' (default) or 'document'.")] = "adhoc",
            document_id: Annotated[
                str | None, Field(description="Source document id when origin='document'.")
            ] = None,
            doc_revision_id: Annotated[
                str | None,
                Field(description="Source revision id when origin='document'."),
            ] = None,
            anchor: Annotated[
                str | None, Field(description="Optional source anchor (heading or path).")
            ] = None,
        ) -> CallToolResult:
            return server._operation(
                lambda tree: tree.leaf_add(
                    parent_id,
                    title=title,
                    brief=brief,
                    done_criteria=done_criteria,
                    origin=origin,
                    document_id=document_id,
                    doc_revision_id=doc_revision_id,
                    anchor=anchor,
                )
            )

        @server.tool(
            name="leaf_edit",
            description=(
                "Edit an open leaf's title, brief or done criteria using optimistic "
                "concurrency. Omitted fields are unchanged. Pass an empty string for "
                "done_criteria to clear it; it cannot be cleared with null here."
            ),
            annotations=_write_annotations("Edit leaf"),
            structured_output=False,
        )
        def leaf_edit(
            leaf_id: Annotated[str, Field(description="Leaf node id.")],
            revision: Annotated[
                int, Field(description="Current node revision from node_get or tree_overview.")
            ],
            title: Annotated[str | None, Field(description="New title; omit to keep.")] = None,
            brief: Annotated[
                str | None, Field(description="New brief; pass '' to clear, omit to keep.")
            ] = None,
            done_criteria: Annotated[
                str | None,
                Field(description="New done criteria; pass '' to clear, omit to keep."),
            ] = None,
        ) -> CallToolResult:
            changes: dict[str, Any] = {}
            if title is not None:
                changes["title"] = title
            if brief is not None:
                changes["brief"] = brief
            if done_criteria is not None:
                changes["done_criteria"] = done_criteria
            return server._operation(
                lambda tree: tree.leaf_edit(leaf_id, revision=revision, **changes)
            )

        @server.tool(
            name="leaf_promote",
            description=(
                "Promote a terminal leaf (done or dropped) into a branch, preserving its "
                "history so former outputs and conclusions can become shared context. "
                "This is a one-way transition: there is no demote tool and leaf-only "
                "fields such as done criteria and source linkage are cleared."
            ),
            annotations=_write_annotations("Promote leaf to branch", destructive=True),
            structured_output=False,
        )
        def leaf_promote(
            leaf_id: Annotated[str, Field(description="Terminal leaf node id.")],
        ) -> CallToolResult:
            return server._operation(lambda tree: tree.leaf_promote(leaf_id))

        @server.tool(
            name="search",
            description=(
                "Search nodes (title and brief), current document revisions, outputs and "
                "sediment summaries by case-insensitive substring. Returns bounded snippets "
                "with the owning node location, supports pagination, and hides archived "
                "subtrees unless include_archived is true. Optionally restrict matches to "
                "one or more result types or one branch subtree before pagination."
            ),
            annotations=_read_annotations("Search task tree"),
            structured_output=False,
        )
        def search(
            query: Annotated[
                str, Field(description="Non-empty keyword or phrase (up to 200 characters).")
            ],
            limit: Annotated[
                int, Field(description="Maximum results in this page (1-50; default 20).")
            ] = 20,
            cursor: Annotated[
                str | None,
                Field(
                    description=(
                        "Opaque next_cursor from this search view. Repeat the same query, "
                        "types, branch and include_archived; changed context is rejected."
                    )
                ),
            ] = None,
            include_archived: Annotated[
                bool, Field(description="Include matches in archived subtrees.")
            ] = False,
            types: Annotated[
                list[Literal["node", "document", "output", "sediment"]] | None,
                Field(
                    description=(
                        "Optional non-empty list of result types to include; omit for all four."
                    )
                ),
            ] = None,
            branch_id: Annotated[
                str | None,
                Field(
                    description=(
                        "Optional branch node id whose subtree (including the branch) limits "
                        "matches. Archived branches require include_archived=true."
                    )
                ),
            ] = None,
        ) -> CallToolResult:
            return server._operation(
                lambda tree: tree.search(
                    query,
                    limit=limit,
                    cursor=cursor,
                    include_archived=include_archived,
                    types=types,
                    branch_id=branch_id,
                )
            )

        @server.tool(
            name="branch_archive",
            description=(
                "Hide a non-trunk branch and its subtree from default reads without deleting "
                "data. Rejected with HAS_ACTIVE_CLAIM when any leaf in the subtree has an "
                "unexpired active claim. The trunk cannot be archived."
            ),
            annotations=_write_annotations("Archive branch", idempotent=True),
            structured_output=False,
        )
        def branch_archive(
            branch_id: Annotated[str, Field(description="Non-trunk branch node id.")],
        ) -> CallToolResult:
            return server._operation(lambda tree: tree.branch_archive(branch_id))

        @server.tool(
            name="branch_restore",
            description=(
                "Restore a branch previously archived by clearing only its own archived_at. "
                "Ancestor and descendant archive flags are not changed. Repeating the call "
                "on an already restored branch is a no-op."
            ),
            annotations=_write_annotations("Restore branch", idempotent=True),
            structured_output=False,
        )
        def branch_restore(
            branch_id: Annotated[str, Field(description="Archived non-trunk branch node id.")],
        ) -> CallToolResult:
            return server._operation(lambda tree: tree.branch_restore(branch_id))

        @server.tool(
            name="leaf_block",
            description="Mark an unclaimed, open leaf blocked with a concrete reason.",
            annotations=_write_annotations("Block leaf"),
            structured_output=False,
        )
        def leaf_block(
            leaf_id: Annotated[str, Field(description="Leaf node id.")],
            reason: Annotated[str, Field(description="Concrete blocking condition.")],
        ) -> CallToolResult:
            return server._operation(lambda tree: tree.leaf_block(leaf_id, reason=reason))

        @server.tool(
            name="leaf_reopen",
            description=(
                "Reopen a blocked, done or dropped leaf as open and ready to claim again. "
                "A leaf with an active claim must be released or finished first."
            ),
            annotations=_write_annotations("Reopen leaf"),
            structured_output=False,
        )
        def leaf_reopen(
            leaf_id: Annotated[str, Field(description="Blocked leaf node id.")],
        ) -> CallToolResult:
            return server._operation(lambda tree: tree.leaf_reopen(leaf_id))

        @server.tool(
            name="doc_create",
            description=(
                "Create a managed document on an unarchived trunk, branch or leaf. "
                "role='material' is shared context and may have many documents per node; "
                "role='summary' is the single published conclusion per trunk or branch, "
                "is accepted only on those nodes, and never on a leaf. The result contains "
                "revision metadata, not document body; use doc_get to read it."
            ),
            annotations=_write_annotations("Create document"),
            structured_output=False,
        )
        def doc_create(
            node_id: Annotated[str, Field(description="Trunk or branch node id.")],
            title: Annotated[str, Field(description="Document title.")],
            content: Annotated[str, Field(description="Full Markdown content.")],
            role: Annotated[
                str, Field(description="'material' (default) or 'summary'.")
            ] = "material",
            note: Annotated[str | None, Field(description="Optional change note.")] = None,
        ) -> CallToolResult:
            return server._operation(
                lambda tree: tree.doc_create(
                    node_id, title=title, content=content, role=role, note=note
                )
            )

        @server.tool(
            name="doc_revise",
            description=(
                "Add a new revision of a managed document using optimistic concurrency. "
                "Both the full new title and full new content are required; the previous "
                "revision is preserved. The result contains metadata, not body."
            ),
            annotations=_write_annotations("Revise document"),
            structured_output=False,
        )
        def doc_revise(
            document_id: Annotated[str, Field(description="Document id.")],
            base_revision: Annotated[
                int, Field(description="Latest revision number you read before editing.")
            ],
            title: Annotated[str, Field(description="Full new document title.")],
            content: Annotated[str, Field(description="Full new Markdown content.")],
            note: Annotated[str | None, Field(description="Optional change note.")] = None,
        ) -> CallToolResult:
            return server._operation(
                lambda tree: tree.doc_revise(
                    document_id,
                    base_revision=base_revision,
                    title=title,
                    content=content,
                    note=note,
                )
            )

        @server.tool(
            name="leaf_claim",
            description=(
                "Claim a ready leaf for this server-configured actor. Returns claim_id, a "
                "monotonic fence and a lease expiry. Only one active claim may exist per "
                "leaf; never share credentials across actors."
            ),
            annotations=_write_annotations("Claim leaf"),
            structured_output=False,
        )
        def leaf_claim(
            leaf_id: Annotated[str, Field(description="Ready leaf node id.")],
            lease_seconds: Annotated[
                int,
                Field(description="Lease duration in seconds (60-86400; default 1800)."),
            ] = 1800,
        ) -> CallToolResult:
            return server._operation(
                lambda tree: tree.leaf_claim(leaf_id, lease_seconds=lease_seconds)
            )

        @server.tool(
            name="leaf_renew",
            description=(
                "Renew your active claim lease. Requires the matching claim_id and current "
                "fence; an expired, released or superseded claim is rejected."
            ),
            annotations=_write_annotations("Renew leaf claim"),
            structured_output=False,
        )
        def leaf_renew(
            leaf_id: Annotated[str, Field(description="Claimed leaf node id.")],
            claim_id: Annotated[str, Field(description="Claim id returned by leaf_claim.")],
            fence: Annotated[int, Field(description="Current fence for this claim.")],
            lease_seconds: Annotated[
                int | None,
                Field(description="New lease duration (60-86400); omit to keep current."),
            ] = None,
        ) -> CallToolResult:
            return server._operation(
                lambda tree: tree.leaf_renew(
                    leaf_id,
                    claim_id=claim_id,
                    fence=fence,
                    lease_seconds=lease_seconds,
                )
            )

        @server.tool(
            name="leaf_release",
            description=(
                "Release your active claim without finishing the leaf; the leaf returns "
                "to ready. Requires matching claim_id and fence."
            ),
            annotations=_write_annotations("Release leaf claim"),
            structured_output=False,
        )
        def leaf_release(
            leaf_id: Annotated[str, Field(description="Claimed leaf node id.")],
            claim_id: Annotated[str, Field(description="Claim id returned by leaf_claim.")],
            fence: Annotated[int, Field(description="Current fence for this claim.")],
        ) -> CallToolResult:
            return server._operation(
                lambda tree: tree.leaf_release(leaf_id, claim_id=claim_id, fence=fence)
            )

        @server.tool(
            name="leaf_finish",
            description=(
                "Finish your claimed leaf as done or dropped, with an optional closing note. "
                "Requires matching claim_id and fence. Finished leaves become terminal; "
                "promote one to a branch when it should become shared context."
            ),
            annotations=_write_annotations("Finish leaf claim"),
            structured_output=False,
        )
        def leaf_finish(
            leaf_id: Annotated[str, Field(description="Claimed leaf node id.")],
            claim_id: Annotated[str, Field(description="Claim id returned by leaf_claim.")],
            fence: Annotated[int, Field(description="Current fence for this claim.")],
            outcome: Annotated[str, Field(description="'done' or 'dropped'.")],
            closing_note: Annotated[
                str | None, Field(description="Optional conclusion or reason.")
            ] = None,
        ) -> CallToolResult:
            return server._operation(
                lambda tree: tree.leaf_finish(
                    leaf_id,
                    claim_id=claim_id,
                    fence=fence,
                    outcome=outcome,
                    closing_note=closing_note,
                )
            )

        @server.tool(
            name="output_add",
            description=(
                "Record a durable output reference or conclusion for your claimed leaf. "
                "Requires matching claim_id and fence; the leaf stays in progress."
            ),
            annotations=_write_annotations("Add leaf output"),
            structured_output=False,
        )
        def output_add(
            leaf_id: Annotated[str, Field(description="Claimed leaf node id.")],
            claim_id: Annotated[str, Field(description="Claim id returned by leaf_claim.")],
            fence: Annotated[int, Field(description="Current fence for this claim.")],
            kind: Annotated[
                str, Field(description="Output kind, e.g. 'artifact', 'commit' or 'finding'.")
            ],
            title: Annotated[str, Field(description="Short output title.")],
            summary: Annotated[str | None, Field(description="Optional bounded summary.")] = None,
            ref: Annotated[
                str | None, Field(description="Optional durable reference: URL, path or id.")
            ] = None,
            idempotency_key: Annotated[
                str | None,
                Field(
                    description=(
                        "Optional client retry key (up to 128 characters). Retrying the same "
                        "request returns the first result; reusing it for a different request "
                        "fails with IDEMPOTENCY_CONFLICT."
                    )
                ),
            ] = None,
        ) -> CallToolResult:
            return server._operation(
                lambda tree: tree.output_add(
                    leaf_id,
                    claim_id=claim_id,
                    fence=fence,
                    kind=kind,
                    title=title,
                    summary=summary,
                    ref=ref,
                    idempotency_key=idempotency_key,
                )
            )

        @server.tool(
            name="sediment_add",
            description=(
                "Record a conclusion distilled from a source leaf or promoted branch onto "
                "target branch/trunk node. Give exactly one of source_output_id and "
                "source_doc_revision_id; the target must be an unarchived branch."
            ),
            annotations=_write_annotations("Add sediment"),
            structured_output=False,
        )
        def sediment_add(
            target_node_id: Annotated[
                str, Field(description="Unarchived branch or trunk node receiving the conclusion.")
            ],
            source_node_id: Annotated[
                str, Field(description="Source leaf or promoted branch node id.")
            ],
            summary: Annotated[
                str, Field(description="Bounded conclusion distilled from the source.")
            ],
            source_output_id: Annotated[
                str | None, Field(description="Source output id, if distilling an output.")
            ] = None,
            source_doc_revision_id: Annotated[
                str | None,
                Field(description="Source revision id, if distilling a managed document."),
            ] = None,
            idempotency_key: Annotated[
                str | None,
                Field(
                    description=(
                        "Optional client retry key (up to 128 characters). Retrying the same "
                        "request returns the first result; reusing it for a different request "
                        "fails with IDEMPOTENCY_CONFLICT."
                    )
                ),
            ] = None,
        ) -> CallToolResult:
            return server._operation(
                lambda tree: tree.sediment_add(
                    target_node_id,
                    source_node_id=source_node_id,
                    summary=summary,
                    source_output_id=source_output_id,
                    source_doc_revision_id=source_doc_revision_id,
                    idempotency_key=idempotency_key,
                )
            )


def build_server(
    *,
    workspace: str | Path | None = None,
    actor: str | None = None,
) -> TaskTreeMCPServer:
    """Build the stdio MCP server without starting it."""

    return TaskTreeMCPServer(workspace=workspace, actor=actor)


def run_server(
    *,
    workspace: str | Path | None = None,
    actor: str | None = None,
) -> None:
    """Run the task-tree MCP server over stdio."""

    server = build_server(workspace=workspace, actor=actor)
    if server.temporary_actor:
        logger.warning(
            "No stable actor configured; this MCP process uses temporary identity %s",
            server.actor,
        )
    server.run(transport="stdio")
