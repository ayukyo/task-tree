# task-tree

**English** | [简体中文](README.zh-CN.md)

> **A living project knowledge and task tree for humans and AI agents.**
> Keep the project's context, ongoing work, and reusable findings in one local tree that every new session can read.

[![CI](https://github.com/ayukyo/task-tree/actions/workflows/ci.yml/badge.svg)](https://github.com/ayukyo/task-tree/actions/workflows/ci.yml)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

## What is task-tree?

Project context is usually scattered across chats, meeting notes, issues, and separate AI-agent sessions. Tickets get closed and branches get merged, but the project keeps going. **task-tree gives the project itself a persistent home.**

Use a **trunk** for shared background and decisions, **branches** for long-lived areas of work, and **leaves** for concrete tasks that can be claimed and finished. Reusable results from a leaf become **sediments** on a branch or the trunk, so the next person or agent starts with the knowledge instead of rediscovering it.

```text
Trunk       Shared context: goals, terms, conventions, and agreed decisions
└── Branch  A lasting topic or area of responsibility; can grow more branches
    ├── Leaf    A bounded task: open / in progress / blocked / done / dropped
    └── Sediment  Reusable result recorded back on a branch or the trunk
```

A task-tree **branch is not a Git branch**, and sediment is not a code merge. task-tree does not require or inspect Git repositories. A project can sit over several Git repositories and simply reference their links and artifacts.

### Why it works well with AI agents

- **Local first:** one SQLite database per project workspace; no daemon, account, or cloud service is required.
- **Built for collaboration:** agents claim individual leaves, not the whole tree. Two sessions can work on different leaves at the same time.
- **Safe handoff:** claims have leases. If a session stops, another can take over a leaf after the lease expires; the old session's credentials can no longer write.
- **Host-neutral:** the knowledge and workflow are exposed through an **MCP stdio server** plus a standalone **SKILL**. The project does not depend on ICODE or a particular ticket system.

> **Trust boundary:** this version is for trusted collaborators sharing a workspace on one machine. Actor names are labels, not authentication; claims and fencing tokens coordinate work, not isolate untrusted users.

## Core concepts

| Concept | What it means |
| --- | --- |
| **Workspace** | A project folder containing `.task-tree/tree.db`. Use one workspace for a project, even if its code spans several repositories. |
| **Trunk** | The single root that holds durable project-wide context. Its summary can be revised while old versions remain in history. |
| **Branch** | A lasting area of work. Branches can contain other branches and leaves, and are archived rather than “completed”. |
| **Leaf** | A task with a clear outcome. It moves through `open`, `in_progress`, `blocked`, `done`, or `dropped`. |
| **Document** | Versioned Markdown knowledge attached to a node. Revisions are immutable and traceable. |
| **Output** | Evidence or an artifact produced by a leaf, such as a report, commit, or file reference. |
| **Sediment** | A reusable lesson promoted from a leaf back to a branch or the trunk. |
| **MCP tools** | The structured operations the agent calls to read and update the tree. |
| **SKILL** | The working agreement that tells an agent when to read, plan, claim, record, and finish. |

## Quick start

**Requirements:** [uv](https://docs.astral.sh/uv/) and an operating system supported by the project (Linux, macOS, or Windows). `uv` can provision a suitable Python automatically.

> **Preview distribution:** task-tree is not yet published to PyPI. Install it from a Git tag as shown below; `uvx --from task-tree` will not work yet.

### 1. Install the CLI

```bash
uv tool install --from "git+https://github.com/ayukyo/task-tree.git@v0.43.0" task-tree
task-tree --version
```

The version command should print `task-tree 0.43.0`. If `task-tree` is not on your `PATH`, run `uv tool update-shell`, reopen the terminal, or locate it with `uv tool dir --bin`. To try one command without installing permanently, prefix it with `uvx --from "git+https://github.com/ayukyo/task-tree.git@v0.43.0" task-tree`.

### 2. Create your first workspace

Pick a folder for the project. It can be a new empty folder or an existing project; `init` only adds a `.task-tree` directory inside it.

```bash
task-tree init ~/work/my-project --actor alice --project-name "My first project"
task-tree overview ~/work/my-project
task-tree doctor ~/work/my-project
```

On Windows PowerShell, use a path such as `D:\work\my-project` in place of `~/work/my-project`. The other flags are identical.

`init` creates the database and an empty trunk. Seeing only the trunk in `overview` is expected: apart from `init` and `import`, the CLI is the read-only inspection and export surface, so branches, leaves, and documents are normally created by an agent through MCP. The next step connects one.

### 3. Connect an AI agent

You need two pieces: let the host start the **MCP server**, and make the **SKILL** available to the agent.

**MCP server.** `task-tree mcp` speaks MCP over stdio. The host launches it as a child process; do not run it as an interactive terminal command. Find the absolute executable path with `command -v task-tree` on Linux/macOS or `(Get-Command task-tree).Source` in PowerShell, then adapt this common JSON shape to your host's configuration:

```json
{
  "mcpServers": {
    "task-tree": {
      "command": "/absolute/path/to/task-tree",
      "args": [
        "mcp",
        "--workspace",
        "/absolute/path/to/my-project",
        "--actor",
        "alice"
      ]
    }
  }
}
```

On Windows the command is normally an absolute path ending in `task-tree.exe`. Use an absolute path if the host does not inherit your shell `PATH`. Configuration file locations and field names differ between hosts, so check your host's MCP documentation. `--workspace` overrides `TASK_TREE_WORKSPACE` and the current directory; `--actor` overrides `TASK_TREE_ACTOR`. Without either, the server uses a temporary `agent-*` label for that process, so a stable, recognizable actor is recommended.

**SKILL.** Copy or symlink the whole [`skills/task-tree`](skills/task-tree/SKILL.md) directory — `SKILL.md` plus `references/` — into the location your host scans for skills. Typical locations include `.claude/skills/task-tree/`, `.agents/skills/task-tree/`, and `.cursor/skills/task-tree/` for project-level use; confirm the exact directory for your host and version. SKILL explains the workflow; the server enforces persistence and concurrency rules. See the [compatibility record](docs/compat.md) for what has actually been exercised on each host.

### 4. Grow the tree with your agent

Open a new agent session in the configured workspace and try a prompt like:

```text
Use the task-tree skill for workspace /absolute/path/to/my-project.
Read the trunk first. Add one branch for "My first project" under the trunk
and one concrete leaf under that branch. Show me the tree and explain what you recorded.
```

Once that works, `task-tree overview /absolute/path/to/my-project` in your terminal should show the new branch and leaf. You now have a shared place for the next session to start from.

## Your first task-tree workflow

You describe the outcome to the agent; the SKILL chooses the right operations. A healthy loop looks like this:

1. **Read:** inspect the trunk and relevant branches with `tree_overview` and `node_get`. Reuse existing context before creating more.
2. **Shape the work:** add a branch and leaf with `branch_add` / `leaf_add`, or improve an existing leaf with `leaf_edit`. Keep leaves small enough to finish and verify.
3. **Claim:** before changing or producing work, claim that single leaf with `leaf_claim`. A long task can be renewed with `leaf_renew`.
4. **Deliver:** record evidence with `output_add`. If the task reveals reusable knowledge, record it back on a branch or the trunk with `sediment_add` (and use `doc_create` / `doc_revise` for fuller shared notes).
5. **Close the loop:** finish with `leaf_finish`. If work stops early, release the leaf so someone else can claim it; if a dependency blocks progress, mark it with `leaf_block`.

Useful prompts for a human collaborator:

- “Read the trunk and tell me what this project is about, with citations to the nodes you used.”
- “Split the next milestone into leaves under the release branch; do not claim anything yet.”
- “Claim the leaf about X as `bob`, do the work, record the outputs, sediment anything reusable, and finish it.”

Never paste a `claim_token` or fencing token into chat. The SKILL carries those credentials between tool calls; `show` and `overview` only expose safe claim summaries.

## Everyday commands

The CLI is useful for checking the tree without opening an agent session. Add `--json` to most commands for scripts.

| Command | What it does |
| --- | --- |
| `task-tree overview [path]` | Print the visible trunk, branches, and leaves, with depth and count limits. `--branch <branch-id>` focuses on one branch and counts only that subtree. |
| `task-tree leaves [path] --status open --status blocked` | Show the work queue. Repeat `--status` to match several states. |
| `task-tree show <node-id> [path]` | Show one node's root-to-parent ancestor path, status, children, document metadata, outputs, and sediments. |
| `task-tree doc <document-id> [path] [--revision N]` | Read a document revision, newest by default. |
| `task-tree diff <document-id> [path] --from-revision N --to-revision N` | Compare two revisions of one document as a bounded unified text diff. Use `--context`, `--max-lines`, and `--include-archived` when needed. |
| `task-tree excerpt <document-id> [path] --start-line N --max-lines N` | Read a bounded window of logical lines from one revision instead of printing the whole document. Continue with `--start-line` set to `next_start_line`; use `doc` when exact stored text is needed. |
| `task-tree find <document-id> <query> [path]` | Locate case-insensitive text in logical lines and print only matching line numbers with bounded snippets. Use `--revision`, `--start-line`, `--limit`, and `--include-archived` when needed; continue with `next_start_line`. |
| `task-tree outline <document-id> [path]` | List Markdown ATX and single-line Setext headings, with each heading's inclusive section line range, from one document revision without fetching its body. Use `--revision`, `--start-line`, `--limit`, and `--include-archived`; continue with `next_start_line` at the same revision. |
| `task-tree output <output-id> [path]` | Read one output's complete record by id, including its full summary and reference. Add `--include-archived` to read evidence on an archived leaf. |
| `task-tree sediment <sediment-id> [path]` | Read one sediment's complete record by id without loading its source bodies. Visibility follows the target branch. |
| `task-tree revision <revision-id> [path]` | Read a historical revision directly from its immutable UUID without first locating its document. |
| `task-tree revisions <document-id> [path]` | List a document's revision metadata without bodies. Add `--order asc` and revision bounds to replay oldest first. |
| `task-tree search "release" [path] --branch <branch-id> --type document` | Search nodes, documents, outputs, and sediments. Repeat `--type` to combine kinds; `--branch` limits results to that branch subtree. |
| `task-tree history [path] --type leaf.claimed --actor alice` | Read the audit timeline. `--type` and `--actor` accept repeated values. |
| `task-tree doctor [path]` | Diagnose an existing workspace without initializing, migrating, or repairing it. |
| `task-tree export [path] -o tree.json` | Export a portable JSON snapshot. Add `--format markdown` for a read-only review copy. |
| `task-tree import tree.json <new-dir> --actor alice` | Restore a JSON snapshot into a brand-new workspace. Existing workspaces are never overwritten. |

Run `task-tree <command> --help` for exact flags and limits. Most read commands refuse to create a missing workspace. `doctor` is the strict read-only diagnostic; normal commands may run the expected schema migration checks when opening an existing database.

**Backup boundary:** the JSON snapshot is the only importable format. It preserves full history and active claim credentials, so treat it as sensitive and do not post it in chats or public repositories. The Markdown export is for review only and cannot be imported.

## Current status

**v0.43.0 (current stable).** task-tree is a local-first Python package with a versioned SQLite schema and a tested CLI. The MCP server currently exposes **29 MCP tools**; schema is v3. `doc_outline` lists bounded Markdown ATX headings and single-line Setext headings from one document revision without returning the body: each item has a one-based logical line number, a level from 1 to 6, a normalized single-line title preview of at most 200 characters, and an inclusive `section_end_line`. An ATX heading uses its own line; a Setext heading uses its preceding text line and an equals or hyphen underline for level 1 or 2. Optional `min_level` and `max_level` are strict integers from 1 to 6, default to 1 and 6, and must satisfy `min_level <= max_level`; they keep only headings in that closed level range before counts and paging, and the response echoes the normalized bounds. `section_end_line` is the line before the next heading at the same or a higher level, or the document's last logical line; it is always computed over the whole revision's complete recognized heading structure, so level filtering, start offsets, and pagination never shorten a parent section. Start at `start_line` (default 1), request at most 100 headings (default 20), pin a historical revision with `revision_no`, or explicitly include archived documents; continue with `next_start_line` while retaining the same revision number and both level bounds. The command line accepts `--min-level`/`--max-level`, shows each inclusive range, and displays the active level range when it differs from the default. This is a small structural preview, not a complete Markdown parser: multi-line Setext headings, list-item text, headings in indented or fenced code or blockquotes, and HTML structure are outside its guarantees; titles are not rendered inline Markdown. Use `doc_excerpt` or `doc_get` for exact text. Reads create no events, tables, migrations or write paths. `doc_find` with optional bounded adjacent context, `doc_diff`, immutable revision lookup, `output_get`, `sediment_get`, ancestor summary-document pointers, archive gates, and query-bound pagination cursors remain available. See the [changelog](CHANGELOG.md) and [verification records](docs/evidence/) for each release's scope and limits.

Recent work includes the read-only MCP audit timeline, MCP document revision metadata, ordered audit replay, incremental audit bounds and time windows, entity filters, branch-scoped search, multi-value `history` filters, typed `search` results, and multi-state `leaves` filtering. See the [changelog](CHANGELOG.md) for every release and the [verification records](docs/evidence/) for commands, artifacts, failures, and limits. This README intentionally links to those sources instead of carrying a release-by-release log on the landing page.

## Safety and current limits

- **One machine, trusted collaborators.** Each workspace is a local SQLite database shared by processes on that machine. There is no HTTP API, user account system, cross-machine sync, or remote collaboration service.
- **Tasks are coordinated, not authorized.** A leaf has at most one current executor while its lease is valid. An expired lease can be taken over, and an old executor's stale token is rejected. This protects correctness among cooperating agents; it is not a security boundary against malicious users.
- **No detached task graph yet.** Leaf dependencies, write-scope hints, a hosted UI, and packaged host extensions are not part of the current release.
- **Host coverage is explicit.** Cursor CLI and Codex CLI have exercised real multi-session scenarios, with Codex additionally covering lease handoff; Claude Code and DeepSeek Harness have separate single-session checks. Other hosts and combinations are not implied. Check the [compatibility record](docs/compat.md) before choosing a production setup.
- **Python API.** The CLI and MCP server share a Python API, `TaskTree`. Development setup, direct Python examples, build steps, and test instructions are in [development.md](docs/development.md).

## Documentation

This English README is the complete getting-started guide. The deeper specifications, contributor notes, and historical verification records are currently maintained in Chinese; they are listed in the [documentation index](docs/README.md).

- [简体中文 README](README.zh-CN.md) — full Chinese guide with the same quick start.
- [SKILL.md](skills/task-tree/SKILL.md) — how an agent should use the tree; tool details live in [`references/`](skills/task-tree/references/).
- [Documentation index](docs/README.md) — requirements, architecture, development, compatibility, and evidence.
- [Development and testing](docs/development.md) — local environment, Python API, CLI/MCP setup, builds, and tests.
- [Changelog](CHANGELOG.md) — release history, fixes, and known limitations.
- [Contributing](CONTRIBUTING.md) — how to propose changes and report real issues.
- [Agent instructions](AGENTS.md) — repository conventions for AI agents working on task-tree itself.

## Contributing

Real multi-session scenarios, host integration differences, concurrency or recovery counterexamples, and reproducible bug reports are especially valuable. Please read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a change.

## License

Licensed under the [Apache License 2.0](LICENSE). Copyright task-tree contributors.
