"""Command-line entry point: workspaces, snapshots, read-only views and the stdio MCP server."""

from __future__ import annotations

import argparse
import contextlib
import getpass
import json
import os
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

from . import __version__
from .core.service import TaskTree, workspace_db_path
from .diagnostics import diagnose_workspace
from .errors import ErrorCode, TaskTreeError
from .limits import (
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
    DEFAULT_OUTPUTS_LIMIT,
    DEFAULT_OVERVIEW_DEPTH,
    DEFAULT_OVERVIEW_LIMIT,
    DEFAULT_REVISION_LIST_LIMIT,
    DEFAULT_SEARCH_LIMIT,
    DEFAULT_SEDIMENTS_LIMIT,
    MAX_DOC_FIND_CONTEXT_LINES,
    MAX_DORMANT_AFTER_DAYS,
    MAX_LIST_LIMIT,
    MAX_OVERVIEW_DEPTH,
    MAX_OVERVIEW_LIMIT,
    MAX_SEARCH_LIMIT,
)


class _JsonArgumentParser(argparse.ArgumentParser):
    """Keep argparse errors machine-readable when --json is requested.

    Argument parsing happens before a workspace is opened; no domain state
    is touched on the error path.
    """

    def error(self, message: str) -> None:  # type: ignore[override]
        if "--json" in sys.argv[1:]:
            print(
                json.dumps(
                    {
                        "ok": False,
                        "error": {
                            "code": "INVALID_ARGUMENT",
                            "message": message,
                        },
                    },
                    ensure_ascii=False,
                )
            )
            raise SystemExit(2)
        super().error(message)


def _default_actor() -> str:
    configured = os.environ.get("TASK_TREE_ACTOR")
    if configured and configured.strip():
        return configured.strip()
    try:
        login = getpass.getuser()
    except (OSError, KeyError):  # pragma: no cover - host account APIs vary
        login = ""
    return login.strip() or "owner"


def _workspace_from_argument(path: str | None) -> str:
    if path is not None:
        return path
    environment = os.environ.get("TASK_TREE_WORKSPACE")
    return environment.strip() if environment and environment.strip() else "."


_REPEATABLE_CHOICE_HINTS = {
    "status": (
        "Pass one status per --status option, for example: "
        "--status open --status in_progress. Do not join statuses with commas."
    ),
    "statuses": (
        "Pass one status per --status option, for example: "
        "--status open --status in_progress. Do not join statuses with commas."
    ),
    "types": (
        "Pass one type per --type option, for example: "
        "--type node --type document. Do not join types with commas."
    ),
    "leaf_statuses": (
        "Pass one status per --leaf-status option, for example: "
        "--leaf-status open --leaf-status blocked. Do not join statuses with commas."
    ),
}


def _cli_error_hint(exc: TaskTreeError) -> str | None:
    """Make repeatable CLI choices actionable without changing domain validation."""
    if (
        exc.code == ErrorCode.INVALID_ARGUMENT
        and "must be one of:" in exc.message
        and exc.details.get("field") in _REPEATABLE_CHOICE_HINTS
    ):
        return _REPEATABLE_CHOICE_HINTS[exc.details["field"]]
    return exc.hint


def _report_error(exc: TaskTreeError, *, json_mode: bool) -> None:
    hint = _cli_error_hint(exc)
    if json_mode:
        error = exc.to_dict()
        if hint:
            error["hint"] = hint
        else:
            error.pop("hint", None)
        print(json.dumps({"ok": False, "error": error}, ensure_ascii=False))
    else:
        print(f"error [{exc.code}]: {exc.message}", file=sys.stderr)
        if hint:
            print(f"hint: {hint}", file=sys.stderr)


