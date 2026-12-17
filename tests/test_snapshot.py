from __future__ import annotations

import copy
import hashlib
import io
import json
from pathlib import Path

import pytest

from task_tree import ErrorCode, TaskTree, TaskTreeError
from task_tree.cli import main as cli_main
from task_tree.core.service import workspace_db_path
from task_tree.snapshot import SNAPSHOT_FORMAT, snapshot_digest, validate_snapshot


def _expect_error(callable_, code: ErrorCode) -> TaskTreeError:
    with pytest.raises(TaskTreeError) as caught:
        callable_()
    assert caught.value.code == code
    return caught.value


def _build_rich_project(tree: TaskTree, root_id: str, clock) -> dict:
    """Exercise every persisted shape that a snapshot must round-trip."""

    clock.advance(seconds=1)
    root_doc = tree.doc_create(
        root_id,
        title="项目总览",
        content="第一版内容\n\n## 约定\n原始条款。",
        note="初稿",
    )
    tree.doc_revise(
        root_doc["document"]["id"],
        base_revision=1,
        title="项目总览 v2",
        content="第二版内容\n\n## 约定\n`alpha` **保留**，旧版正文不应出现在审阅稿中。",
        note="补充约定",
    )
    root_summary = tree.doc_create(
        root_id,
        role="summary",
        title="主干摘要",
        content="共同约束：先测试再提交。",
    )
    clock.advance(seconds=1)
    branch = tree.branch_add(root_id, title="分支甲", brief="多行说明\n第二行")
    branch_doc = tree.doc_create(
        branch["id"], title="设计说明", content="# 设计\n\n来自文档的叶子依据。"
    )

    clock.advance(seconds=1)
    done_leaf = tree.leaf_add(
        branch["id"],
        title="文档来源叶子",
        brief="完成文档任务",
        done_criteria="有输出且已沉淀",
        origin="document",
        document_id=branch_doc["document"]["id"],
        anchor="设计",
    )
    done_claim = tree.leaf_claim(done_leaf["id"], lease_seconds=600)
    done_output = tree.output_add(
        done_leaf["id"],
        claim_id=done_claim["claim_id"],
        fence=done_claim["fence"],
        kind="report",
        title="测试报告",
        summary="全部通过",
        ref="docs/report.md",
        idempotency_key="out-rich-key",
    )
    leaf_doc = tree.doc_create(
        done_leaf["id"], title="叶子资料", content="输出之外还保留了修订记录。"
    )
    output_sediment = tree.sediment_add(
        root_id,
        source_node_id=done_leaf["id"],
        source_output_id=done_output["id"],
        summary="测试先行。",
        idempotency_key="sed-rich-key",
    )
    revision_sediment = tree.sediment_add(
        branch["id"],
        source_node_id=done_leaf["id"],
        source_doc_revision_id=leaf_doc["revision"]["id"],
        summary="证据应随任务保留。",
    )
    tree.leaf_finish(
        done_leaf["id"],
        claim_id=done_claim["claim_id"],
        fence=done_claim["fence"],
        outcome="done",
        closing_note="任务完成",
    )

    clock.advance(seconds=1)
    active_leaf = tree.leaf_add(
        branch["id"], title="活动叶子", brief="正在做", done_criteria="有产出"
    )
    active_claim = tree.leaf_claim(active_leaf["id"], lease_seconds=1800)
    active_output = tree.output_add(
        active_leaf["id"],
        claim_id=active_claim["claim_id"],
        fence=active_claim["fence"],
        kind="note",
        title="阶段记录",
        summary="仍需续租",
    )

    blocked_leaf = tree.leaf_add(branch["id"], title="阻塞叶子")
    tree.leaf_block(blocked_leaf["id"], reason="等待外部依赖")

    dropped_leaf = tree.leaf_add(branch["id"], title="放弃叶子")
    dropped_claim = tree.leaf_claim(dropped_leaf["id"])
    tree.leaf_finish(
        dropped_leaf["id"],
        claim_id=dropped_claim["claim_id"],
        fence=dropped_claim["fence"],
        outcome="dropped",
    )

    clock.advance(seconds=1)
    promoted = tree.leaf_add(branch["id"], title="成长为分支")
    promoted_claim = tree.leaf_claim(promoted["id"], lease_seconds=600)
    promoted_output = tree.output_add(
        promoted["id"],
        claim_id=promoted_claim["claim_id"],
        fence=promoted_claim["fence"],
        kind="note",
        title="拆分结论",
        summary="值得继续",
    )
    tree.leaf_release(
        promoted["id"],
        claim_id=promoted_claim["claim_id"],
        fence=promoted_claim["fence"],
    )
    tree.leaf_promote(promoted["id"])
    promoted_doc = tree.doc_create(promoted["id"], title="分支手册", content="升级后的说明")
    promoted_summary = tree.doc_create(
        promoted["id"],
        role="summary",
        title="升级分支摘要",
        content="升级分支的摘要",
    )
    promoted_child = tree.branch_add(promoted["id"], title="子分支")
    promoted_leaf = tree.leaf_add(promoted_child["id"], title="子叶子")

    clock.advance(seconds=1)
    archived = tree.branch_add(root_id, title="旧分支")
    archived_child = tree.branch_add(archived["id"], title="子归档")
    archived_doc = tree.doc_create(archived_child["id"], title="历史资料", content="不要丢")
    archived_leaf = tree.leaf_add(archived_child["id"], title="归档里的叶子")
    tree.branch_archive(archived_child["id"])
    tree.branch_archive(archived["id"])

    return {
        "root_doc": root_doc,
        "root_summary": root_summary,
        "branch": branch,
        "branch_doc": branch_doc,
        "done_leaf": done_leaf,
        "done_claim": done_claim,
        "done_output": done_output,
        "leaf_doc": leaf_doc,
        "output_sediment": output_sediment,
        "revision_sediment": revision_sediment,
        "active_leaf": active_leaf,
        "active_claim": active_claim,
        "active_output": active_output,
        "blocked_leaf": blocked_leaf,
        "dropped_leaf": dropped_leaf,
        "promoted": promoted,
        "promoted_claim": promoted_claim,
        "promoted_output": promoted_output,
        "promoted_doc": promoted_doc,
        "promoted_summary": promoted_summary,
        "promoted_child": promoted_child,
        "promoted_leaf": promoted_leaf,
        "archived": archived,
        "archived_child": archived_child,
        "archived_doc": archived_doc,
        "archived_leaf": archived_leaf,
    }


