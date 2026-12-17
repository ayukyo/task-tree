"""Portable snapshot envelope, integrity checks and Markdown review export.

The JSON snapshot is the only importable format. Markdown is a deliberately
lossy review view: it omits historical revisions, claim credentials, events and
idempotency records, so it must never be presented as a restore source.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from collections import defaultdict
from typing import Any

from .clock import parse_time
from .errors import ErrorCode, TaskTreeError

SNAPSHOT_FORMAT = "task-tree-snapshot"
SNAPSHOT_FORMAT_VERSION = 1
DIGEST_ALGORITHM = "sha256"

_RowSpec = tuple[tuple[str, str, bool], ...]

_PROJECT_SPEC: _RowSpec = (
    ("id", "str", False),
    ("name", "str", False),
    ("root_node_id", "str", False),
    ("created_at", "str", False),
)

_TABLE_SPECS: dict[str, _RowSpec] = {
    "nodes": (
        ("id", "str", False),
        ("project_id", "str", False),
        ("parent_id", "str", True),
        ("kind", "str", False),
        ("title", "str", False),
        ("brief", "str", False),
        ("done_criteria", "str", True),
        ("status", "str", True),
        ("blocked_reason", "str", True),
        ("origin", "str", True),
        ("source_doc_id", "str", True),
        ("source_revision", "int", True),
        ("source_anchor", "str", True),
        ("fence_seq", "int", False),
        ("revision", "int", False),
        ("archived_at", "str", True),
        ("promoted_at", "str", True),
        ("created_by", "str", False),
        ("created_at", "str", False),
        ("updated_at", "str", False),
    ),
    "documents": (
        ("id", "str", False),
        ("node_id", "str", False),
        ("role", "str", False),
        ("created_by", "str", False),
        ("created_at", "str", False),
    ),
    "document_revisions": (
        ("id", "str", False),
        ("document_id", "str", False),
        ("revision_no", "int", False),
        ("title", "str", False),
        ("content", "str", False),
        ("content_sha256", "str", False),
        ("note", "str", True),
        ("created_by", "str", False),
        ("created_at", "str", False),
    ),
    "claims": (
        ("id", "str", False),
        ("leaf_id", "str", False),
        ("actor", "str", False),
        ("fence", "int", False),
        ("lease_seconds", "int", False),
        ("acquired_at", "str", False),
        ("last_renewed_at", "str", False),
        ("expires_at", "str", False),
        ("released_at", "str", True),
        ("release_reason", "str", True),
    ),
    "outputs": (
        ("id", "str", False),
        ("node_id", "str", False),
        ("claim_id", "str", True),
        ("kind", "str", False),
        ("title", "str", False),
        ("summary", "str", False),
        ("ref", "str", True),
        ("created_by", "str", False),
        ("created_at", "str", False),
    ),
    "sediments": (
        ("id", "str", False),
        ("target_node_id", "str", False),
        ("source_node_id", "str", False),
        ("source_output_id", "str", True),
        ("source_doc_revision_id", "str", True),
        ("summary", "str", False),
        ("created_by", "str", False),
        ("created_at", "str", False),
    ),
    "events": (
        ("seq", "int", False),
        ("project_id", "str", False),
        ("type", "str", False),
        ("actor", "str", False),
        ("entity_type", "str", False),
        ("entity_id", "str", False),
        ("payload_json", "str", False),
        ("created_at", "str", False),
    ),
    "idempotency_keys": (
        ("project_id", "str", False),
        ("actor", "str", False),
        ("operation", "str", False),
        ("key", "str", False),
        ("request_sha256", "str", False),
        ("result_json", "str", False),
        ("created_at", "str", False),
    ),
}

_TIMESTAMP_COLUMNS: dict[str, tuple[str, ...]] = {
    "project": ("created_at",),
    "nodes": ("archived_at", "promoted_at", "created_at", "updated_at"),
    "documents": ("created_at",),
    "document_revisions": ("created_at",),
    "claims": ("acquired_at", "last_renewed_at", "expires_at", "released_at"),
    "outputs": ("created_at",),
    "sediments": ("created_at",),
    "events": ("created_at",),
    "idempotency_keys": ("created_at",),
}


def canonical_json(value: Any) -> str:
    """Canonical JSON used for snapshot digests and stable file output."""

    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _invalid(
    message: str, path: str | None = None, *, code: str = ErrorCode.SNAPSHOT_INVALID
) -> TaskTreeError:
    details = {"path": path} if path is not None else None
    return TaskTreeError(code, message, details=details)


def snapshot_digest(envelope_without_integrity: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_json(envelope_without_integrity).encode("utf-8")).hexdigest()


def build_snapshot_envelope(
    data: dict[str, Any],
    *,
    exported_at: str,
    generator_version: str,
) -> dict[str, Any]:
    unsigned: dict[str, Any] = {
        "format": SNAPSHOT_FORMAT,
        "format_version": SNAPSHOT_FORMAT_VERSION,
        "exported_at": exported_at,
        "generator": {"name": "task-tree", "version": generator_version},
        "data": data,
    }
    return {
        **unsigned,
        "integrity": {"algorithm": DIGEST_ALGORITHM, "digest": snapshot_digest(unsigned)},
    }


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_valid_time(value: Any) -> bool:
    if not isinstance(value, str) or not value:
        return False
    try:
        parsed = parse_time(value)
    except (ValueError, TypeError):
        return False
    return parsed.tzinfo is not None and parsed.utcoffset() is not None


def _validate_row(row: Any, spec: _RowSpec, entity: str, path: str) -> None:
    if not isinstance(row, dict):
        raise _invalid(f"{entity} must be an object.", path)
    expected = {name for name, _, _ in spec}
    if set(row) != expected:
        raise _invalid(f"{entity} has missing or unexpected fields.", path)
    for name, kind, nullable in spec:
        value = row[name]
        if value is None:
            if not nullable:
                raise _invalid(f"{entity}.{name} must not be null.", f"{path}.{name}")
        elif kind == "str":
            if not isinstance(value, str):
                raise _invalid(f"{entity}.{name} must be a string.", f"{path}.{name}")
        elif kind == "int":
            if not _is_int(value):
                raise _invalid(f"{entity}.{name} must be an integer.", f"{path}.{name}")
        else:  # pragma: no cover - programmer error in the table specs
            raise AssertionError(f"unknown snapshot column type {kind!r}")
    for name in _TIMESTAMP_COLUMNS.get(entity, ()):
        value = row[name]
        if value is not None and not _is_valid_time(value):
            raise _invalid(f"{entity}.{name} must be a UTC timestamp.", f"{path}.{name}")


def _json_object(raw: Any, path: str) -> dict[str, Any]:
    if not isinstance(raw, str):
        raise _invalid("Snapshot JSON field must be a string.", path)
    try:
        decoded = json.loads(raw)
    except (ValueError, TypeError):
        raise _invalid("Snapshot JSON field is not valid JSON.", path) from None
    if not isinstance(decoded, dict):
        raise _invalid("Snapshot JSON field must encode an object.", path)
    return decoded


def _validate_envelope(snapshot: Any) -> None:
    if not isinstance(snapshot, dict):
        raise _invalid("Snapshot must be a JSON object.", "$")
    if snapshot.get("format") != SNAPSHOT_FORMAT:
        raise _invalid("Unsupported snapshot format.", "format")
    version = snapshot.get("format_version")
    if not _is_int(version) or version < 1:
        raise _invalid("format_version must be a positive integer.", "format_version")
    if version > SNAPSHOT_FORMAT_VERSION:
        raise _invalid(
            "Snapshot format is newer than this task-tree version supports.",
            "format_version",
            code=ErrorCode.SNAPSHOT_TOO_NEW,
        )
    if version != SNAPSHOT_FORMAT_VERSION:
        raise _invalid("Unsupported snapshot format version.", "format_version")
    expected = {
        "format",
        "format_version",
        "exported_at",
        "generator",
        "data",
        "integrity",
    }
    if set(snapshot) != expected:
        raise _invalid("Snapshot has missing or unexpected top-level fields.", "$")
    if not _is_valid_time(snapshot["exported_at"]):
        raise _invalid("exported_at must be a UTC timestamp.", "exported_at")
    generator = snapshot["generator"]
    if (
        not isinstance(generator, dict)
        or set(generator) != {"name", "version"}
        or not isinstance(generator["name"], str)
        or not generator["name"]
        or not isinstance(generator["version"], str)
        or not generator["version"]
    ):
        raise _invalid("generator must contain non-empty name and version.", "generator")
    integrity = snapshot["integrity"]
    if (
        not isinstance(integrity, dict)
        or set(integrity) != {"algorithm", "digest"}
        or integrity["algorithm"] != DIGEST_ALGORITHM
        or not isinstance(integrity["digest"], str)
        or len(integrity["digest"]) != 64
    ):
        raise _invalid("integrity must be a SHA-256 digest.", "integrity")
    try:
        bytes.fromhex(integrity["digest"])
    except ValueError:
        raise _invalid("integrity.digest must be hexadecimal.", "integrity.digest") from None
    unsigned = {key: value for key, value in snapshot.items() if key != "integrity"}
    if not hmac.compare_digest(snapshot_digest(unsigned), integrity["digest"].lower()):
        raise _invalid("Snapshot checksum does not match its content.", "integrity.digest")


def _validate_semantics(data: dict[str, Any]) -> None:
    project = data["project"]
    project_id = project["id"]
    project_path = "data.project"
    if not project["id"] or not project["root_node_id"] or not project["created_at"]:
        raise _invalid("Project identity fields must not be empty.", project_path)

    nodes = data["nodes"]
    node_map: dict[str, dict[str, Any]] = {}
    for index, node in enumerate(nodes):
        path = f"data.nodes[{index}]"
        node_id = node["id"]
        if not node_id or node_id in node_map:
            raise _invalid("Node ids must be non-empty and unique.", f"{path}.id")
        if node["project_id"] != project_id:
            raise _invalid("Every node must belong to the snapshot project.", f"{path}.project_id")
        if node["kind"] not in ("branch", "leaf"):
            raise _invalid("Node kind must be branch or leaf.", f"{path}.kind")
        node_map[node_id] = node

    root_id = project["root_node_id"]
    roots = [node for node in nodes if node["parent_id"] is None]
    if len(roots) != 1 or roots[0]["id"] != root_id:
        raise _invalid(
            "Nodes must have exactly one root matching project.root_node_id.", project_path
        )
    root = node_map[root_id]
    if (
        root["kind"] != "branch"
        or root["archived_at"] is not None
        or root["promoted_at"] is not None
    ):
        raise _invalid(
            "The project root must be the original unarchived trunk branch.", "data.nodes"
        )

    children: dict[str, list[str]] = defaultdict(list)
    for node in nodes:
        node_id = node["id"]
        parent_id = node["parent_id"]
        if node_id == root_id:
            if node["kind"] != "branch":
                raise _invalid("The trunk must be a branch.", "data.nodes")
            continue
        parent = node_map.get(parent_id) if isinstance(parent_id, str) else None
        if parent is None or parent["kind"] != "branch":
            raise _invalid(
                "Every non-root node must have an existing branch parent.",
                f"data.nodes.{node_id}.parent_id",
            )
        if parent_id == node_id:
            raise _invalid("A node cannot be its own parent.", f"data.nodes.{node_id}.parent_id")
        children[parent_id].append(node_id)
        if node["kind"] == "leaf":
            if node["status"] not in ("open", "blocked", "done", "dropped"):
                raise _invalid("A leaf needs a valid status.", f"data.nodes.{node_id}.status")
            if node["origin"] not in ("adhoc", "document"):
                raise _invalid("A leaf needs a valid origin.", f"data.nodes.{node_id}.origin")
            if node["promoted_at"] is not None or node["archived_at"] is not None:
                raise _invalid(
                    "A leaf cannot carry branch lifecycle flags.", f"data.nodes.{node_id}"
                )
        else:
            if node["status"] is not None or node["origin"] is not None:
                raise _invalid("A branch cannot carry leaf fields.", f"data.nodes.{node_id}")
    # All nodes must be reachable from the trunk: catches detached parent cycles.
    seen: set[str] = set()
    stack = [root_id]
    while stack:
        current = stack.pop()
        if current in seen:
            raise _invalid("Node graph contains a cycle.", "data.nodes")
        seen.add(current)
        stack.extend(children.get(current, []))
    if len(seen) != len(node_map):
        raise _invalid("Every node must be reachable from the project root.", "data.nodes")

    doc_map: dict[str, dict[str, Any]] = {}
    docs_by_node: dict[str, list[dict[str, Any]]] = defaultdict(list)
    summary_nodes: set[str] = set()
    for index, doc in enumerate(data["documents"]):
        path = f"data.documents[{index}]"
        if not doc["id"] or doc["id"] in doc_map:
            raise _invalid("Document ids must be non-empty and unique.", f"{path}.id")
        node = node_map.get(doc["node_id"])
        if node is None:
            raise _invalid("A document must belong to an existing node.", f"{path}.node_id")
        if doc["role"] not in ("material", "summary"):
            raise _invalid("Document role must be material or summary.", f"{path}.role")
        if doc["role"] == "summary":
            if node["kind"] != "branch":
                raise _invalid("Summary documents require a branch.", f"{path}.node_id")
            if doc["node_id"] in summary_nodes:
                raise _invalid("A branch may have at most one summary document.", f"{path}.node_id")
            summary_nodes.add(doc["node_id"])
        doc_map[doc["id"]] = doc
        docs_by_node[doc["node_id"]].append(doc)

    revisions_by_doc: dict[str, list[dict[str, Any]]] = defaultdict(list)
    revision_map: dict[str, dict[str, Any]] = {}
    for index, revision in enumerate(data["document_revisions"]):
        path = f"data.document_revisions[{index}]"
        if not revision["id"] or revision["id"] in revision_map:
            raise _invalid("Revision ids must be non-empty and unique.", f"{path}.id")
        if revision["document_id"] not in doc_map:
            raise _invalid("A revision must belong to an existing document.", f"{path}.document_id")
        if (
            hashlib.sha256(revision["content"].encode("utf-8")).hexdigest()
            != revision["content_sha256"]
        ):
            raise _invalid(
                "Document content does not match content_sha256.", f"{path}.content_sha256"
            )
        revisions_by_doc[revision["document_id"]].append(revision)
        revision_map[revision["id"]] = revision
    for doc_id in doc_map:
        revisions = revisions_by_doc.get(doc_id, [])
        numbers = sorted(rev["revision_no"] for rev in revisions)
        if numbers != list(range(1, len(numbers) + 1)):
            raise _invalid(
                "Each document must have consecutive revisions starting at 1.",
                f"data.documents.{doc_id}",
            )

    claims_by_leaf: dict[str, list[dict[str, Any]]] = defaultdict(list)
    claim_map: dict[str, dict[str, Any]] = {}
    for index, claim in enumerate(data["claims"]):
        path = f"data.claims[{index}]"
        if not claim["id"] or claim["id"] in claim_map:
            raise _invalid("Claim ids must be non-empty and unique.", f"{path}.id")
        leaf = node_map.get(claim["leaf_id"])
        if leaf is None:
            raise _invalid("A claim must reference an existing node.", f"{path}.leaf_id")
        claims_by_leaf[claim["leaf_id"]].append(claim)
        claim_map[claim["id"]] = claim
    for node_id, node in node_map.items():
        node_claims = sorted(claims_by_leaf.get(node_id, []), key=lambda item: item["fence"])
        claimable_history = node["kind"] == "leaf" or node["promoted_at"] is not None
        if not claimable_history:
            if node_claims or node["fence_seq"] != 0:
                raise _invalid(
                    "Only a leaf or a promoted branch can have claim history.",
                    f"data.nodes.{node_id}",
                )
            continue
        if [claim["fence"] for claim in node_claims] != list(range(1, len(node_claims) + 1)):
            raise _invalid("Claim fences must be consecutive from 1.", f"data.claims.{node_id}")
        if node["fence_seq"] != len(node_claims):
            raise _invalid(
                "node.fence_seq must equal the number of claims.", f"data.nodes.{node_id}.fence_seq"
            )
        open_claims = [claim for claim in node_claims if claim["released_at"] is None]
        if len(open_claims) > 1:
            raise _invalid("A node may have at most one open claim.", f"data.claims.{node_id}")
        if open_claims and (
            node["kind"] != "leaf" or node["status"] != "open" or node["archived_at"] is not None
        ):
            raise _invalid(
                "Only an unarchived open leaf may have an open claim.", f"data.claims.{node_id}"
            )

    for index, node in enumerate(nodes):
        path = f"data.nodes[{index}]"
        if node["kind"] != "leaf":
            continue
        if node["origin"] == "document":
            source_doc = doc_map.get(node["source_doc_id"])
            if source_doc is None or source_doc["node_id"] != node["parent_id"]:
                raise _invalid(
                    "Document-origin leaves must reference a document on their parent branch.",
                    f"{path}.source_doc_id",
                )
            if not any(
                revision["revision_no"] == node["source_revision"]
                for revision in revisions_by_doc.get(source_doc["id"], [])
            ):
                raise _invalid(
                    "Document-origin leaves must pin an existing source revision.",
                    f"{path}.source_revision",
                )
        elif (
            node["source_doc_id"] is not None
            or node["source_revision"] is not None
            or node["source_anchor"] is not None
        ):
            raise _invalid("Ad-hoc leaves cannot carry document source fields.", path)

    output_map: dict[str, dict[str, Any]] = {}
    for index, output in enumerate(data["outputs"]):
        path = f"data.outputs[{index}]"
        if not output["id"] or output["id"] in output_map:
            raise _invalid("Output ids must be non-empty and unique.", f"{path}.id")
        node = node_map.get(output["node_id"])
        if node is None or not (node["kind"] == "leaf" or node["promoted_at"] is not None):
            raise _invalid("Outputs require a leaf or a promoted branch.", f"{path}.node_id")
        if output["claim_id"] is not None:
            claim = claim_map.get(output["claim_id"])
            if claim is None or claim["leaf_id"] != output["node_id"]:
                raise _invalid("An output claim must belong to its node.", f"{path}.claim_id")
        output_map[output["id"]] = output

    for index, sediment in enumerate(data["sediments"]):
        path = f"data.sediments[{index}]"
        target = node_map.get(sediment["target_node_id"])
        source = node_map.get(sediment["source_node_id"])
        if target is None or target["kind"] != "branch":
            raise _invalid("Sediment targets must be branches.", f"{path}.target_node_id")
        if source is None or not (source["kind"] == "leaf" or source["promoted_at"] is not None):
            raise _invalid(
                "Sediment sources must be leaves or promoted branches.", f"{path}.source_node_id"
            )
        has_output = sediment["source_output_id"] is not None
        has_revision = sediment["source_doc_revision_id"] is not None
        if has_output == has_revision:
            raise _invalid("Sediment needs exactly one source output or revision.", path)
        if has_output:
            output = output_map.get(sediment["source_output_id"])
            if output is None or output["node_id"] != sediment["source_node_id"]:
                raise _invalid(
                    "Sediment source output must belong to the source node.",
                    f"{path}.source_output_id",
                )
        else:
            revision = revision_map.get(sediment["source_doc_revision_id"])
            doc = doc_map.get(revision["document_id"]) if revision is not None else None
            if doc is None or doc["node_id"] != sediment["source_node_id"]:
                raise _invalid(
                    "Sediment source revision must belong to the source node.",
                    f"{path}.source_doc_revision_id",
                )

    for index, event in enumerate(data["events"]):
        path = f"data.events[{index}]"
        if event["project_id"] != project_id:
            raise _invalid("Events must belong to the snapshot project.", f"{path}.project_id")
        _json_object(event["payload_json"], f"{path}.payload_json")

    for index, record in enumerate(data["idempotency_keys"]):
        path = f"data.idempotency_keys[{index}]"
        if record["project_id"] != project_id:
            raise _invalid(
                "Idempotency records must belong to the snapshot project.", f"{path}.project_id"
            )
        if record["operation"] not in ("output_add", "sediment_add"):
            raise _invalid("Unknown idempotent operation.", f"{path}.operation")
        _json_object(record["result_json"], f"{path}.result_json")
        digest = record["request_sha256"]
        if not isinstance(digest, str) or len(digest) != 64:
            raise _invalid("request_sha256 must be a SHA-256 digest.", f"{path}.request_sha256")
        try:
            bytes.fromhex(digest)
        except ValueError:
            raise _invalid(
                "request_sha256 must be hexadecimal.", f"{path}.request_sha256"
            ) from None


def validate_snapshot(snapshot: Any) -> dict[str, Any]:
    """Validate an envelope and return its data, or raise a stable error."""

    _validate_envelope(snapshot)
    data = snapshot["data"]
    if not isinstance(data, dict):
        raise _invalid("Snapshot data must be an object.", "data")
    expected = {"project", *_TABLE_SPECS}
    if set(data) != expected:
        raise _invalid("Snapshot data has missing or unexpected tables.", "data")
    _validate_row(data["project"], _PROJECT_SPEC, "project", "data.project")
    for table, spec in _TABLE_SPECS.items():
        rows = data[table]
        if not isinstance(rows, list):
            raise _invalid(f"{table} must be an array.", f"data.{table}")
        for index, row in enumerate(rows):
            _validate_row(row, spec, table, f"data.{table}[{index}]")
    _validate_semantics(data)
    return data


def _md_text(value: str) -> str:
    """Keep generated Markdown labels on one line."""

    return " ".join(value.split())


def _code(value: str) -> str:
    text = str(value)
    longest = 0
    run = 0
    for char in text:
        run = run + 1 if char == "`" else 0
        longest = max(longest, run)
    fence = "`" * (longest + 1)
    return (
        f"{fence} {text} {fence}"
        if text.startswith("`") or text.endswith("`")
        else f"{fence}{text}{fence}"
    )


def render_snapshot_markdown(snapshot: dict[str, Any]) -> str:
    """Render a human-review document from a validated JSON snapshot."""

    data = validate_snapshot(snapshot)
    project = data["project"]
    nodes = {node["id"]: node for node in data["nodes"]}
    children: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for node in data["nodes"]:
        if node["parent_id"] is not None:
            children[node["parent_id"]].append(node)
    for items in children.values():
        items.sort(key=lambda node: (node["created_at"], node["id"]))
    docs_by_node: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for doc in data["documents"]:
        docs_by_node[doc["node_id"]].append(doc)
    for items in docs_by_node.values():
        items.sort(key=lambda doc: (doc["created_at"], doc["id"]))
    revisions_by_doc: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for revision in data["document_revisions"]:
        revisions_by_doc[revision["document_id"]].append(revision)
    outputs_by_node: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for output in data["outputs"]:
        outputs_by_node[output["node_id"]].append(output)
    for items in outputs_by_node.values():
        items.sort(key=lambda output: (output["created_at"], output["id"]))
    sediments_by_target: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for sediment in data["sediments"]:
        sediments_by_target[sediment["target_node_id"]].append(sediment)
    for items in sediments_by_target.values():
        items.sort(key=lambda sediment: (sediment["created_at"], sediment["id"]))
    claims_by_leaf: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for claim in data["claims"]:
        claims_by_leaf[claim["leaf_id"]].append(claim)

    exported_at = snapshot["exported_at"]
    lines: list[str] = [
        f"# Task Tree Snapshot: {_md_text(project['name'])}",
        "",
        "> 只读审阅格式：包含树结构、当前文档修订、任务状态与知识摘要。"
        "历史修订、认领令牌、审计事件与幂等记录只保留在 JSON 快照中；本 Markdown 不能用于导入恢复。",
        "",
        f"- Format: {_code(SNAPSHOT_FORMAT)} v{snapshot['format_version']}",
        f"- Exported at: {_code(exported_at)}",
        f"- Generator: {_md_text(snapshot['generator']['name'])} {_code(snapshot['generator']['version'])}",
        f"- Project ID: {_code(project['id'])}",
        f"- Snapshot SHA-256: {_code(snapshot['integrity']['digest'])}",
        f"- Nodes: {len(data['nodes'])} · Documents: {len(data['documents'])} · "
        f"Outputs: {len(data['outputs'])} · Sediments: {len(data['sediments'])}",
        "",
        "## Tree",
        "",
    ]

    def effective_status(node: dict[str, Any]) -> str:
        if node["status"] in ("done", "dropped", "blocked"):
            return node["status"]
        for claim in claims_by_leaf.get(node["id"], []):
            if claim["released_at"] is None and parse_time(claim["expires_at"]) > parse_time(
                exported_at
            ):
                return "in_progress"
        return "open"

    def append_node(node: dict[str, Any], depth: int) -> None:
        indent = "  " * depth
        if node["kind"] == "branch":
            suffix = ""
            if node["promoted_at"] is not None:
                suffix += " · promoted"
            if node["archived_at"] is not None:
                suffix += " · archived"
            lines.append(
                f"{indent}- **{_md_text(node['title'])}** — branch · {_code(node['id'])}{suffix}"
            )
        else:
            lines.append(
                f"{indent}- **{_md_text(node['title'])}** — leaf · {_code(effective_status(node))} · {_code(node['id'])}"
            )
        detail_indent = indent + "  "
        if node["brief"]:
            lines.append(f"{detail_indent}- Brief: {_md_text(node['brief'])}")
        if node["kind"] == "leaf" and node["done_criteria"]:
            lines.append(f"{detail_indent}- Done criteria: {_md_text(node['done_criteria'])}")
        if node["blocked_reason"]:
            lines.append(f"{detail_indent}- Blocked reason: {_md_text(node['blocked_reason'])}")
        if node["kind"] == "leaf" and effective_status(node) == "in_progress":
            active = [
                claim
                for claim in claims_by_leaf.get(node["id"], [])
                if claim["released_at"] is None
                and parse_time(claim["expires_at"]) > parse_time(exported_at)
            ]
            if active:
                claim = max(active, key=lambda item: item["fence"])
                lines.append(
                    f"{detail_indent}- Active claim: {_md_text(claim['actor'])} · expires {_code(claim['expires_at'])}"
                )
        counts = (
            len(docs_by_node.get(node["id"], [])),
            len(outputs_by_node.get(node["id"], [])),
            len(sediments_by_target.get(node["id"], [])),
        )
        if any(counts):
            lines.append(
                f"{detail_indent}- Documents: {counts[0]} · Outputs: {counts[1]} · Sediments: {counts[2]}"
            )
        for child in children.get(node["id"], []):
            append_node(child, depth + 1)

    append_node(nodes[project["root_node_id"]], 0)
    lines.extend(["", "## Documents", ""])
    if not docs_by_node:
        lines.extend(["_No documents._", ""])
    for doc in sorted(data["documents"], key=lambda item: (item["created_at"], item["id"])):
        revisions = sorted(revisions_by_doc[doc["id"]], key=lambda item: item["revision_no"])
        current = revisions[-1]
        owner = nodes[doc["node_id"]]
        lines.extend(
            [
                f"### {_md_text(current['title'])}",
                "",
                f"- Node: **{_md_text(owner['title'])}** ({_code(doc['node_id'])})",
                f"- Document: {_code(doc['id'])} · Role: {_code(doc['role'])}",
                f"- Current revision: {current['revision_no']} of {len(revisions)} · "
                f"Updated: {_code(current['created_at'])} · By: {_md_text(current['created_by'])}",
                "",
                current["content"].rstrip(),
                "",
            ]
        )
        if current["note"]:
            lines.extend([f"_Revision note: {_md_text(current['note'])}_", ""])
    lines.extend(["## Outputs", ""])
    if not outputs_by_node:
        lines.extend(["_No outputs._", ""])
    for output in sorted(data["outputs"], key=lambda item: (item["created_at"], item["id"])):
        owner = nodes[output["node_id"]]
        lines.extend(
            [
                f"### {_md_text(output['title'])}",
                "",
                f"- Node: **{_md_text(owner['title'])}** ({_code(output['node_id'])})",
                f"- Output: {_code(output['id'])} · Kind: {_code(output['kind'])} · "
                f"Created: {_code(output['created_at'])} · By: {_md_text(output['created_by'])}",
            ]
        )
        if output["ref"]:
            lines.append(f"- Reference: {_code(output['ref'])}")
        if output["summary"]:
            lines.append(f"- Summary: {_md_text(output['summary'])}")
        lines.append("")

    lines.extend(["## Sediments", ""])
    if not sediments_by_target:
        lines.extend(["_No sediments._", ""])
    for sediment in sorted(data["sediments"], key=lambda item: (item["created_at"], item["id"])):
        target = nodes[sediment["target_node_id"]]
        source = nodes[sediment["source_node_id"]]
        lines.extend(
            [
                f"### Sediment {_code(sediment['id'])}",
                "",
                f"- Target: **{_md_text(target['title'])}** ({_code(sediment['target_node_id'])})",
                f"- Source: **{_md_text(source['title'])}** ({_code(sediment['source_node_id'])})",
                f"- Created: {_code(sediment['created_at'])} · By: {_md_text(sediment['created_by'])}",
                f"- {_md_text(sediment['summary'])}",
                "",
            ]
        )
    return "\n".join(lines).rstrip() + "\n"