def build_parser() -> argparse.ArgumentParser:
    parser = _JsonArgumentParser(
        prog="task-tree",
        description="Local-first task tree and project knowledge base for humans and agents.",
    )
    parser.add_argument("--version", action="version", version=f"task-tree {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init", help="Initialize a workspace database and trunk.")
    init.add_argument(
        "path",
        nargs="?",
        default=".",
        help="Workspace directory (default: current directory).",
    )
    init.add_argument("--actor", default=None, help="Self-asserted actor name recorded in events.")
    init.add_argument("--project-name", default=None, help="Display name for the project.")
    init.add_argument("--json", action="store_true", help="Print one machine-readable JSON object.")

    mcp = sub.add_parser(
        "mcp",
        help="Run the MCP server over stdio for the configured workspace and actor.",
    )
    mcp.add_argument(
        "--workspace",
        default=None,
        help="Workspace directory (default: TASK_TREE_WORKSPACE or current directory).",
    )
    mcp.add_argument(
        "--actor",
        default=None,
        help=(
            "Stable actor label recorded for writes (default: TASK_TREE_ACTOR or a "
            "process-local temporary agent-* label)."
        ),
    )

    export = sub.add_parser(
        "export",
        help="Export a workspace as a portable JSON snapshot or a read-only Markdown review.",
    )
    export.add_argument(
        "path",
        nargs="?",
        default=".",
        help="Workspace directory (default: current directory).",
    )
    export.add_argument(
        "--format",
        choices=("json", "markdown"),
        default="json",
        help="Portable JSON (default; the only format accepted by import) or readable Markdown.",
    )
    export.add_argument(
        "-o",
        "--output",
        default="-",
        help="Output file, or - for stdout (default: stdout).",
    )

    restore = sub.add_parser(
        "import",
        help="Restore a portable JSON snapshot into a new, empty workspace.",
    )
    restore.add_argument("snapshot", help="Snapshot JSON file, or - to read it from stdin.")
    restore.add_argument(
        "path",
        nargs="?",
        default=".",
        help="Target workspace directory; it must not already contain a task tree (default: .).",
    )
    restore.add_argument(
        "--actor", default=None, help="Self-asserted actor name for this operation."
    )
    restore.add_argument(
        "--json", action="store_true", help="Print one machine-readable JSON object."
    )

    sub.add_parser("version", help="Print the task-tree version.")

    doctor = sub.add_parser(
        "doctor",
        help="Check an existing workspace without initializing, migrating or changing it.",
    )
    doctor.add_argument(
        "path",
        nargs="?",
        default=None,
        help="Workspace directory (default: TASK_TREE_WORKSPACE or current directory).",
    )
    doctor.add_argument(
        "--json", action="store_true", help="Print one machine-readable health report."
    )

    leaves = sub.add_parser(
        "leaves",
        help="List leaves matching the work-queue filters without claiming them.",
    )
    leaves.add_argument(
        "path",
        nargs="?",
        default=None,
        help="Workspace directory (default: TASK_TREE_WORKSPACE or current directory).",
    )
    leaves.add_argument(
        "--status",
        action="append",
        default=None,
        help=(
            "Filter by effective status: open, in_progress, blocked, done or dropped. "
            "Repeat --status to match several statuses."
        ),
    )
    leaves.add_argument(
        "--claimed-by",
        default=None,
        metavar="ACTOR",
        help="Filter by the actor holding a current, unexpired claim.",
    )
    leaves.add_argument(
        "--unclaimed",
        action="store_true",
        help=(
            "Keep only leaves without an unexpired, unreleased claim. "
            "Expired or released claims do not hide a leaf."
        ),
    )
    leaves.add_argument(
        "--claimed",
        action="store_true",
        help=(
            "Keep only leaves with an unexpired, unreleased active claim. "
            "Released or expired claims do not count; this does not reserve, renew "
            "or release work. Cannot be combined with --unclaimed."
        ),
    )
    leaves.add_argument(
        "--claimable",
        action="store_true",
        help=(
            "Keep only non-archived leaves whose current effective status is open, "
            "the state required to claim them now. This does not reserve or claim work, "
            "and still excludes archived leaves with --include-archived. It is distinct "
            "from --unclaimed, which also includes blocked and terminal leaves."
        ),
    )
    leaves.add_argument(
        "--include-details",
        action="store_true",
        help=(
            "Include each returned leaf's stored brief and done criteria verbatim, "
            "without loading documents or sediments. Empty criteria remain null in JSON "
            "and are omitted from human output. This is not a filter or cursor option."
        ),
    )
    leaves.add_argument(
        "--include-ancestor-path",
        action="store_true",
        help=(
            "Add each returned leaf's ordered ancestors from trunk through direct parent "
            "as id and current title pairs. Human output prints a 'path:' line containing "
            "a JSON array of current ancestor titles. Quotes, backslashes, and control "
            "characters are escaped as standard JSON; non-ASCII titles remain readable. "
            "This is a current-page projection, not a filter or cursor option. "
            "Use --json for structured data."
        ),
    )
    leaves.add_argument(
        "--branch",
        dest="branch_id",
        default=None,
        metavar="ID",
        help="Limit results to leaves under this branch (including descendants).",
    )
    leaves.add_argument(
        "--title-contains",
        default=None,
        metavar="TEXT",
        help=(
            "Keep leaves whose own title contains TEXT as one contiguous substring "
            "after Unicode NFKC, casefold and a final NFKC normalization; surrounding "
            "whitespace is ignored. After trimming, TEXT must be one line without "
            "control or line-separator characters. Parent titles, briefs and other "
            "fields are not searched."
        ),
    )
    leaves.add_argument(
        "--parent-title-contains",
        default=None,
        metavar="TEXT",
        help=(
            "Keep leaves whose direct parent branch's current title contains TEXT "
            "using the same single-line Unicode fold and contiguous-substring rules "
            "as --title-contains. Ancestors, leaf titles and other fields are not "
            "searched; visible archived handling is unchanged."
        ),
    )
    leaves.add_argument(
        "--created-since",
        default=None,
        metavar="TIMESTAMP",
        help=(
            "Keep leaves whose own stored created_at is at or after this ISO 8601 "
            "timestamp with an explicit UTC offset; input is truncated to milliseconds "
            "before comparison. Combines with --created-before as a half-open "
            "[created_since, created_before) window. Creation time is immutable; "
            "this read-only filter does not inspect updates, claims or finish times."
        ),
    )
    leaves.add_argument(
        "--created-before",
        default=None,
        metavar="TIMESTAMP",
        help=(
            "Keep leaves whose own stored created_at is strictly before this ISO 8601 "
            "timestamp with an explicit UTC offset; input is truncated to milliseconds "
            "before comparison. It does not inspect updates, claim expiry or finish "
            "times and does not change stored times."
        ),
    )
    leaves.add_argument(
        "--updated-since",
        default=None,
        metavar="TIMESTAMP",
        help=(
            "Keep leaves whose own updated_at is at or after this ISO 8601 timestamp "
            "with an explicit UTC offset; input is truncated to milliseconds before "
            "comparison. Combines with --updated-before as a half-open "
            "[updated_since, updated_before) window."
        ),
    )
    leaves.add_argument(
        "--updated-before",
        default=None,
        metavar="TIMESTAMP",
        help=(
            "Keep leaves whose own updated_at is strictly before this ISO 8601 timestamp "
            "with an explicit UTC offset; input is truncated to milliseconds before "
            "comparison. It does not inspect claim expiry or change times."
        ),
    )
    leaves.add_argument(
        "--closed-since",
        default=None,
        metavar="TIMESTAMP",
        help=(
            "Keep currently done or dropped leaves whose derived closed_at is at or "
            "after this ISO 8601 timestamp with an explicit UTC offset; input is "
            "truncated to milliseconds before comparison. Combines with --closed-before "
            "as a half-open [closed_since, closed_before) window. Excludes leaves without "
            "a current terminal finish and does not change stored times."
        ),
    )
    leaves.add_argument(
        "--closed-before",
        default=None,
        metavar="TIMESTAMP",
        help=(
            "Keep currently done or dropped leaves whose derived closed_at is strictly "
            "before this ISO 8601 timestamp with an explicit UTC offset; input is "
            "truncated to milliseconds before comparison. Excludes leaves without a "
            "current terminal finish and does not inspect claim expiry or change times."
        ),
    )
    leaves.add_argument(
        "--lease-expires-before",
        default=None,
        metavar="TIMESTAMP",
        help=(
            "Keep leaves whose current active claim expires strictly before this "
            "ISO 8601 timestamp with an explicit UTC offset; input is truncated to "
            "milliseconds before comparison. Already expired or released claims are "
            "not active and never match, and leaves without an active claim are "
            "excluded. This is a read-only upper-bound filter, not a lease renewal."
        ),
    )
    leaves.add_argument(
        "--sort",
        choices=(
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
        default="created",
        help=(
            "Leaf order: created keeps stable creation order (default); created_desc shows "
            "the newest created leaves first by their stored creation time, preserving "
            "creation order for equal timestamps; updated shows "
            "the most recently updated leaves first; updated_asc shows the least recently "
            "updated leaves first using the same own-update timestamp, without implying "
            "open, unclaimed or actionable status; title orders ascending by the "
            "Unicode code-point order of NFKC→casefold→NFKC folded leaf titles without "
            "locale, pinyin or numeric-natural ordering; parent_title groups leaves "
            "ascending by that same fold of their direct parent branch's current title, "
            "preserving creation order within each group; closed shows the latest "
            "terminal finishes first and closed_asc shows the earliest current "
            "finishes first; both put leaves without closed_at last, and ties and "
            "the trailing group keep creation order. lease_expires_asc puts leaves "
            "with a current active claim first by expiry ascending, so the soonest "
            "expiry comes first; leaves without an active claim follow in creation "
            "order. Ties preserve creation order, and this sort never renews, "
            "extends or releases a claim."
        ),
    )
    leaves.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_LEAF_LIST_LIMIT,
        help=f"Maximum leaves to print, 1-200 (default: {DEFAULT_LEAF_LIST_LIMIT}).",
    )
    leaves.add_argument(
        "--cursor",
        default=None,
        help=(
            "Opaque next_cursor from a previous leaves response. Repeat equivalent "
            "filters (title text is compared after the same final Unicode "
            "NFKC→casefold→NFKC fold; time bounds are compared normalized to UTC), "
            "unclaimed, claimed, claimable, branch, include-archived option "
            "and sort; changing them requires starting again."
        ),
    )
    leaves.add_argument(
        "--include-archived",
        action="store_true",
        help="Include archived leaves and allow an archived branch as --branch.",
    )
    leaves.add_argument(
        "--json", action="store_true", help="Print one machine-readable JSON object."
    )

    overview = sub.add_parser(
        "overview",
        help="Show a read-only overview of the trunk, branches and leaves without MCP.",
    )
    overview.add_argument(
        "path",
        nargs="?",
        default=None,
        help="Workspace directory (default: TASK_TREE_WORKSPACE or current directory).",
    )
    overview.add_argument(
        "--branch",
        dest="branch_id",
        default=None,
        help=(
            "Show only this branch subtree, including descendant branches; depth and counts "
            "start at this branch. Archived branches require --include-archived."
        ),
    )
    overview.add_argument(
        "--max-depth",
        type=int,
        default=DEFAULT_OVERVIEW_DEPTH,
        help=(
            f"Branch depth to expand, 0-{MAX_OVERVIEW_DEPTH} with --branch, otherwise "
            f"1-{MAX_OVERVIEW_DEPTH} (default: {DEFAULT_OVERVIEW_DEPTH}; the trunk or selected branch is depth 0)."
        ),
    )
    overview.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_OVERVIEW_LIMIT,
        help=(
            f"Maximum nodes to print, 1-{MAX_OVERVIEW_LIMIT} (default: {DEFAULT_OVERVIEW_LIMIT})."
        ),
    )
    overview.add_argument(
        "--cursor",
        default=None,
        help=(
            "Opaque next_cursor from a previous response, for the next page; repeat the "
            "same --branch and other options."
        ),
    )
    overview.add_argument(
        "--include-archived",
        action="store_true",
        help="Include archived branches and their descendants.",
    )
    overview.add_argument(
        "--dormant-after-days",
        type=int,
        default=DEFAULT_DORMANT_AFTER_DAYS,
        help=(
            f"Days without subtree activity before a branch is shown as dormant, "
            f"1-{MAX_DORMANT_AFTER_DAYS} (default: {DEFAULT_DORMANT_AFTER_DAYS})."
        ),
    )
    overview.add_argument(
        "--sort",
        choices=("created", "recent"),
        default="created",
        help=(
            "Sibling order: created keeps stable creation order (default); recent shows "
            "the latest whole-subtree activity first, with creation order for ties."
        ),
    )
    overview.add_argument(
        "--leaf-status",
        dest="leaf_statuses",
        action="append",
        default=None,
        help=(
            "Show only nodes whose whole visible subtree contains a leaf in this effective "
            "status: open, in_progress, blocked, done or dropped. Repeat --leaf-status to "
            "match several statuses; omitted returns all nodes."
        ),
    )
    overview.add_argument(
        "--show-activity",
        action="store_true",
        help=(
            "In human-readable output, print each returned node's existing whole-subtree "
            "last_activity_at below that node; JSON output is unchanged."
        ),
    )
    overview.add_argument(
        "--json", action="store_true", help="Print one machine-readable JSON object."
    )

    search = sub.add_parser(
        "search",
        help="Search nodes, current document revisions, outputs and sediments without MCP.",
    )
    search.add_argument(
        "query",
        help="Case-insensitive text to find in titles, briefs, documents and summaries.",
    )
    search.add_argument(
        "path",
        nargs="?",
        default=None,
        help="Workspace directory (default: TASK_TREE_WORKSPACE or current directory).",
    )
    search.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_SEARCH_LIMIT,
        help=(f"Maximum matches to print, 1-{MAX_SEARCH_LIMIT} (default: {DEFAULT_SEARCH_LIMIT})."),
    )
    search.add_argument(
        "--cursor",
        default=None,
        help=(
            "Opaque next_cursor from a previous search response. Repeat the same query, "
            "types, branch and include-archived option; changing them requires starting again."
        ),
    )
    search.add_argument(
        "--include-archived",
        action="store_true",
        help="Include matches from archived branches and their descendants.",
    )
    search.add_argument(
        "--type",
        dest="types",
        action="append",
        default=None,
        metavar="TYPE",
        help=(
            "Restrict matches to node, document, output or sediment. Repeat to combine types "
            "(default: all)."
        ),
    )
    search.add_argument(
        "--branch",
        dest="branch_id",
        default=None,
        metavar="ID",
        help=(
            "Limit matches to this branch subtree, including the branch itself. "
            "Archived branches require --include-archived."
        ),
    )
    search.add_argument(
        "--json", action="store_true", help="Print one machine-readable JSON object."
    )

    show = sub.add_parser(
        "show",
        help="Show one node's metadata, claim summary and related records without MCP.",
    )
    show.add_argument("node_id", help="Node id (trunk, branch or leaf).")
    show.add_argument(
        "path",
        nargs="?",
        default=None,
        help="Workspace directory (default: TASK_TREE_WORKSPACE or current directory).",
    )
    section_defaults = {
        "children": DEFAULT_CHILDREN_LIMIT,
        "docs": DEFAULT_DOCS_LIMIT,
        "outputs": DEFAULT_OUTPUTS_LIMIT,
        "sediments": DEFAULT_SEDIMENTS_LIMIT,
    }
    for section, default_limit in section_defaults.items():
        show.add_argument(
            f"--{section}-limit",
            type=int,
            default=default_limit,
            help=(f"Maximum {section} to print, 1-{MAX_LIST_LIMIT} (default: {default_limit})."),
        )
        show.add_argument(
            f"--{section}-cursor",
            default=None,
            help=(
                f"Opaque next_cursor from this node's {section} section. Keep the same node "
                "and include-archived option; cursors from other sections or nodes are rejected."
            ),
        )
    show.add_argument(
        "--include-archived",
        action="store_true",
        help="Allow an archived node and include archived children or related records.",
    )
    show.add_argument(
        "--show-updated",
        action="store_true",
        help="In human output only, also print the node's own stored updated_at.",
    )
    show.add_argument("--json", action="store_true", help="Print one machine-readable JSON object.")

    doc = sub.add_parser(
        "doc",
        help="Read one document revision's full content and metadata without MCP.",
    )
    doc.add_argument("document_id", help="Document id from task-tree show.")
    doc.add_argument(
        "path",
        nargs="?",
        default=None,
        help="Workspace directory (default: TASK_TREE_WORKSPACE or current directory).",
    )
    doc.add_argument(
        "--revision",
        dest="revision_no",
        type=int,
        default=None,
        help="Specific revision number to read; omit for the latest revision.",
    )
    doc.add_argument(
        "--include-archived",
        action="store_true",
        help="Allow reading a document from an archived branch.",
    )
    doc.add_argument("--json", action="store_true", help="Print one machine-readable JSON object.")

    revision = sub.add_parser(
        "revision",
        help="Read one immutable document revision by UUID, without its document id.",
    )
    revision.add_argument(
        "revision_id",
        help="Immutable revision UUID, such as a sediment's source_doc_revision_id.",
    )
    revision.add_argument(
        "path",
        nargs="?",
        default=None,
        help="Workspace directory (default: TASK_TREE_WORKSPACE or current directory).",
    )
    revision.add_argument(
        "--include-archived",
        action="store_true",
        help="Allow reading a revision whose document belongs to an archived branch.",
    )
    revision.add_argument(
        "--json", action="store_true", help="Print one machine-readable JSON object."
    )

    diff = sub.add_parser(
        "diff",
        help="Compare two revisions of one document as a bounded read-only line diff.",
    )
    diff.add_argument("document_id", help="Document id from task-tree show.")
    diff.add_argument(
        "path",
        nargs="?",
        default=None,
        help="Workspace directory (default: TASK_TREE_WORKSPACE or current directory).",
    )
    diff.add_argument(
        "--from-revision",
        type=int,
        required=True,
        help="Positive revision number for the left/old side.",
    )
    diff.add_argument(
        "--to-revision",
        type=int,
        required=True,
        help="Positive revision number for the right/new side.",
    )
    diff.add_argument(
        "--context",
        dest="context_lines",
        type=int,
        default=DEFAULT_DIFF_CONTEXT_LINES,
        help=(f"Unchanged lines around each change (default: {DEFAULT_DIFF_CONTEXT_LINES})."),
    )
    diff.add_argument(
        "--max-lines",
        type=int,
        default=DEFAULT_DIFF_MAX_LINES,
        help=(
            "Maximum unified-diff lines returned, including headers and hunks "
            f"(default: {DEFAULT_DIFF_MAX_LINES})."
        ),
    )
    diff.add_argument(
        "--include-archived",
        action="store_true",
        help="Allow comparing revisions of a document from an archived branch.",
    )
    diff.add_argument("--json", action="store_true", help="Print one machine-readable JSON object.")

    excerpt = sub.add_parser(
        "excerpt",
        help="Read a bounded window of logical lines from one document revision.",
    )
    excerpt.add_argument("document_id", help="Document id from task-tree show.")
    excerpt.add_argument(
        "path",
        nargs="?",
        default=None,
        help="Workspace directory (default: TASK_TREE_WORKSPACE or current directory).",
    )
    excerpt.add_argument(
        "--revision",
        dest="revision_no",
        type=int,
        default=None,
        help="Specific revision number to read; omit for the latest revision.",
    )
    excerpt.add_argument(
        "--start-line",
        type=int,
        default=1,
        help="One-based logical line where the returned window starts (default: 1).",
    )
    excerpt.add_argument(
        "--max-lines",
        type=int,
        default=DEFAULT_DOC_EXCERPT_LINES,
        help=f"Maximum logical lines returned (default: {DEFAULT_DOC_EXCERPT_LINES}).",
    )
    excerpt.add_argument(
        "--include-archived",
        action="store_true",
        help="Allow reading a document from an archived branch.",
    )
    excerpt.add_argument(
        "--json", action="store_true", help="Print one machine-readable JSON object."
    )

    find = sub.add_parser(
        "find",
        help="Locate case-insensitive query matches in one document revision's logical lines.",
    )
    find.add_argument("document_id", help="Document id from task-tree show.")
    find.add_argument("query", help="Case-insensitive single-line text to locate.")
    find.add_argument(
        "path",
        nargs="?",
        default=None,
        help="Workspace directory (default: TASK_TREE_WORKSPACE or current directory).",
    )
    find.add_argument(
        "--revision",
        dest="revision_no",
        type=int,
        default=None,
        help="Specific revision number to search; omit for the latest revision.",
    )
    find.add_argument(
        "--start-line",
        type=int,
        default=1,
        help="One-based first logical line to search, inclusive (default: 1).",
    )
    find.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_DOC_FIND_LIMIT,
        help=f"Maximum matching lines returned (default: {DEFAULT_DOC_FIND_LIMIT}).",
    )
    find.add_argument(
        "--context",
        dest="context_lines",
        type=int,
        default=DEFAULT_DOC_FIND_CONTEXT_LINES,
        help=(
            "Preview lines before and after each shown match "
            f"(0-{MAX_DOC_FIND_CONTEXT_LINES}; default: {DEFAULT_DOC_FIND_CONTEXT_LINES})."
        ),
    )
    find.add_argument(
        "--include-archived",
        action="store_true",
        help="Allow searching a document from an archived branch.",
    )
    find.add_argument("--json", action="store_true", help="Print one machine-readable JSON object.")

    outline = sub.add_parser(
        "outline",
        help=(
            "List bounded Markdown ATX and single-line Setext headings, with each heading's "
            "parent line and inclusive section range, from one document revision."
        ),
    )
    outline.add_argument("document_id", help="Document id from task-tree show.")
    outline.add_argument(
        "path",
        nargs="?",
        default=None,
        help="Workspace directory (default: TASK_TREE_WORKSPACE or current directory).",
    )
    outline.add_argument(
        "--revision",
        dest="revision_no",
        type=int,
        default=None,
        help="Specific revision number; omit for the latest revision.",
    )
    outline.add_argument(
        "--start-line",
        type=int,
        default=1,
        help="One-based first logical line whose headings are considered (default: 1).",
    )
    outline.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_DOC_OUTLINE_LIMIT,
        help=f"Maximum headings returned (default: {DEFAULT_DOC_OUTLINE_LIMIT}).",
    )
    outline.add_argument(
        "--min-level",
        type=int,
        default=1,
        help="Lowest Markdown heading level included (1-6; default: 1).",
    )
    outline.add_argument(
        "--max-level",
        type=int,
        default=6,
        help="Highest Markdown heading level included (1-6; default: 6).",
    )
    outline.add_argument(
        "--include-archived",
        action="store_true",
        help="Allow reading a document from an archived branch.",
    )
    outline.add_argument(
        "--json", action="store_true", help="Print one machine-readable JSON object."
    )

    output = sub.add_parser(
        "output",
        help="Read one output's complete record by id, including its full summary and ref.",
    )
    output.add_argument("output_id", help="Output id from task-tree search or show.")
    output.add_argument(
        "path",
        nargs="?",
        default=None,
        help="Workspace directory (default: TASK_TREE_WORKSPACE or current directory).",
    )
    output.add_argument(
        "--include-archived",
        action="store_true",
        help="Allow reading an output whose leaf is archived.",
    )
    output.add_argument(
        "--json", action="store_true", help="Print one machine-readable JSON object."
    )

    sediment = sub.add_parser(
        "sediment",
        help="Read one sediment's complete record by id without loading source bodies.",
    )
    sediment.add_argument("sediment_id", help="Sediment id from task-tree search or show.")
    sediment.add_argument(
        "path",
        nargs="?",
        default=None,
        help="Workspace directory (default: TASK_TREE_WORKSPACE or current directory).",
    )
    sediment.add_argument(
        "--include-archived",
        action="store_true",
        help="Allow reading a sediment whose target branch is archived.",
    )
    sediment.add_argument(
        "--json", action="store_true", help="Print one machine-readable JSON object."
    )

    revisions = sub.add_parser(
        "revisions",
        help="List one document's revision metadata, newest or oldest first, without content bodies.",
    )
    revisions.add_argument("document_id", help="Document id from task-tree show.")
    revisions.add_argument(
        "path",
        nargs="?",
        default=None,
        help="Workspace directory (default: TASK_TREE_WORKSPACE or current directory).",
    )
    revisions.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_REVISION_LIST_LIMIT,
        help=(
            f"Maximum revisions to list, 1-{MAX_LIST_LIMIT} "
            f"(default: {DEFAULT_REVISION_LIST_LIMIT})."
        ),
    )
    revisions.add_argument(
        "--before",
        type=int,
        default=None,
        help="Show only revisions older than this revision number, for the next page.",
    )
    revisions.add_argument(
        "--after",
        type=int,
        default=None,
        help=(
            "Show only revisions newer than this revision number (minimum 0). "
            "Combine with --before to page through the selected slice."
        ),
    )
    revisions.add_argument(
        "--order",
        default="desc",
        metavar="{desc,asc}",
        help=(
            "Revision order: desc lists newest first (default); asc lists oldest first "
            "for forward replay with --after."
        ),
    )
    revisions.add_argument(
        "--include-archived",
        action="store_true",
        help="Allow listing revisions of a document from an archived branch.",
    )
    revisions.add_argument(
        "--json", action="store_true", help="Print one machine-readable JSON object."
    )
    history = sub.add_parser(
        "history",
        help="List audit metadata without event payloads or claim credentials.",
    )
    history.add_argument(
        "path",
        nargs="?",
        default=None,
        help="Workspace directory (default: TASK_TREE_WORKSPACE or current directory).",
    )
    history.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_EVENT_LIST_LIMIT,
        help=(f"Maximum events to list, 1-{MAX_LIST_LIMIT} (default: {DEFAULT_EVENT_LIST_LIMIT})."),
    )
    history.add_argument(
        "--before",
        dest="before_seq",
        type=int,
        default=None,
        help="Show only events with a lower sequence number, for the next page.",
    )
    history.add_argument(
        "--after",
        dest="after_seq",
        type=int,
        default=None,
        help=(
            "Show only events with a higher sequence number (minimum 0), for incremental "
            "reads. Combine with --before to page through the selected slice."
        ),
    )
    history.add_argument(
        "--order",
        default="desc",
        metavar="{desc,asc}",
        help=(
            "Sequence order: desc lists newest first (default); asc lists oldest first "
            "for forward replay with --after."
        ),
    )
    history.add_argument(
        "--type",
        dest="event_type",
        action="append",
        default=None,
        help=(
            "Exact event type to show (for example leaf.claimed or sediment.created). "
            "Repeat --type to match several types."
        ),
    )
    history.add_argument(
        "--actor",
        dest="actor",
        action="append",
        default=None,
        help=("Exact self-asserted actor label to show. Repeat --actor to match several actors."),
    )
    history.add_argument(
        "--entity-type",
        default=None,
        help="Exact sanitized entity type to show (for example leaf, node, or output).",
    )
    history.add_argument(
        "--entity-id",
        default=None,
        help=(
            "Exact UUID shown as the event entity id after sanitization. "
            "Raw claim credentials are not matched."
        ),
    )
    history.add_argument(
        "--since",
        default=None,
        metavar="TIMESTAMP",
        help=(
            "Include events at or after this ISO 8601 timestamp with an explicit UTC offset "
            "(for example 2026-12-19T08:00:00+08:00)."
        ),
    )
    history.add_argument(
        "--until",
        default=None,
        metavar="TIMESTAMP",
        help=(
            "Include events strictly before this ISO 8601 timestamp with an explicit UTC offset; "
            "the window is [since, until)."
        ),
    )
    history.add_argument(
        "--json", action="store_true", help="Print one machine-readable JSON object."
    )
    return parser


