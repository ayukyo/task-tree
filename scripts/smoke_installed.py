#!/usr/bin/env python3
"""Smoke-test an installed task-tree distribution through CLI and stdio MCP.

Run this from a clean environment that installed the wheel (or with a command
such as ``uvx --from ... task-tree``) so the packaging boundary is exercised,
not only the editable source checkout. Launchers with their own arguments can
use repeated ``--task-tree-arg`` options.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

EXPECTED_TOOLS = [
    "tree_overview",
    "leaf_list",
    "node_get",
    "doc_get",
    "doc_diff",
    "doc_excerpt",
    "doc_find",
    "doc_outline",
    "doc_revisions",
    "event_list",
    "output_get",
    "sediment_get",
    "branch_add",
    "leaf_add",
    "leaf_edit",
    "leaf_promote",
    "search",
    "branch_archive",
    "branch_restore",
    "leaf_block",
    "leaf_reopen",
    "doc_create",
    "doc_revise",
    "leaf_claim",
    "leaf_renew",
    "leaf_release",
    "leaf_finish",
    "output_add",
    "sediment_add",
]


class SmokeFailure(RuntimeError):
    """A release smoke check did not meet its contract."""


def _run(command: list[str], cwd: Path | None = None) -> str:
    try:
        completed = subprocess.run(
            command,
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=90,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SmokeFailure(f"could not run {command[0]!r}: {exc}") from exc
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout).strip()
        raise SmokeFailure(
            f"command failed (exit {completed.returncode}): {' '.join(command)}: {detail}"
        )
    return completed.stdout.strip()


def _clean_environment() -> dict[str, str]:
    environment = os.environ.copy()
    environment.pop("TASK_TREE_ACTOR", None)
    environment.pop("TASK_TREE_WORKSPACE", None)
    return environment


def _resolve_local_launcher_paths(command: Sequence[str]) -> list[str]:
    """Anchor existing relative launcher/--from paths before smoke changes cwd."""
    normalized = list(command)
    executable = Path(normalized[0])
    if executable.is_file():
        normalized[0] = str(executable.resolve())
    for index, value in enumerate(normalized[:-1]):
        if value == "--from":
            candidate = Path(normalized[index + 1])
            if candidate.is_file():
                normalized[index + 1] = str(candidate.resolve())
    return normalized


def _success_payload(result: Any, tool_name: str) -> dict[str, Any]:
    if result.is_error:
        raise SmokeFailure(f"{tool_name} returned an MCP error: {result.content!r}")
    payload = result.structured_content
    if not isinstance(payload, dict) or payload.get("ok") is not True:
        raise SmokeFailure(f"{tool_name} returned an unexpected envelope: {payload!r}")
    return payload


async def _mcp_smoke(
    *,
    task_tree: Sequence[str],
    workspace: Path,
    actor: str,
    timeout: float,
) -> dict[str, Any]:
    parameters = StdioServerParameters(
        command=task_tree[0],
        args=[*task_tree[1:], "mcp", "--workspace", str(workspace), "--actor", actor],
        cwd=str(workspace),
        env=_clean_environment(),
    )
    async with (
        stdio_client(parameters) as (read_stream, write_stream),
        ClientSession(
            read_stream,
            write_stream,
            read_timeout_seconds=timeout,
        ) as session,
    ):
        initialized = await session.initialize()
        if initialized.server_info.name != "task-tree":
            raise SmokeFailure(f"unexpected MCP server name: {initialized.server_info.name!r}")

        listed = await session.list_tools()
        names = [tool.name for tool in listed.tools]
        if names != EXPECTED_TOOLS:
            raise SmokeFailure(f"unexpected MCP tool surface: {names!r}")

        overview = _success_payload(
            await session.call_tool("tree_overview", {}),
            "tree_overview",
        )
        root_id = overview["data"]["project"]["root_node_id"]
        created = _success_payload(
            await session.call_tool(
                "branch_add",
                {"parent_id": root_id, "title": "Installed release smoke"},
            ),
            "branch_add",
        )
        if created["data"]["created_by"] != actor:
            raise SmokeFailure("branch_add did not attribute the write to the explicit actor")
        return {
            "tools": len(names),
            "write_probe": created["data"]["id"],
        }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--task-tree",
        default="task-tree",
        help="task-tree executable (or launcher command prefix; see --task-tree-arg)",
    )
    parser.add_argument(
        "--task-tree-arg",
        action="append",
        default=[],
        metavar="ARG",
        help="append one fixed argument before the task-tree subcommand; may be repeated",
    )
    parser.add_argument(
        "--expected-version",
        help="require --version to report exactly this version (leading v is removed)",
    )
    parser.add_argument("--actor", default="release-smoke")
    parser.add_argument("--timeout", type=float, default=20.0)
    args = parser.parse_args(argv)
    task_tree = _resolve_local_launcher_paths([args.task_tree, *args.task_tree_arg])

    try:
        version_output = _run([*task_tree, "--version"])
        parts = version_output.split()
        if len(parts) != 2 or parts[0] != "task-tree":
            raise SmokeFailure(f"unexpected --version output: {version_output!r}")
        actual_version = parts[1]
        expected_version = None
        if args.expected_version is not None:
            expected_version = args.expected_version.removeprefix("v")
            if actual_version != expected_version:
                raise SmokeFailure(
                    f"installed version {actual_version!r} does not match "
                    f"expected {expected_version!r}"
                )

        with tempfile.TemporaryDirectory(prefix="task-tree-release-smoke-") as temp_dir:
            workspace = Path(temp_dir) / "workspace"
            _run(
                [
                    *task_tree,
                    "init",
                    str(workspace),
                    "--actor",
                    args.actor,
                    "--json",
                ]
            )
            mcp_result = asyncio.run(
                asyncio.wait_for(
                    _mcp_smoke(
                        task_tree=task_tree,
                        workspace=workspace,
                        actor=args.actor,
                        timeout=args.timeout,
                    ),
                    timeout=args.timeout * 2,
                )
            )
    except (SmokeFailure, TimeoutError) as exc:
        print(f"task-tree release smoke failed: {exc}", file=sys.stderr)
        return 1

    print(
        json.dumps(
            {
                "status": "ok",
                "version": actual_version,
                **mcp_result,
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
