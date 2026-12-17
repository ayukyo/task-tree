"""Command-line entry point: workspace initialization and the stdio MCP server."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from . import __version__
from .core.service import TaskTree
from .errors import TaskTreeError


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

    sub.add_parser("version", help="Print the task-tree version.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "version":
        print(__version__)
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
            if args.json:
                print(json.dumps({"ok": False, "error": exc.to_dict()}, ensure_ascii=False))
            else:
                print(f"error [{exc.code}]: {exc.message}", file=sys.stderr)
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
    parser.print_help()
    return 2


if __name__ == "__main__":  # pragma: no cover - exercised through the console script
    raise SystemExit(main())