def _print_doctor(report: dict[str, object]) -> None:
    labels = {"ok": " OK ", "warning": "WARN", "error": "ERR "}
    print(f"task-tree doctor {__version__}")
    print(f"Workspace: {report['workspace']}")
    print(f"Database: {report['database']}")
    for item in report["checks"]:
        status = item["status"]
        print(f"[{labels[status]}] {item['id']}: {item['message']}")
        if item.get("hint"):
            print(f"         hint: {item['hint']}")
    summary = report["summary"]
    print(
        f"Result: {report['status']} "
        f"({summary['passed']} passed, {summary['warnings']} warnings, {summary['errors']} errors)"
    )


def _print_leaves(payload: dict[str, object]) -> None:
    project = payload["project"]
    filters = payload["filters"]
    print(f"task-tree leaves {__version__}")
    print(f"Project: {project['name']} (schema v{payload['schema_version']})")
    selected = []
    filter_statuses = filters["statuses"]
    if len(filter_statuses) == 1:
        selected.append(f"status={filter_statuses[0]}")
    elif filter_statuses:
        selected.append(f"statuses={','.join(filter_statuses)}")
    if filters["claimed_by"] is not None:
        selected.append(f"claimed_by={filters['claimed_by']}")
    if filters["claimed"]:
        selected.append("claimed=true")
    if filters["unclaimed"]:
        selected.append("unclaimed=true")
    if filters["claimable"]:
        selected.append("claimable=true")
    if filters["branch_id"] is not None:
        selected.append(f"branch_id={filters['branch_id']}")
    if filters["title_contains"] is not None:
        selected.append(f"title_contains={filters['title_contains']}")
    if filters["parent_title_contains"] is not None:
        selected.append(f"parent_title_contains={filters['parent_title_contains']}")
    if filters["created_since"] is not None:
        selected.append(f"created_since={filters['created_since']}")
    if filters["created_before"] is not None:
        selected.append(f"created_before={filters['created_before']}")
    if filters["updated_since"] is not None:
        selected.append(f"updated_since={filters['updated_since']}")
    if filters["updated_before"] is not None:
        selected.append(f"updated_before={filters['updated_before']}")
    if filters["closed_since"] is not None:
        selected.append(f"closed_since={filters['closed_since']}")
    if filters["closed_before"] is not None:
        selected.append(f"closed_before={filters['closed_before']}")
    if filters["lease_expires_before"] is not None:
        selected.append(f"lease_expires_before={filters['lease_expires_before']}")
    if filters["include_archived"]:
        selected.append("include_archived=true")
    if payload["sort"] != "created":
        selected.append(f"sort={payload['sort']}")
    if selected:
        print(f"Filters: {', '.join(selected)}")
    items = payload["leaves"]
    print(
        f"Leaves: {len(items)} shown, {payload['total_matches']} matched (limit {payload['limit']})"
    )
    counts = payload["status_counts"]
    print("Matched leaf status: " + ", ".join(f"{status}={counts[status]}" for status in counts))
    for leaf in items:
        qualifiers = [leaf["effective_status"]]
        if leaf["archived"]:
            qualifiers.append("archived")
        claim = leaf["active_claim"]
        if claim is not None:
            qualifiers.append(f"claimed by {claim['actor']} until {claim['expires_at']}")
        print(f"- {leaf['id']} [{'; '.join(qualifiers)}]")
        print(f"  {leaf['title']}")
        print(f"  branch: {leaf['parent_title']}")
        if "ancestor_path" in leaf:
            print(
                "  path: "
                + json.dumps(
                    [ancestor["title"] for ancestor in leaf["ancestor_path"]], ensure_ascii=False
                )
            )
        print(f"  created: {leaf['created_at']}")
        print(f"  updated: {leaf['updated_at']}")
        if leaf["effective_status"] == "blocked" and leaf["blocked_reason"]:
            print(f"  blocked: {leaf['blocked_reason']}")
        if leaf["closed_at"] is not None:
            print(f"  closed: {leaf['closed_at']}")
        if leaf.get("brief"):
            print("  brief:")
            _print_indented_block(leaf["brief"], indent="    ")
        if leaf.get("done_criteria"):
            print("  done criteria:")
            _print_indented_block(leaf["done_criteria"], indent="    ")
    if payload["truncated"]:
        print(f"More results available; next cursor: {payload['next_cursor']}")
        print(
            "To continue: repeat the same filters and options, "
            "passing the cursor above as --cursor."
        )