@pytest.fixture
def rich(tree: TaskTree, root_id: str, clock):
    ids = _build_rich_project(tree, root_id, clock)
    return {"tree": tree, "ids": ids, "snapshot": tree.export_snapshot()}


def _node(data: dict, title: str) -> dict:
    return next(node for node in data["nodes"] if node["title"] == title)


def _resigned(snapshot: dict, mutate) -> dict:
    clone = copy.deepcopy(snapshot)
    mutate(clone)
    clone.pop("integrity", None)
    clone["integrity"] = {
        "algorithm": "sha256",
        "digest": snapshot_digest(clone),
    }
    return clone


def test_export_envelope_is_deterministic_until_clock_advances(rich, clock) -> None:
    tree = rich["tree"]
    first = rich["snapshot"]
    second = tree.export_snapshot()

    assert first == second
    assert first["format"] == SNAPSHOT_FORMAT
    assert first["format_version"] == 1
    assert first["generator"]["name"] == "task-tree"
    assert first["integrity"]["algorithm"] == "sha256"
    assert len(first["integrity"]["digest"]) == 64
    unsigned = {key: value for key, value in first.items() if key != "integrity"}
    assert (
        hashlib.sha256(
            json.dumps(unsigned, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode(
                "utf-8"
            )
        ).hexdigest()
        == first["integrity"]["digest"]
    )
    # Export is a read: no event or revision was added while taking it.
    assert len(tree.export_snapshot()["data"]["events"]) == len(first["data"]["events"])

    clock.advance(seconds=30)
    later = tree.export_snapshot()
    assert later["data"] == first["data"]
    assert later["exported_at"] != first["exported_at"]
    assert later["integrity"]["digest"] != first["integrity"]["digest"]


def test_import_roundtrip_preserves_all_tables_history_and_credentials(
    rich, tmp_path: Path, clock
) -> None:
    snapshot = rich["snapshot"]
    ids = rich["ids"]
    before = copy.deepcopy(snapshot)
    target = tmp_path / "恢复工作区"
    target.mkdir()
    (target / "unrelated.txt").write_text("keep me", encoding="utf-8")

    result = TaskTree.import_snapshot(target, actor="restorer", snapshot=snapshot, clock=clock)
    assert snapshot == before  # caller's object is never mutated
    assert (target / "unrelated.txt").read_text(encoding="utf-8") == "keep me"
    assert result["project"] == snapshot["data"]["project"]
    assert result["schema_version"] == 3
    assert result["format_version"] == 1
    assert result["digest"] == snapshot["integrity"]["digest"]
    assert set((target / ".task-tree").iterdir()) == {target / ".task-tree" / "tree.db"}
    for table in (
        "nodes",
        "documents",
        "document_revisions",
        "claims",
        "outputs",
        "sediments",
        "events",
        "idempotency_keys",
    ):
        assert result["counts"][table] == len(snapshot["data"][table])
    assert {item["status"] for item in snapshot["data"]["nodes"] if item["kind"] == "leaf"} >= {
        "open",
        "blocked",
        "done",
        "dropped",
    }
    assert any(node["promoted_at"] for node in snapshot["data"]["nodes"])
    assert any(node["archived_at"] for node in snapshot["data"]["nodes"])

    # Reopening works like an ordinary workspace and starts with byte-for-byte
    # equivalent logical data, including revision history and audit records.
    with TaskTree.open(workspace_db_path(target), actor="owner", clock=clock) as restored:
        assert restored.export_snapshot() == snapshot
        assert restored.export_markdown() == rich["tree"].export_markdown()

        # The active claim survives with its real credentials and fence.
        renewed = restored.leaf_renew(
            ids["active_leaf"]["id"],
            claim_id=ids["active_claim"]["claim_id"],
            fence=ids["active_claim"]["fence"],
            lease_seconds=900,
        )
        assert renewed["fence"] == ids["active_claim"]["fence"]
        finished = restored.leaf_finish(
            ids["active_leaf"]["id"],
            claim_id=ids["active_claim"]["claim_id"],
            fence=ids["active_claim"]["fence"],
            outcome="done",
        )
        assert finished["leaf_id"] == ids["active_leaf"]["id"]
        assert finished["effective_status"] == "done"
        assert restored.node_get(ids["active_leaf"]["id"])["node"]["kind"] == "leaf"

        # Existing idempotency records replay the original results after restore.
        replayed_output = restored.output_add(
            ids["done_leaf"]["id"],
            claim_id=ids["done_claim"]["claim_id"],
            fence=ids["done_claim"]["fence"],
            kind="report",
            title="测试报告",
            summary="全部通过",
            ref="docs/report.md",
            idempotency_key="out-rich-key",
        )
        assert replayed_output["id"] == ids["done_output"]["id"]
        replayed_sediment = restored.sediment_add(
            snapshot["data"]["project"]["root_node_id"],
            source_node_id=ids["done_leaf"]["id"],
            source_output_id=ids["done_output"]["id"],
            summary="测试先行。",
            idempotency_key="sed-rich-key",
        )
        assert replayed_sediment["id"] == ids["output_sediment"]["id"]
        # A reused key with a different request remains a conflict, not a replay.
        _expect_error(
            lambda: restored.sediment_add(
                snapshot["data"]["project"]["root_node_id"],
                source_node_id=ids["done_leaf"]["id"],
                source_output_id=ids["done_output"]["id"],
                summary="不同的摘要",
                idempotency_key="sed-rich-key",
            ),
            ErrorCode.IDEMPOTENCY_CONFLICT,
        )

        # Archive flags are restored, including explicit nested flags, and
        # lifecycle guards work against the imported rows.
        archived_branch = restored.node_get(ids["archived"]["id"], include_archived=True)["node"]
        archived_child = restored.node_get(ids["archived_child"]["id"], include_archived=True)[
            "node"
        ]
        assert archived_branch["archived_at"] is not None
        assert archived_child["archived_at"] is not None
        archived_claim = _expect_error(
            lambda: restored.leaf_claim(ids["archived_leaf"]["id"]),
            ErrorCode.NOT_CLAIMABLE,
        )
        assert archived_claim.details["status"] == "archived"
        _expect_error(
            lambda: restored.leaf_add(ids["archived_child"]["id"], title="不应创建"),
            ErrorCode.ARCHIVED,
        )
        restored.branch_restore(ids["archived"]["id"])
        assert (
            restored.node_get(ids["archived_child"]["id"], include_archived=True)["node"][
                "archived_at"
            ]
            is not None
        )
        restored.branch_restore(ids["archived_child"]["id"])
        assert (
            restored.node_get(ids["archived_child"]["id"], include_archived=True)["node"][
                "archived_at"
            ]
            is None
        )

        # New writes after an import use fresh, non-conflicting primary keys
        # and continue the event sequence rather than colliding with history.
        before_events = len(restored.export_snapshot()["data"]["events"])
        new_leaf = restored.leaf_add(ids["promoted_child"]["id"], title="导入后新增")
        new_claim = restored.leaf_claim(new_leaf["id"])
        assert new_claim["fence"] == 1
        assert len(restored.export_snapshot()["data"]["events"]) > before_events


@pytest.mark.parametrize(
    "target_kind,code",
    [("existing", ErrorCode.PROJECT_EXISTS), ("file", ErrorCode.INVALID_ARGUMENT)],
)
def test_import_never_overwrites_a_workspace_or_accepts_a_file(
    rich, tmp_path: Path, target_kind: str, code: ErrorCode
) -> None:
    snapshot = rich["snapshot"]
    if target_kind == "existing":
        target = tmp_path / "existing"
        original = TaskTree.initialize(target, actor="owner", project_name="原有项目")
        before = (target / ".task-tree" / "tree.db").read_bytes()
        _expect_error(
            lambda: TaskTree.import_snapshot(target, actor="restorer", snapshot=snapshot),
            code,
        )
        assert (target / ".task-tree" / "tree.db").read_bytes() == before
        assert original["project"]["name"] == "原有项目"
    else:
        target = tmp_path / "plain-file"
        target.write_text("not a directory", encoding="utf-8")
        _expect_error(
            lambda: TaskTree.import_snapshot(target, actor="restorer", snapshot=snapshot),
            code,
        )
        assert target.read_text(encoding="utf-8") == "not a directory"


def test_import_refuses_any_existing_database_file_even_if_it_is_not_sqlite(
    rich, tmp_path: Path
) -> None:
    target = tmp_path / "occupied"
    database = workspace_db_path(target)
    database.parent.mkdir(parents=True)
    database.write_bytes(b"sentinel-not-a-database")

    _expect_error(
        lambda: TaskTree.import_snapshot(target, actor="restorer", snapshot=rich["snapshot"]),
        ErrorCode.PROJECT_EXISTS,
    )
    assert database.read_bytes() == b"sentinel-not-a-database"


def test_failed_import_cleans_temporary_database_and_allows_clean_retry(
    rich, tmp_path: Path, monkeypatch
) -> None:
    target = tmp_path / "retry"
    original = TaskTree._write_snapshot_data

    def fail(self, conn, data):
        raise TaskTreeError(ErrorCode.STORAGE_ERROR, "simulated failure while writing")

    monkeypatch.setattr(TaskTree, "_write_snapshot_data", fail)
    _expect_error(
        lambda: TaskTree.import_snapshot(target, actor="restorer", snapshot=rich["snapshot"]),
        ErrorCode.STORAGE_ERROR,
    )
    assert not workspace_db_path(target).exists()
    assert not target.exists()

    # An existing empty target is kept, but the database directory this call
    # created is removed again when the import fails.
    target.mkdir()
    _expect_error(
        lambda: TaskTree.import_snapshot(target, actor="restorer", snapshot=rich["snapshot"]),
        ErrorCode.STORAGE_ERROR,
    )
    assert target.is_dir()
    assert not (target / ".task-tree").exists()

    monkeypatch.setattr(TaskTree, "_write_snapshot_data", original)
    result = TaskTree.import_snapshot(target, actor="restorer", snapshot=rich["snapshot"])
    assert result["project"]["name"] == "Test project"
    assert workspace_db_path(target).exists()
    assert list((target / ".task-tree").glob(".tree.db.import-*")) == []


def test_markdown_is_a_lossy_read_only_review_and_never_an_import_source(
    rich, tmp_path: Path
) -> None:
    tree = rich["tree"]
    ids = rich["ids"]
    snapshot = rich["snapshot"]
    markdown = tree.export_markdown()

    assert markdown.startswith("# Task Tree Snapshot: Test project\n")
    assert "本 Markdown 不能用于导入恢复" in markdown
    assert "第二版内容" in markdown
    assert "补充约定" in markdown
    # The superseded revision is history and must not masquerade as current text.
    assert "第一版内容" not in markdown
    assert "原始条款" not in markdown
    assert "共同约束：先测试再提交。" in markdown
    assert "**分支甲**" in markdown
    assert "多行说明 第二行" in markdown
    assert "`done`" in markdown
    assert "`blocked`" in markdown
    assert "`dropped`" in markdown
    assert "`in_progress`" in markdown
    assert "Active claim: owner" in markdown
    assert ids["active_claim"]["claim_id"] not in markdown
    assert ids["done_claim"]["claim_id"] not in markdown
    assert "promoted" in markdown and "archived" in markdown
    assert "测试报告" in markdown and "docs/report.md" in markdown and "全部通过" in markdown
    assert "测试先行。" in markdown and "证据应随任务保留。" in markdown
    assert "不要丢" in markdown
    # Markdown contains one current document view, not a second JSON payload.
    assert '"format": "task-tree-snapshot"' not in markdown

    target = tmp_path / "from-markdown"
    _expect_error(
        lambda: TaskTree.import_snapshot(target, actor="restorer", snapshot=markdown),
        ErrorCode.SNAPSHOT_INVALID,
    )
    assert not target.exists()
    assert validate_snapshot(snapshot) is snapshot["data"]  # validation does not rewrite the input


def test_snapshot_validation_rejects_tampering_even_with_recomputed_digest(rich) -> None:
    snapshot = rich["snapshot"]
    cases: list[tuple[str, object]] = []

    def case(name: str):
        def register(function):
            cases.append((name, function))
            return function

        return register

    @case("double-select: two active claims")
    def _(data):
        claims = [
            claim for claim in data["claims"] if claim["leaf_id"] == _node(data, "活动叶子")["id"]
        ]
        clone = copy.deepcopy(claims[0])
        clone["id"] = "extra-claim"
        clone["fence"] = 2
        data["claims"].append(clone)

    @case("claim-fence-gap")
    def _(data):
        claim = next(
            item for item in data["claims"] if item["leaf_id"] == _node(data, "活动叶子")["id"]
        )
        claim["fence"] = 2

    @case("open-claim-on-finished-leaf")
    def _(data):
        leaf = _node(data, "文档来源叶子")
        claim = next(
            item for item in data["claims"] if item["leaf_id"] == leaf["id"] and item["released_at"]
        )
        claim["released_at"] = None
        claim["release_reason"] = None

    @case("duplicate-node-id")
    def _(data):
        data["nodes"].append(copy.deepcopy(data["nodes"][0]))

    @case("parent-cycle")
    def _(data):
        _node(data, "成长为分支")["parent_id"] = _node(data, "子分支")["id"]

    @case("detached-node")
    def _(data):
        _node(data, "阻塞叶子")["parent_id"] = "missing-parent"

    @case("branch-carrying-leaf-fields")
    def _(data):
        _node(data, "分支甲")["status"] = "open"

    @case("leaf-with-branch-lifecycle-flag")
    def _(data):
        _node(data, "阻塞叶子")["promoted_at"] = _node(data, "阻塞叶子")["created_at"]

    @case("summary-document-on-leaf")
    def _(data):
        document = next(item for item in data["documents"] if item["role"] == "summary")
        document["node_id"] = _node(data, "阻塞叶子")["id"]

    @case("two-summary-documents-on-branch")
    def _(data):
        first = next(item for item in data["documents"] if item["role"] == "summary")
        second = next(
            item
            for item in data["documents"]
            if item["role"] == "summary" and item["id"] != first["id"]
        )
        first["node_id"] = second["node_id"]

    @case("revision-content-hash-mismatch")
    def _(data):
        data["document_revisions"][0]["content"] += "篡改"

    @case("revision-number-gap")
    def _(data):
        # Root document has revisions 1 and 2; deleting revision 1 leaves [2].
        revision_ids = [
            row["document_id"] for row in data["document_revisions"] if row["revision_no"] == 1
        ]
        data["document_revisions"] = [
            row
            for row in data["document_revisions"]
            if not (row["revision_no"] == 1 and row["document_id"] in revision_ids)
        ]

    @case("document-origin-points-to-non-parent-document")
    def _(data):
        leaf = _node(data, "文档来源叶子")
        leaf["source_doc_id"] = next(
            document["id"] for document in data["documents"] if document["role"] == "summary"
        )

    @case("output-uses-another-leafs-claim")
    def _(data):
        output = next(item for item in data["outputs"] if item["title"] == "阶段记录")
        output["claim_id"] = next(
            claim["id"]
            for claim in data["claims"]
            if claim["leaf_id"] == _node(data, "文档来源叶子")["id"]
        )

        @case("sediment-with-two-sources")
        def _(data):
            sediment = next(
                item for item in data["sediments"] if item["source_output_id"] is not None
            )
            revision = next(
                item
                for item in data["document_revisions"]
                if item["id"] != sediment["source_doc_revision_id"]
            )
            sediment["source_doc_revision_id"] = revision["id"]

    @case("sediment-target-is-a-leaf")
    def _(data):
        data["sediments"][0]["target_node_id"] = _node(data, "阻塞叶子")["id"]

    @case("event-payload-is-not-an-object")
    def _(data):
        data["events"][0]["payload_json"] = "[]"

    @case("idempotency-record-with-foreign-project")
    def _(data):
        data["idempotency_keys"][0]["project_id"] = "another-project"

    @case("idempotency-record-with-bad-request-digest")
    def _(data):
        data["idempotency_keys"][0]["request_sha256"] = "z" * 64

    @case("project-root-does-not-match-root-node")
    def _(data):
        data["project"]["root_node_id"] = _node(data, "分支甲")["id"]

    @case("unknown-table")
    def _(data):
        data["surprise"] = []

    for name, mutate in cases:
        clone = copy.deepcopy(snapshot)
        mutate(clone["data"])
        clone.pop("integrity")
        clone["integrity"] = {"algorithm": "sha256", "digest": snapshot_digest(clone)}
        try:
            validate_snapshot(clone)
        except TaskTreeError as error:
            assert error.code == ErrorCode.SNAPSHOT_INVALID, name
        else:
            pytest.fail(f"tampered snapshot was accepted: {name}")


def test_snapshot_validation_rejects_envelope_and_integrity_tampering(rich) -> None:
    snapshot = rich["snapshot"]

    changed = copy.deepcopy(snapshot)
    changed["data"]["project"]["name"] = "未授权修改"
    error = _expect_error(lambda: validate_snapshot(changed), ErrorCode.SNAPSHOT_INVALID)
    assert error.details["path"] == "integrity.digest"

    changed = copy.deepcopy(snapshot)
    changed["format"] = "other-format"
    _expect_error(lambda: validate_snapshot(changed), ErrorCode.SNAPSHOT_INVALID)

    changed = copy.deepcopy(snapshot)
    changed["format_version"] = 2
    _expect_error(lambda: validate_snapshot(changed), ErrorCode.SNAPSHOT_TOO_NEW)

    changed = copy.deepcopy(snapshot)
    changed["format_version"] = 0
    _expect_error(lambda: validate_snapshot(changed), ErrorCode.SNAPSHOT_INVALID)

    changed = copy.deepcopy(snapshot)
    changed["generator"]["version"] = ""
    _expect_error(lambda: validate_snapshot(changed), ErrorCode.SNAPSHOT_INVALID)

    changed = copy.deepcopy(snapshot)
    changed["exported_at"] = "not-a-timestamp"
    _expect_error(lambda: validate_snapshot(changed), ErrorCode.SNAPSHOT_INVALID)

    changed = copy.deepcopy(snapshot)
    changed["integrity"]["algorithm"] = "md5"
    _expect_error(lambda: validate_snapshot(changed), ErrorCode.SNAPSHOT_INVALID)

    for bad in (None, [], "text", 7):
        _expect_error(lambda value=bad: validate_snapshot(value), ErrorCode.SNAPSHOT_INVALID)

    missing = copy.deepcopy(snapshot)
    del missing["data"]["events"]
    _expect_error(
        lambda: validate_snapshot(_resigned(missing, lambda _clone: None)),
        ErrorCode.SNAPSHOT_INVALID,
    )

    extra = copy.deepcopy(snapshot)
    extra["surprise"] = True
    _expect_error(
        lambda: validate_snapshot(_resigned(extra, lambda _clone: None)), ErrorCode.SNAPSHOT_INVALID
    )


def test_bad_snapshot_leaves_no_target_directory(rich, tmp_path: Path) -> None:
    snapshot = copy.deepcopy(rich["snapshot"])
    snapshot["data"]["project"]["name"] = "not re-signed"
    target = tmp_path / "never-created"
    error = _expect_error(
        lambda: TaskTree.import_snapshot(target, actor="restorer", snapshot=snapshot),
        ErrorCode.SNAPSHOT_INVALID,
    )
    assert error.details["path"] == "integrity.digest"
    assert not target.exists()


def test_cli_export_writes_json_and_markdown_atomically_and_import_restores(
    rich, workspace: Path, tmp_path: Path, capsys
) -> None:
    snapshot = rich["snapshot"]
    json_file = tmp_path / "bundle.json"
    markdown_file = tmp_path / "review.md"

    assert cli_main(["export", str(workspace), "-o", str(json_file)]) == 0
    assert "Exported json snapshot" in capsys.readouterr().out
    file_snapshot = json.loads(json_file.read_text(encoding="utf-8"))
    assert file_snapshot["format"] == SNAPSHOT_FORMAT
    assert file_snapshot["data"] == snapshot["data"]
    assert validate_snapshot(file_snapshot) is file_snapshot["data"]
    assert not list(tmp_path.glob(".bundle.json.*.tmp"))

    assert (
        cli_main(["export", str(workspace), "--format", "markdown", "-o", str(markdown_file)]) == 0
    )
    assert "Exported markdown snapshot" in capsys.readouterr().out
    cli_markdown = markdown_file.read_text(encoding="utf-8")
    assert cli_markdown.startswith("# Task Tree Snapshot: Test project\n")
    assert "本 Markdown 不能用于导入恢复" in cli_markdown
    # The CLI uses the real clock, so the header timestamp and claim staleness
    # can differ from the FakeClock export; knowledge sections stay identical.
    assert (
        cli_markdown.split("## Documents", 1)[1]
        == rich["tree"].export_markdown().split("## Documents", 1)[1]
    )

    # Default export is pure JSON on stdout, with no status text mixed in.
    assert cli_main(["export", str(workspace)]) == 0
    captured = capsys.readouterr()
    assert json.loads(captured.out)["data"] == snapshot["data"]
    assert captured.err == ""

    target = tmp_path / "imported"
    assert cli_main(["import", str(json_file), str(target), "--actor", "restorer"]) == 0
    output = capsys.readouterr().out
    assert "Imported task tree 'Test project'" in output
    assert file_snapshot["integrity"]["digest"] in output
    with TaskTree.open(workspace_db_path(target), actor="owner") as restored:
        assert restored.export_snapshot()["data"] == file_snapshot["data"]

    # Importing again never overwrites; --json keeps the failure machine-readable.
    assert cli_main(["import", str(json_file), str(target), "--json"]) == 1
    error = json.loads(capsys.readouterr().out)
    assert error["ok"] is False
    assert error["error"]["code"] == ErrorCode.PROJECT_EXISTS


def test_cli_import_reads_utf8_sig_and_stdin_and_reports_malformed_input(
    rich, tmp_path: Path, monkeypatch, capsys
) -> None:
    snapshot = rich["snapshot"]
    encoded = json.dumps(snapshot, ensure_ascii=False, indent=2).encode("utf-8-sig")
    json_file = tmp_path / "bom.json"
    json_file.write_bytes(encoded)
    target = tmp_path / "from-bom"
    assert cli_main(["import", str(json_file), str(target), "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["ok"] is True
    assert result["digest"] == snapshot["integrity"]["digest"]

    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(snapshot, ensure_ascii=False)))
    target_stdin = tmp_path / "from-stdin"
    assert cli_main(["import", "-", str(target_stdin), "--actor", "restorer"]) == 0
    assert "Imported task tree" in capsys.readouterr().out
    assert workspace_db_path(target_stdin).exists()

    malformed = tmp_path / "broken.json"
    malformed.write_text("{not json", encoding="utf-8")
    target_bad = tmp_path / "from-broken"
    assert cli_main(["import", str(malformed), str(target_bad), "--json"]) == 1
    error = json.loads(capsys.readouterr().out)
    assert error["error"]["code"] == ErrorCode.SNAPSHOT_INVALID
    assert not target_bad.exists()

    array_json = tmp_path / "array.json"
    array_json.write_text("[]", encoding="utf-8")
    assert cli_main(["import", str(array_json), str(target_bad)]) == 1
    captured = capsys.readouterr()
    assert "SNAPSHOT_INVALID" in captured.err
    assert not target_bad.exists()


def test_cli_export_reports_missing_workspace_and_unwritable_output(
    rich, workspace: Path, tmp_path: Path, capsys
) -> None:
    missing_output_directory = tmp_path / "absent-dir" / "bundle.json"
    assert cli_main(["export", str(workspace), "-o", str(missing_output_directory)]) == 1
    captured = capsys.readouterr()
    assert "error [STORAGE_ERROR]" in captured.err
    assert not missing_output_directory.exists()

    assert cli_main(["export", str(tmp_path / "no-workspace"), "-o", str(tmp_path / "x.json")]) == 1
    assert "error [NOT_FOUND]" in capsys.readouterr().err