def _print_overview(payload: dict[str, object], *, show_activity: bool = False) -> None:
    project = payload["project"]
    print(f"task-tree overview {__version__}")
    print(f"Project: {project['name']} (schema v{payload['schema_version']})")
    print(
        f"Tree: {len(payload['nodes'])} shown, {payload['total_visible_nodes']} visible "
        f"(max depth {payload['max_depth']}, limit {payload['limit']})"
    )
    filters = []
    if payload["branch_id"] is not None:
        filters.append(f"branch_id={payload['branch_id']}")
    if payload["include_archived"]:
        filters.append("include_archived=true")
    if payload["dormant_after_days"] != DEFAULT_DORMANT_AFTER_DAYS:
        filters.append(f"dormant_after_days={payload['dormant_after_days']}")
    if payload["sort"] != "created":
        filters.append(f"sort={payload['sort']}")
    if payload["leaf_statuses"]:
        filters.append("leaf_statuses=" + ",".join(payload["leaf_statuses"]))
    if filters:
        print(f"Filters: {', '.join(filters)}")
    counts = payload["leaf_status_counts"]
    print("Visible leaf status: " + ", ".join(f"{status}={counts[status]}" for status in counts))
    scope_counts = payload["scope_leaf_status_counts"]
    print(
        "Scope leaf status: "
        + ", ".join(f"{status}={scope_counts[status]}" for status in scope_counts)
    )
    nodes = payload["nodes"]
    visible_ids = {node["id"] for node in nodes}
    children: dict[str, list[dict[str, object]]] = {}
    roots: list[dict[str, object]] = []
    for node in nodes:
        parent_id = node["parent_id"]
        if parent_id is not None and parent_id in visible_ids:
            children.setdefault(parent_id, []).append(node)
        else:
            roots.append(node)

    def print_node(node: dict[str, object], depth: int) -> None:
        qualifiers = [node["kind"]]
        if node["kind"] == "leaf":
            qualifiers.append(node["effective_status"])
        else:
            qualifiers.append(f"children={node['child_count']}")
            progress = node["subtree_leaf_status_counts"]
            parts = [f"{status}={progress[status]}" for status in progress if progress[status]]
            qualifiers.append("leaves: " + (", ".join(parts) if parts else "none"))
        if node["archived"]:
            qualifiers.append("archived")
        if node["dormant"]:
            qualifiers.append("dormant")
        claim = node["active_claim"]
        if claim is not None:
            qualifiers.append(f"claimed by {claim['actor']} until {claim['expires_at']}")
        indent = "  " * depth
        print(f"{indent}- [{'; '.join(qualifiers)}] {node['title']} ({node['id']})")
        if show_activity:
            activity = node["last_activity_at"]
            print(f"{indent}  last activity: {activity if activity is not None else 'none'}")
        for child in children.get(node["id"], []):
            print_node(child, depth + 1)

    for root in roots:
        print_node(root, root["depth"])
    if payload["truncated"]:
        print(f"Truncated: {', '.join(payload['truncated_reasons'])}")
    if payload["next_cursor"] is not None:
        print(f"More results available; next cursor: {payload['next_cursor']}")
        print(
            "To continue: repeat the same filters and options, "
            "passing the cursor above as --cursor."
        )


def _print_search(payload: dict[str, object]) -> None:
    print(f"task-tree search {__version__}")
    print(f"Query: {payload['query']}")
    filters = []
    if payload["types"] != ["node", "document", "output", "sediment"]:
        filters.append("types=" + ",".join(payload["types"]))
    if payload["branch_id"] is not None:
        filters.append(f"branch_id={payload['branch_id']}")
    if payload["include_archived"]:
        filters.append("include_archived=true")
    if filters:
        print("Filters: " + "; ".join(filters))
    items = payload["items"]
    print(
        f"Results: {len(items)} shown, {payload['total_matches']} matched "
        f"(limit {payload['limit']})"
    )
    for item in items:
        item_type = item["type"]
        if item_type == "node":
            qualifiers = [item_type, item["node_kind"]]
        elif item_type == "document":
            qualifiers = [item_type, item["role"]]
        elif item_type == "output":
            qualifiers = [item_type, item["output_kind"]]
        else:
            qualifiers = [item_type]
        if item["archived"]:
            qualifiers.append("archived")
        label = item["title"]
        if label is None:
            print(f"- [{'; '.join(qualifiers)}] {item['id']}")
        else:
            print(f"- [{'; '.join(qualifiers)}] {label} ({item['id']})")
        if item_type == "document":
            print(
                f"  node: {item['node_title']} ({item['node_id']}); "
                f"revision {item['revision_no']} ({item['revision_id']})"
            )
        elif item_type == "output":
            print(f"  node: {item['node_title']} ({item['node_id']})")
        elif item_type == "sediment":
            print(
                f"  node: {item['node_title']} ({item['node_id']}); "
                f"source node: {item['source_node_id']}"
            )
        print(f"  {item['snippet']}")
    if payload["truncated"]:
        print(f"More results available; next cursor: {payload['next_cursor']}")
        print(
            "To continue: repeat the same query, filters and options, "
            "passing the cursor above as --cursor."
        )


def _print_indented_block(text: str, indent: str = "  ") -> None:
    for line in text.splitlines() or [""]:
        print(f"{indent}{line}")


def _print_show_section_tail(
    section: dict[str, object], section_name: str, cursor_flag: str
) -> None:
    if section["truncated"]:
        print(f"  More available; next cursor: {section['next_cursor']}")
        print(
            f"  To continue the {section_name} section: repeat the other options "
            f"and pass the cursor above as --{cursor_flag}."
        )


def _print_show(payload: dict[str, object], *, show_updated: bool = False) -> None:
    node = payload["node"]
    print(f"task-tree show {__version__}")
    print(f"Workspace: {payload['workspace']}")
    qualifiers = [node["kind"]]
    if node["effective_status"] is not None:
        qualifiers.append(node["effective_status"])
    if node["archived_at"] is not None:
        qualifiers.append("archived")
    print(f"Node: [{'; '.join(qualifiers)}] {node['title']}")
    print(f"ID: {node['id']}")
    print(f"Parent: {node['parent_id'] if node['parent_id'] is not None else '(trunk)'}")
    ancestors = payload["ancestors"]
    if ancestors:
        trail = " > ".join(
            f"[{'; '.join([item['kind'], 'archived'] if item['archived_at'] is not None else [item['kind']])}] "
            f"{item['title']} ({item['id']})"
            for item in ancestors
        )
        print(f"Ancestors: {trail}")
        for item in ancestors:
            document = item.get("summary_document")
            if document is None:
                continue
            qualifiers = (
                [item["kind"], "archived"] if item["archived_at"] is not None else [item["kind"]]
            )
            print(
                f"Ancestor summary: [{'; '.join(qualifiers)}] {item['title']} ({item['id']}) -> "
                f"{document['title']} ({document['id']}), revision {document['current_revision']}"
            )
    else:
        print("Ancestors: (none)")
    print(f"Revision: {node['revision']}")
    if show_updated:
        print(f"Updated at: {node['updated_at']}")
    if node["archived_at"] is not None:
        print(f"Archived at: {node['archived_at']}")
    if payload["closed_at"] is not None:
        print(f"Closed at: {payload['closed_at']}")
    claim = payload["active_claim"]
    if claim is None:
        print("Active claim: none")
    else:
        print(f"Active claim: {claim['actor']} until {claim['expires_at']}")
    for label, key in (
        ("Brief", "brief"),
        ("Done criteria", "done_criteria"),
        ("Blocked reason", "blocked_reason"),
    ):
        if node[key]:
            print(f"{label}:")
            _print_indented_block(node[key])
    source = node["source"]
    if source is not None:
        anchor = source["anchor"] if source["anchor"] is not None else "-"
        print(
            f"Source: document {source['document_id']}, revision {source['revision_no']}, "
            f"anchor {anchor}"
        )
    update = payload["source_update"]
    if update is not None:
        state = "stale" if update["stale"] else "current"
        print(
            f"Source update: {state}; anchored revision {update['anchored_revision']}, "
            f"latest revision {update['latest_revision']} ({update['latest_title']})"
        )

    children = payload["children"]["items"]
    print(f"Children: {len(children)} shown")
    for child in children:
        child_qualifiers = [child["kind"]]
        if child["effective_status"] is not None:
            child_qualifiers.append(child["effective_status"])
        if child["archived_at"] is not None:
            child_qualifiers.append("archived")
        print(f"- [{'; '.join(child_qualifiers)}] {child['title']} ({child['id']})")
    _print_show_section_tail(payload["children"], "children", "children-cursor")

    documents = payload["documents"]["items"]
    print(f"Documents: {len(documents)} shown")
    for document in documents:
        print(
            f"- [{document['role']}] {document['title']} ({document['id']}), "
            f"revision {document['current_revision']}"
        )
        print(f"  sha256: {document['content_sha256']}")
        print(f"  created by {document['created_by']} at {document['created_at']}")
    _print_show_section_tail(payload["documents"], "documents", "docs-cursor")

    outputs = payload["outputs"]["items"]
    print(f"Outputs: {len(outputs)} shown")
    for output in outputs:
        print(f"- [{output['kind']}] {output['title']} ({output['id']})")
        print(f"  by {output['created_by']} at {output['created_at']}")
        if output["summary"]:
            _print_indented_block(output["summary"])
        if output["ref"]:
            print(f"  ref: {output['ref']}")
    _print_show_section_tail(payload["outputs"], "outputs", "outputs-cursor")

    sediments = payload["sediments"]["items"]
    print(f"Sediments: {len(sediments)} shown")
    for sediment in sediments:
        print(f"- {sediment['id']}, by {sediment['created_by']} at {sediment['created_at']}")
        if sediment["summary"]:
            _print_indented_block(sediment["summary"])
        print(f"  source node: {sediment['source_node_id']}")
        if sediment["source_output_id"] is not None:
            print(f"  source output: {sediment['source_output_id']}")
        if sediment["source_doc_revision_id"] is not None:
            print(f"  source doc revision: {sediment['source_doc_revision_id']}")
    _print_show_section_tail(payload["sediments"], "sediments", "sediments-cursor")


def _print_doc(payload: dict[str, object]) -> None:
    document = payload["document"]
    revision = payload["revision"]
    latest = payload["latest_revision"]
    state = "latest" if payload["is_latest"] else "not latest"
    print(f"task-tree {payload['command']} {__version__}")
    print(f"Workspace: {payload['workspace']}")
    print(f"Document: {document['id']}")
    print(f"Node: {document['node_id']}")
    print(f"Role: {document['role']}")
    print(f"Recorded by {document['created_by']} at {document['created_at']}")
    print(f"Revision: {revision['revision_no']} of {latest} ({state})")
    print(f"Revision ID: {revision['id']}")
    print(f"Title: {revision['title']}")
    print(f"Created by {revision['created_by']} at {revision['created_at']}")
    print(f"Content SHA-256: {revision['content_sha256']}")
    if revision["note"]:
        print("Note:")
        _print_indented_block(revision["note"])
    print("Content:")
    print(revision["content"])


def _print_revisions(payload: dict[str, object]) -> None:
    document = payload["document"]
    revisions = payload["revisions"]
    print(f"task-tree revisions {__version__}")
    print(f"Workspace: {payload['workspace']}")
    print(f"Document: {document['id']}")
    print(f"Node: {document['node_id']}")
    print(f"Role: {document['role']}")
    print(f"Recorded by {document['created_by']} at {document['created_at']}")
    print(f"Latest revision: {payload['latest_revision']}")
    order = payload["order"]
    direction = "oldest first" if order == "asc" else "newest first"
    print(f"Revisions: {len(revisions)} shown ({direction}, metadata only)")
    for revision in revisions:
        print(f"- r{revision['revision_no']}: {revision['title']}")
        print(f"  Revision ID: {revision['id']}")
        print(f"  By {revision['created_by']} at {revision['created_at']}")
        print(f"  Content SHA-256: {revision['content_sha256']}")
        if revision["note"]:
            print("  Note:")
            _print_indented_block(revision["note"], indent="    ")
    if payload["next_before"] is not None:
        print(f"Next page: --before {payload['next_before']} (reuse the other options)")
    if payload["next_after"] is not None:
        print(
            f"Next page: --after {payload['next_after']} --order asc "
            "(reuse the other options and bounds)"
        )


def _print_diff(payload: dict[str, object]) -> None:
    document = payload["document"]
    before = payload["from_revision"]
    after = payload["to_revision"]
    print(f"task-tree diff {__version__}")
    print(f"Workspace: {payload['workspace']}")
    print(f"Document: {document['id']}")
    print(f"Latest revision: {payload['latest_revision']}")
    print(
        f"Comparing: r{before['revision_no']} ({before['id']}) -> "
        f"r{after['revision_no']} ({after['id']})"
    )
    print(f"Changed: {'yes' if payload['changed'] else 'no (logical content lines)'}")
    print(
        f"Context: {payload['context_lines']}; diff lines: "
        f"{payload['returned_lines']} shown of {payload['total_lines']} "
        f"(limit {payload['max_lines']})"
    )
    if payload["truncated"]:
        print(f"Truncated: {payload['omitted_lines']} diff lines omitted")
    if payload["diff"]:
        print(payload["diff"])


def _print_excerpt(payload: dict[str, object]) -> None:
    document = payload["document"]
    revision = payload["revision"]
    latest = payload["latest_revision"]
    state = "latest" if payload["is_latest"] else "not latest"
    print(f"task-tree excerpt {__version__}")
    print(f"Workspace: {payload['workspace']}")
    print(f"Document: {document['id']}")
    print(f"Latest revision: {latest}")
    print(f"Revision: {revision['revision_no']} of {latest} ({state})")
    print(f"Revision ID: {revision['id']}")
    print(f"Title: {revision['title']}")
    print(f"Content SHA-256: {revision['content_sha256']}")
    if payload["returned_lines"]:
        print(
            f"Lines: {payload['start_line']}-{payload['end_line']} shown of "
            f"{payload['total_lines']} (limit {payload['max_lines']}; "
            f"{payload['omitted_lines']} not in this window)"
        )
    else:
        print(f"Lines: none (document has {payload['total_lines']} logical lines)")
    if payload["has_more"]:
        print(f"Next window: --start-line {payload['next_start_line']}")
    print("Content:")
    print(payload["content"])


def _print_find(payload: dict[str, object]) -> None:
    document = payload["document"]
    revision = payload["revision"]
    latest = payload["latest_revision"]
    state = "latest" if payload["is_latest"] else "not latest"
    print(f"task-tree find {__version__}")
    print(f"Workspace: {payload['workspace']}")
    print(f"Document: {document['id']}")
    print(f"Latest revision: {latest}")
    print(f"Revision: {revision['revision_no']} of {latest} ({state})")
    print(f"Revision ID: {revision['id']}")
    print(f"Title: {revision['title']}")
    print(f"Content SHA-256: {revision['content_sha256']}")
    print(f"Query: {payload['query']}")
    if payload["returned_matches"]:
        print(
            f"Matches: {payload['returned_matches']} shown of {payload['total_matches']} "
            f"from line {payload['start_line']} (limit {payload['limit']}; "
            f"{payload['omitted_matches']} omitted)"
        )
        if payload["context_lines"]:
            unit = "line" if payload["context_lines"] == 1 else "lines"
            print(
                f"Context preview: {payload['context_lines']} {unit} before and after each "
                "shown match (normalized snippets; may repeat)"
            )
        for match in payload["matches"]:
            for context in match["context_before"]:
                print(f"    {context['line_no']} (before): {context['snippet']}")
            print(f"  {match['line_no']}: {match['snippet']}")
            for context in match["context_after"]:
                print(f"    {context['line_no']} (after): {context['snippet']}")
    elif payload["total_matches"]:
        print(
            f"Matches: none returned from line {payload['start_line']} "
            f"(limit {payload['limit']}; {payload['total_matches']} await a later start line)"
        )
    else:
        print(
            f"Matches: none (zero matching lines from line {payload['start_line']} onward; "
            f"document has {payload['total_lines']} logical lines)"
        )
    if payload["has_more"]:
        print(
            f"Next page: --start-line {payload['next_start_line']} "
            f"--revision {revision['revision_no']} (same query and filters)"
        )


def _print_outline(payload: dict[str, object]) -> None:
    document = payload["document"]
    revision = payload["revision"]
    latest = payload["latest_revision"]
    state = "latest" if payload["is_latest"] else "not latest"
    print(f"task-tree outline {__version__}")
    print(f"Workspace: {payload['workspace']}")
    print(f"Document: {document['id']}")
    print(f"Latest revision: {latest}")
    print(f"Revision: {revision['revision_no']} of {latest} ({state})")
    print(f"Revision ID: {revision['id']}")
    print(f"Title: {revision['title']}")
    print(f"Content SHA-256: {revision['content_sha256']}")
    level_filter = (payload["min_level"], payload["max_level"]) != (1, 6)
    if level_filter:
        print(f"Levels: H{payload['min_level']}-H{payload['max_level']}")
    if payload["returned_headings"]:
        print(
            f"Headings: {payload['returned_headings']} shown of {payload['total_headings']} "
            f"from line {payload['start_line']} (limit {payload['limit']}; "
            f"{payload['omitted_headings']} omitted)"
        )
        for heading in payload["headings"]:
            title = heading["title"] or "(untitled)"
            parent = heading["parent_line_no"]
            parent_text = "none" if parent is None else str(parent)
            print(
                f"  {heading['line_no']} [H{heading['level']}] {title} "
                f"(parent {parent_text}; lines {heading['line_no']}-{heading['section_end_line']})"
            )
    elif payload["total_headings"]:
        print(
            f"Headings: none returned from line {payload['start_line']} "
            f"(limit {payload['limit']}; {payload['total_headings']} await a later start line)"
        )
    else:
        print(
            "Headings: none (zero matching headings "
            f"from line {payload['start_line']} onward; "
            f"document has {payload['total_lines']} logical lines)"
        )
    if payload["has_more"]:
        level_args = (
            f" --min-level {payload['min_level']} --max-level {payload['max_level']}"
            if level_filter
            else ""
        )
        print(
            f"Next page: --start-line {payload['next_start_line']} "
            f"--revision {revision['revision_no']}{level_args} (same filters)"
        )


def _print_output(payload: dict[str, object]) -> None:
    output = payload["output"]
    print(f"task-tree output {__version__}")
    print(f"Workspace: {payload['workspace']}")
    print(f"Output: {output['id']}")
    print(f"Node: {output['node_id']}")
    print(f"Kind: {output['kind']}")
    print(f"Title: {output['title']}")
    print(f"Recorded by {output['created_by']} at {output['created_at']}")
    print(f"Ref: {output['ref'] if output['ref'] is not None else '(none)'}")
    if output["summary"]:
        print("Summary:")
        _print_indented_block(output["summary"])
    else:
        print("Summary: (empty)")


def _print_sediment(payload: dict[str, object]) -> None:
    sediment = payload["sediment"]
    print(f"task-tree sediment {__version__}")
    print(f"Workspace: {payload['workspace']}")
    print(f"Sediment: {sediment['id']}")
    print(f"Target: {sediment['target_node_id']}")
    print(f"Source: {sediment['source_node_id']}")
    print(f"Source output: {sediment['source_output_id'] or '(none)'}")
    print(f"Source doc revision: {sediment['source_doc_revision_id'] or '(none)'}")
    print(f"Recorded by {sediment['created_by']} at {sediment['created_at']}")
    print("Summary:")
    _print_indented_block(sediment["summary"])


def _print_history(payload: dict[str, object]) -> None:
    project = payload["project"]
    events = payload["events"]
    filters = payload["filters"]
    print(f"task-tree history {__version__}")
    print(f"Project: {project['name']} (schema v{payload['schema_version']})")
    selected = []
    filter_types = filters["types"]
    filter_actors = filters["actors"]
    if len(filter_types) == 1:
        selected.append(f"type={filter_types[0]}")
    elif filter_types:
        selected.append(f"types={','.join(filter_types)}")
    if len(filter_actors) == 1:
        selected.append(f"actor={filter_actors[0]}")
    elif filter_actors:
        selected.append(f"actors={','.join(filter_actors)}")
    if filters["entity_type"] is not None:
        selected.append(f"entity_type={filters['entity_type']}")
    if filters["entity_id"] is not None:
        selected.append(f"entity_id={filters['entity_id']}")
    if filters["since"] is not None:
        selected.append(f"since={filters['since']}")
    if filters["until"] is not None:
        selected.append(f"until={filters['until']}")
    if filters["after_seq"] is not None:
        selected.append(f"after_seq={filters['after_seq']}")
    if filters["before_seq"] is not None:
        selected.append(f"before_seq={filters['before_seq']}")
    if selected:
        print("Filters: " + ", ".join(selected))
    order = payload["order"]
    direction = "oldest first" if order == "asc" else "newest first"
    print(f"Events: {len(events)} shown ({direction}, metadata only, payloads omitted)")
    for event in events:
        print(f"- #{event['seq']} {event['created_at']} {event['type']} by {event['actor']}")
        entity_id = event["entity_id"] if event["entity_id"] is not None else "(unavailable)"
        print(f"  {event['entity_type']} {entity_id}")
    if payload["next_before"] is not None:
        print(f"Next page: --before {payload['next_before']} (reuse the other filters and bounds)")
    if payload["next_after"] is not None:
        print(
            f"Next page: --after {payload['next_after']} --order asc "
            "(reuse the other filters and bounds)"
        )


def _write_export(output: str, text: str) -> None:
    """Write an export atomically, leaving no partial file when the write fails."""

    target = Path(output)
    temporary: str | None = None
    try:
        descriptor, temporary = tempfile.mkstemp(
            prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent)
        )
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        os.replace(temporary, target)
        temporary = None
    except OSError as exc:
        raise TaskTreeError(
            ErrorCode.STORAGE_ERROR,
            "The export could not be written to the requested output path.",
            details={"output": str(target)},
        ) from exc
    finally:
        if temporary is not None:
            with contextlib.suppress(OSError):
                os.unlink(temporary)


def _read_snapshot(source: str) -> object:
    try:
        raw = sys.stdin.read() if source == "-" else Path(source).read_bytes().decode("utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise TaskTreeError(
            ErrorCode.SNAPSHOT_INVALID,
            "The snapshot file could not be read as UTF-8 text.",
        ) from exc
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise TaskTreeError(
            ErrorCode.SNAPSHOT_INVALID,
            "The snapshot file is not valid JSON.",
        ) from exc


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "version":
        print(__version__)
        return 0
    if args.command == "doctor":
        configured = _workspace_from_argument(args.path)
        report = diagnose_workspace(configured)
        if args.json:
            print(
                json.dumps(
                    {"command": "doctor", "version": __version__, **report},
                    ensure_ascii=False,
                )
            )
        else:
            _print_doctor({"command": "doctor", "version": __version__, **report})
        return 0 if report["ok"] else 1
    if args.command == "leaves":
        configured = _workspace_from_argument(args.path)
        status = statuses = None
        if args.status:
            if len(args.status) == 1:
                status = args.status[0]
            else:
                statuses = args.status
        try:
            db_path = workspace_db_path(Path(configured))
            if not db_path.is_file():
                raise TaskTreeError(
                    ErrorCode.NOT_FOUND,
                    "No task-tree workspace was found at the requested path.",
                    details={"workspace": str(Path(configured))},
                )
            with TaskTree.open(db_path, actor=_default_actor()) as tree:
                result = tree.leaf_list(
                    status=status,
                    statuses=statuses,
                    claimed_by=args.claimed_by,
                    claimed=args.claimed,
                    unclaimed=args.unclaimed,
                    claimable=args.claimable,
                    branch_id=args.branch_id,
                    title_contains=args.title_contains,
                    parent_title_contains=args.parent_title_contains,
                    created_since=args.created_since,
                    created_before=args.created_before,
                    updated_since=args.updated_since,
                    updated_before=args.updated_before,
                    closed_since=args.closed_since,
                    closed_before=args.closed_before,
                    lease_expires_before=args.lease_expires_before,
                    limit=args.limit,
                    cursor=args.cursor,
                    include_archived=args.include_archived,
                    sort=args.sort,
                    include_details=args.include_details,
                    include_ancestor_path=args.include_ancestor_path,
                )
        except TaskTreeError as exc:
            _report_error(exc, json_mode=args.json)
            return 1
        payload = {
            "command": "leaves",
            "version": __version__,
            "workspace": str(Path(configured).expanduser().resolve()),
            **result,
        }
        if args.json:
            print(json.dumps(payload, ensure_ascii=False))
        else:
            _print_leaves(payload)
        return 0
    if args.command == "overview":
        configured = _workspace_from_argument(args.path)
        try:
            db_path = workspace_db_path(Path(configured))
            if not db_path.is_file():
                raise TaskTreeError(
                    ErrorCode.NOT_FOUND,
                    "No task-tree workspace was found at the requested path.",
                    details={"workspace": str(Path(configured))},
                )
            with TaskTree.open(db_path, actor=_default_actor()) as tree:
                result = tree.tree_overview(
                    branch_id=args.branch_id,
                    max_depth=args.max_depth,
                    limit=args.limit,
                    cursor=args.cursor,
                    include_archived=args.include_archived,
                    dormant_after_days=args.dormant_after_days,
                    sort=args.sort,
                    leaf_statuses=args.leaf_statuses,
                )
        except TaskTreeError as exc:
            _report_error(exc, json_mode=args.json)
            return 1
        payload = {
            "command": "overview",
            "version": __version__,
            "workspace": str(Path(configured).expanduser().resolve()),
            **result,
        }
        if args.json:
            print(json.dumps(payload, ensure_ascii=False))
        else:
            _print_overview(payload, show_activity=args.show_activity)
        return 0
    if args.command == "search":
        configured = _workspace_from_argument(args.path)
        try:
            db_path = workspace_db_path(Path(configured))
            if not db_path.is_file():
                raise TaskTreeError(
                    ErrorCode.NOT_FOUND,
                    "No task-tree workspace was found at the requested path.",
                    details={"workspace": str(Path(configured))},
                )
            with TaskTree.open(db_path, actor=_default_actor()) as tree:
                result = tree.search(
                    args.query,
                    limit=args.limit,
                    cursor=args.cursor,
                    include_archived=args.include_archived,
                    types=args.types,
                    branch_id=args.branch_id,
                )
        except TaskTreeError as exc:
            _report_error(exc, json_mode=args.json)
            return 1
        payload = {
            "command": "search",
            "version": __version__,
            "workspace": str(Path(configured).expanduser().resolve()),
            **result,
        }
        if args.json:
            print(json.dumps(payload, ensure_ascii=False))
        else:
            _print_search(payload)
        return 0
    if args.command == "doc":
        configured = _workspace_from_argument(args.path)
        try:
            db_path = workspace_db_path(Path(configured))
            if not db_path.is_file():
                raise TaskTreeError(
                    ErrorCode.NOT_FOUND,
                    "No task-tree workspace was found at the requested path.",
                    details={"workspace": str(Path(configured))},
                )
            with TaskTree.open(db_path, actor=_default_actor()) as tree:
                result = tree.doc_get(
                    args.document_id,
                    revision_no=args.revision_no,
                    include_archived=args.include_archived,
                )
        except TaskTreeError as exc:
            _report_error(exc, json_mode=args.json)
            return 1
        payload = {
            "command": "doc",
            "version": __version__,
            "workspace": str(Path(configured).expanduser().resolve()),
            **result,
        }
        if args.json:
            print(json.dumps(payload, ensure_ascii=False))
        else:
            _print_doc(payload)
        return 0
    if args.command == "revision":
        configured = _workspace_from_argument(args.path)
        try:
            db_path = workspace_db_path(Path(configured))
            if not db_path.is_file():
                raise TaskTreeError(
                    ErrorCode.NOT_FOUND,
                    "No task-tree workspace was found at the requested path.",
                    details={"workspace": str(Path(configured))},
                )
            with TaskTree.open(db_path, actor=_default_actor()) as tree:
                result = tree.doc_get(
                    revision_id=args.revision_id,
                    include_archived=args.include_archived,
                )
        except TaskTreeError as exc:
            _report_error(exc, json_mode=args.json)
            return 1
        payload = {
            "command": "revision",
            "version": __version__,
            "workspace": str(Path(configured).expanduser().resolve()),
            **result,
        }
        if args.json:
            print(json.dumps(payload, ensure_ascii=False))
        else:
            _print_doc(payload)
        return 0
    if args.command == "diff":
        configured = _workspace_from_argument(args.path)
        try:
            db_path = workspace_db_path(Path(configured))
            if not db_path.is_file():
                raise TaskTreeError(
                    ErrorCode.NOT_FOUND,
                    "No task-tree workspace was found at the requested path.",
                    details={"workspace": str(Path(configured))},
                )
            with TaskTree.open(db_path, actor=_default_actor()) as tree:
                result = tree.doc_diff(
                    args.document_id,
                    from_revision=args.from_revision,
                    to_revision=args.to_revision,
                    context_lines=args.context_lines,
                    max_lines=args.max_lines,
                    include_archived=args.include_archived,
                )
        except TaskTreeError as exc:
            _report_error(exc, json_mode=args.json)
            return 1
        payload = {
            "command": "diff",
            "version": __version__,
            "workspace": str(Path(configured).expanduser().resolve()),
            **result,
        }
        if args.json:
            print(json.dumps(payload, ensure_ascii=False))
        else:
            _print_diff(payload)
        return 0
    if args.command == "excerpt":
        configured = _workspace_from_argument(args.path)
        try:
            db_path = workspace_db_path(Path(configured))
            if not db_path.is_file():
                raise TaskTreeError(
                    ErrorCode.NOT_FOUND,
                    "No task-tree workspace was found at the requested path.",
                    details={"workspace": str(Path(configured))},
                )
            with TaskTree.open(db_path, actor=_default_actor()) as tree:
                result = tree.doc_excerpt(
                    args.document_id,
                    revision_no=args.revision_no,
                    start_line=args.start_line,
                    max_lines=args.max_lines,
                    include_archived=args.include_archived,
                )
        except TaskTreeError as exc:
            _report_error(exc, json_mode=args.json)
            return 1
        payload = {
            "command": "excerpt",
            "version": __version__,
            "workspace": str(Path(configured).expanduser().resolve()),
            **result,
        }
        if args.json:
            print(json.dumps(payload, ensure_ascii=False))
        else:
            _print_excerpt(payload)
        return 0
    if args.command == "find":
        configured = _workspace_from_argument(args.path)
        try:
            db_path = workspace_db_path(Path(configured))
            if not db_path.is_file():
                raise TaskTreeError(
                    ErrorCode.NOT_FOUND,
                    "No task-tree workspace was found at the requested path.",
                    details={"workspace": str(Path(configured))},
                )
            with TaskTree.open(db_path, actor=_default_actor()) as tree:
                result = tree.doc_find(
                    args.document_id,
                    args.query,
                    revision_no=args.revision_no,
                    start_line=args.start_line,
                    limit=args.limit,
                    context_lines=args.context_lines,
                    include_archived=args.include_archived,
                )
        except TaskTreeError as exc:
            _report_error(exc, json_mode=args.json)
            return 1
        payload = {
            "command": "find",
            "version": __version__,
            "workspace": str(Path(configured).expanduser().resolve()),
            **result,
        }
        if args.json:
            print(json.dumps(payload, ensure_ascii=False))
        else:
            _print_find(payload)
        return 0
    if args.command == "outline":
        configured = _workspace_from_argument(args.path)
        try:
            db_path = workspace_db_path(Path(configured))
            if not db_path.is_file():
                raise TaskTreeError(
                    ErrorCode.NOT_FOUND,
                    "No task-tree workspace was found at the requested path.",
                    details={"workspace": str(Path(configured))},
                )
            with TaskTree.open(db_path, actor=_default_actor()) as tree:
                result = tree.doc_outline(
                    args.document_id,
                    revision_no=args.revision_no,
                    start_line=args.start_line,
                    limit=args.limit,
                    min_level=args.min_level,
                    max_level=args.max_level,
                    include_archived=args.include_archived,
                )
        except TaskTreeError as exc:
            _report_error(exc, json_mode=args.json)
            return 1
        payload = {
            "command": "outline",
            "version": __version__,
            "workspace": str(Path(configured).expanduser().resolve()),
            **result,
        }
        if args.json:
            print(json.dumps(payload, ensure_ascii=False))
        else:
            _print_outline(payload)
        return 0
    if args.command == "output":
        configured = _workspace_from_argument(args.path)
        try:
            db_path = workspace_db_path(Path(configured))
            if not db_path.is_file():
                raise TaskTreeError(
                    ErrorCode.NOT_FOUND,
                    "No task-tree workspace was found at the requested path.",
                    details={"workspace": str(Path(configured))},
                )
            with TaskTree.open(db_path, actor=_default_actor()) as tree:
                result = tree.output_get(
                    args.output_id,
                    include_archived=args.include_archived,
                )
        except TaskTreeError as exc:
            _report_error(exc, json_mode=args.json)
            return 1
        payload = {
            "command": "output",
            "version": __version__,
            "workspace": str(Path(configured).expanduser().resolve()),
            **result,
        }
        if args.json:
            print(json.dumps(payload, ensure_ascii=False))
        else:
            _print_output(payload)
        return 0
    if args.command == "sediment":
        configured = _workspace_from_argument(args.path)
        try:
            db_path = workspace_db_path(Path(configured))
            if not db_path.is_file():
                raise TaskTreeError(
                    ErrorCode.NOT_FOUND,
                    "No task-tree workspace was found at the requested path.",
                    details={"workspace": str(Path(configured))},
                )
            with TaskTree.open(db_path, actor=_default_actor()) as tree:
                result = tree.sediment_get(
                    args.sediment_id,
                    include_archived=args.include_archived,
                )
        except TaskTreeError as exc:
            _report_error(exc, json_mode=args.json)
            return 1
        payload = {
            "command": "sediment",
            "version": __version__,
            "workspace": str(Path(configured).expanduser().resolve()),
            **result,
        }
        if args.json:
            print(json.dumps(payload, ensure_ascii=False))
        else:
            _print_sediment(payload)
        return 0
    if args.command == "revisions":
        configured = _workspace_from_argument(args.path)
        try:
            db_path = workspace_db_path(Path(configured))
            if not db_path.is_file():
                raise TaskTreeError(
                    ErrorCode.NOT_FOUND,
                    "No task-tree workspace was found at the requested path.",
                    details={"workspace": str(Path(configured))},
                )
            with TaskTree.open(db_path, actor=_default_actor()) as tree:
                result = tree.doc_revisions(
                    args.document_id,
                    limit=args.limit,
                    before=args.before,
                    after=args.after,
                    order=args.order,
                    include_archived=args.include_archived,
                )
        except TaskTreeError as exc:
            _report_error(exc, json_mode=args.json)
            return 1
        payload = {
            "command": "revisions",
            "version": __version__,
            "workspace": str(Path(configured).expanduser().resolve()),
            **result,
        }
        if args.json:
            print(json.dumps(payload, ensure_ascii=False))
        else:
            _print_revisions(payload)
        return 0
    if args.command == "history":
        configured = _workspace_from_argument(args.path)
        event_type = event_types = actor = actors = None
        if args.event_type:
            if len(args.event_type) == 1:
                event_type = args.event_type[0]
            else:
                event_types = args.event_type
        if args.actor:
            if len(args.actor) == 1:
                actor = args.actor[0]
            else:
                actors = args.actor
        try:
            db_path = workspace_db_path(Path(configured))
            if not db_path.is_file():
                raise TaskTreeError(
                    ErrorCode.NOT_FOUND,
                    "No task-tree workspace was found at the requested path.",
                    details={"workspace": str(Path(configured))},
                )
            with TaskTree.open(db_path, actor=_default_actor()) as tree:
                result = tree.event_list(
                    limit=args.limit,
                    before_seq=args.before_seq,
                    after_seq=args.after_seq,
                    event_type=event_type,
                    actor=actor,
                    event_types=event_types,
                    actors=actors,
                    entity_type=args.entity_type,
                    entity_id=args.entity_id,
                    since=args.since,
                    until=args.until,
                    order=args.order,
                )
        except TaskTreeError as exc:
            _report_error(exc, json_mode=args.json)
            return 1
        payload = {
            "command": "history",
            "version": __version__,
            "workspace": str(Path(configured).expanduser().resolve()),
            **result,
        }
        if args.json:
            print(json.dumps(payload, ensure_ascii=False))
        else:
            _print_history(payload)
        return 0
    if args.command == "show":
        configured = _workspace_from_argument(args.path)
        try:
            db_path = workspace_db_path(Path(configured))
            if not db_path.is_file():
                raise TaskTreeError(
                    ErrorCode.NOT_FOUND,
                    "No task-tree workspace was found at the requested path.",
                    details={"workspace": str(Path(configured))},
                )
            with TaskTree.open(db_path, actor=_default_actor()) as tree:
                result = tree.node_get(
                    args.node_id,
                    children_limit=args.children_limit,
                    children_cursor=args.children_cursor,
                    docs_limit=args.docs_limit,
                    docs_cursor=args.docs_cursor,
                    outputs_limit=args.outputs_limit,
                    outputs_cursor=args.outputs_cursor,
                    sediments_limit=args.sediments_limit,
                    sediments_cursor=args.sediments_cursor,
                    include_archived=args.include_archived,
                )
        except TaskTreeError as exc:
            _report_error(exc, json_mode=args.json)
            return 1
        payload = {
            "command": "show",
            "version": __version__,
            "workspace": str(Path(configured).expanduser().resolve()),
            **result,
        }
        if args.json:
            print(json.dumps(payload, ensure_ascii=False))
        else:
            _print_show(payload, show_updated=args.show_updated)
        return 0
    if args.command == "mcp":
        from .mcp_server import run_server

        try:
            run_server(workspace=args.workspace, actor=args.actor)
        except ValueError as exc:
            print(f"error [INVALID_ARGUMENT]: {exc}", file=sys.stderr)
            return 2
        except KeyboardInterrupt:
            return 130
        return 0
    if args.command == "init":
        actor = args.actor if args.actor is not None else _default_actor()
        try:
            result = TaskTree.initialize(
                args.path,
                actor=actor,
                project_name=args.project_name,
            )
        except TaskTreeError as exc:
            _report_error(exc, json_mode=args.json)
            return 1
        if args.json:
            print(json.dumps({"ok": True, **result}, ensure_ascii=False))
        else:
            project = result["project"]
            location = Path(args.path).resolve() / ".task-tree" / "tree.db"
            if result["already_initialized"]:
                print(
                    f"Task tree '{project['name']}' is already initialized at {location}; nothing changed."
                )
            else:
                print(f"Initialized task tree '{project['name']}' at {location}.")
            print(f"Trunk: {project['root_node_id']}")
        return 0
    if args.command == "export":
        actor = _default_actor()
        try:
            db_path = workspace_db_path(Path(args.path))
            if not db_path.is_file():
                raise TaskTreeError(
                    ErrorCode.NOT_FOUND,
                    "No task-tree workspace was found at the requested path.",
                    details={"workspace": str(Path(args.path))},
                )
            with TaskTree.open(db_path, actor=actor) as tree:
                if args.format == "markdown":
                    payload = tree.export_markdown()
                else:
                    snapshot = tree.export_snapshot()
                    payload = json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n"
            if args.output == "-":
                sys.stdout.write(payload)
            else:
                _write_export(args.output, payload)
                print(f"Exported {args.format} snapshot to {Path(args.output)}.")
        except TaskTreeError as exc:
            _report_error(exc, json_mode=False)
            return 1
        return 0
    if args.command == "import":
        actor = args.actor if args.actor is not None else _default_actor()
        try:
            snapshot = _read_snapshot(args.snapshot)
            if not isinstance(snapshot, dict):
                raise TaskTreeError(
                    ErrorCode.SNAPSHOT_INVALID,
                    "The snapshot must be a JSON object.",
                )
            result = TaskTree.import_snapshot(args.path, actor=actor, snapshot=snapshot)
        except TaskTreeError as exc:
            _report_error(exc, json_mode=args.json)
            return 1
        if args.json:
            print(json.dumps({"ok": True, **result}, ensure_ascii=False))
        else:
            project = result["project"]
            print(f"Imported task tree '{project['name']}' into {args.path}.")
            print(f"Trunk: {project['root_node_id']}")
            print(f"Snapshot digest: sha256:{result['digest']}")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":  # pragma: no cover - exercised through the console script
    raise SystemExit(main())
