from __future__ import annotations

import hashlib
import sqlite3

import pytest

from task_tree import ErrorCode, TaskTreeError


def expect_error(code, fn, *args, **kwargs):
    with pytest.raises(TaskTreeError) as caught:
        fn(*args, **kwargs)
    assert caught.value.code == code
    return caught.value


def test_create_and_read_document_revision_one(tree, root_id, clock):
    content = "  heading\n\nline with trailing spaces   \n"
    result = tree.doc_create(
        root_id, title="  Shared context  ", content=content, note="  initial  "
    )

    doc = result["document"]
    rev = result["revision"]
    assert doc["node_id"] == root_id
    assert doc["role"] == "material"
    assert doc["created_by"] == "owner"
    assert rev["revision_no"] == 1
    assert rev["title"] == "Shared context"
    assert rev["note"] == "initial"
    assert rev["content_sha256"] == hashlib.sha256(content.encode("utf-8")).hexdigest()
    assert rev["created_by"] == "owner"
    assert "content" not in rev  # writes return metadata; bodies are fetched explicitly

    fetched = tree.doc_get(doc["id"])
    assert fetched["document"] == doc
    assert fetched["revision"]["id"] == rev["id"]
    assert fetched["revision"]["content"] == content
    assert fetched["revision"]["title"] == "Shared context"
    assert fetched["latest_revision"] == 1
    assert fetched["is_latest"] is True

    detail = tree.node_get(root_id)
    listed = detail["documents"]["items"]
    assert len(listed) == 1
    assert listed[0]["id"] == doc["id"]
    assert listed[0]["role"] == "material"
    assert listed[0]["title"] == "Shared context"
    assert listed[0]["current_revision"] == 1
    assert listed[0]["content_sha256"] == rev["content_sha256"]
    assert "content" not in listed[0]
    assert detail["documents"]["truncated"] is False
    assert detail["documents"]["next_cursor"] is None
    expect_error(ErrorCode.NOT_FOUND, tree.doc_get, doc["id"], revision_no=2)
    expect_error(ErrorCode.INVALID_ARGUMENT, tree.doc_get, doc["id"], revision_no=0)


def test_empty_document_body_and_validation(tree, root_id, db_path):
    empty = tree.doc_create(root_id, title="Empty", content="")
    assert tree.doc_get(empty["document"]["id"])["revision"]["content"] == ""
    assert empty["revision"]["content_sha256"] == hashlib.sha256(b"").hexdigest()
    assert empty["revision"]["note"] is None

    err = expect_error(ErrorCode.INVALID_ARGUMENT, tree.doc_create, root_id, title=" ", content="x")
    assert err.details["field"] == "title"
    err = expect_error(
        ErrorCode.INVALID_ARGUMENT, tree.doc_create, root_id, title="x", content=None
    )
    assert err.details["field"] == "content"
    err = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.doc_create,
        root_id,
        title="x",
        content="x",
        note="n" * 2001,
    )
    assert err.details["field"] == "note"
    err = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.doc_create,
        root_id,
        role="other",
        title="x",
        content="x",
    )
    assert err.details["field"] == "role"
    expect_error(
        ErrorCode.NOT_FOUND,
        tree.doc_create,
        "00000000-0000-0000-0000-000000000000",
        title="x",
        content="x",
    )
    expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.doc_create,
        root_id,
        title="x",
        content="x" * 1_000_001,
    )

    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM document_revisions").fetchone()[0] == 1


def test_doc_get_locates_an_immutable_revision_without_its_document_id(tree, root_id, db_path):
    created = tree.doc_create(root_id, title="Guide", content="v1 body")
    document_id = created["document"]["id"]
    first_id = created["revision"]["id"]
    revised = tree.doc_revise(
        document_id,
        base_revision=1,
        title="Guide v2",
        content="v2 body",
    )
    latest_id = revised["revision"]["id"]
    other = tree.doc_create(root_id, title="Other", content="other body")
    archived_branch = tree.branch_add(root_id, title="Archived source")
    archived = tree.doc_create(archived_branch["id"], title="Old notes", content="archived")
    archived_revision_id = archived["revision"]["id"]
    tree.branch_archive(archived_branch["id"])
    before = tree.export_snapshot()["data"]

    by_number = tree.doc_get(document_id, revision_no=1)
    by_id = tree.doc_get(revision_id=first_id)
    assert by_id == by_number
    assert by_id["document"]["id"] == document_id
    assert by_id["revision"]["id"] == first_id
    assert by_id["revision"]["content"] == "v1 body"
    assert by_id["latest_revision"] == 2
    assert by_id["is_latest"] is False
    assert tree.doc_get(document_id, revision_id=first_id) == by_number
    assert tree.doc_get(revision_id=latest_id)["is_latest"] is True

    unknown = "00000000-0000-0000-0000-000000000000"
    missing = expect_error(ErrorCode.NOT_FOUND, tree.doc_get, revision_id=unknown)
    assert missing.details == {"entity": "document_revision", "id": unknown}
    missing_scoped = expect_error(
        ErrorCode.NOT_FOUND, tree.doc_get, document_id, revision_id=unknown
    )
    assert missing_scoped.details == {"entity": "document_revision", "id": unknown}

    no_selector = expect_error(ErrorCode.INVALID_ARGUMENT, tree.doc_get)
    assert no_selector.details["field"] == "document_id"
    both = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.doc_get,
        revision_id=first_id,
        revision_no=1,
    )
    assert both.details["field"] == "revision_id"
    mismatch = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.doc_get,
        other["document"]["id"],
        revision_id=first_id,
    )
    assert mismatch.details["field"] == "document_id"
    for bad in ("", "not-a-revision", 123, True):
        invalid = expect_error(ErrorCode.INVALID_ARGUMENT, tree.doc_get, revision_id=bad)
        assert invalid.details["field"] == "revision_id"

    archived_error = expect_error(
        ErrorCode.ARCHIVED, tree.doc_get, revision_id=archived_revision_id
    )
    assert archived_error.details == {"node_id": archived_branch["id"]}
    included = tree.doc_get(revision_id=archived_revision_id, include_archived=True)
    assert included["document"]["id"] == archived["document"]["id"]
    assert included["revision"]["content"] == "archived"
    assert tree.export_snapshot()["data"] == before


def test_doc_find_returns_bounded_independent_context_previews(tree, root_id):
    long_context = "  spaced   neighbour   " + "y" * 260
    created = tree.doc_create(
        root_id,
        title="Context guide",
        content="\r\n".join(
            [
                long_context,
                "Alpha first needle",
                "alpha second needle",
                "plain crust",
                "final ALPHA",
            ]
        )
        + "\r\n",
    )
    document_id = created["document"]["id"]
    before = tree.export_snapshot()["data"]

    default = tree.doc_find(document_id, "alpha", limit=2)
    assert default["context_lines"] == 0
    assert default["matches"] == [
        {
            "line_no": 2,
            "snippet": "Alpha first needle",
            "context_before": [],
            "context_after": [],
        },
        {
            "line_no": 3,
            "snippet": "alpha second needle",
            "context_before": [],
            "context_after": [],
        },
    ]

    page = tree.doc_find(document_id, "  alpha  ", limit=2, context_lines=1)
    assert page["context_lines"] == 1
    assert page["total_matches"] == 3
    assert page["returned_matches"] == 2
    assert page["omitted_matches"] == 1
    assert page["has_more"] is True
    assert page["next_start_line"] == 4
    first_context = page["matches"][0]["context_before"][0]["snippet"]
    assert len(first_context) == 200
    assert first_context.startswith("spaced neighbour")
    assert first_context.endswith("…")
    assert page["matches"] == [
        {
            "line_no": 2,
            "snippet": "Alpha first needle",
            "context_before": [{"line_no": 1, "snippet": first_context}],
            "context_after": [{"line_no": 3, "snippet": "alpha second needle"}],
        },
        {
            "line_no": 3,
            "snippet": "alpha second needle",
            "context_before": [{"line_no": 2, "snippet": "Alpha first needle"}],
            "context_after": [{"line_no": 4, "snippet": "plain crust"}],
        },
    ]

    tail = tree.doc_find(
        document_id,
        "alpha",
        start_line=page["next_start_line"],
        context_lines=1,
    )
    assert tail["matches"] == [
        {
            "line_no": 5,
            "snippet": "final ALPHA",
            "context_before": [{"line_no": 4, "snippet": "plain crust"}],
            "context_after": [],
        }
    ]
    assert tail["total_matches"] == 1
    assert tail["omitted_matches"] == 0
    assert tail["has_more"] is False

    no_match = tree.doc_find(document_id, "absent", context_lines=5)
    assert no_match["context_lines"] == 5
    assert no_match["matches"] == []
    assert no_match["total_matches"] == 0
    assert tree.export_snapshot()["data"] == before


def test_doc_find_context_validates_budget_and_handles_empty_archived(tree, root_id):
    empty = tree.doc_create(root_id, title="Empty", content="")
    found = tree.doc_find(empty["document"]["id"], "anything", context_lines=2)
    assert found["context_lines"] == 2
    assert found["matches"] == []

    archived_branch = tree.branch_add(root_id, title="Archived context")
    archived = tree.doc_create(
        archived_branch["id"], title="Old context", content="secret\nkept ALPHA\n"
    )
    tree.branch_archive(archived_branch["id"])
    before = tree.export_snapshot()["data"]
    for bad in (-1, 6, True, False, "1", 1.5):
        invalid = expect_error(
            ErrorCode.INVALID_ARGUMENT,
            tree.doc_find,
            archived["document"]["id"],
            "alpha",
            include_archived=True,
            context_lines=bad,
        )
        assert invalid.details["field"] == "context_lines"
    archived_error = expect_error(
        ErrorCode.ARCHIVED, tree.doc_find, archived["document"]["id"], "alpha", context_lines=1
    )
    assert archived_error.details == {"node_id": archived_branch["id"]}
    included = tree.doc_find(
        archived["document"]["id"], "ALPHA", include_archived=True, context_lines=1
    )
    assert included["context_lines"] == 1
    assert included["matches"] == [
        {
            "line_no": 2,
            "snippet": "kept ALPHA",
            "context_before": [{"line_no": 1, "snippet": "secret"}],
            "context_after": [],
        }
    ]
    assert tree.export_snapshot()["data"] == before


def test_doc_diff_reports_compact_unified_line_changes_and_directions(tree, root_id):
    first = tree.doc_create(
        root_id,
        title="Shared notes",
        content="header\nkeep one\nold\nkeep two\nfooter\n",
        note="before",
    )
    document_id = first["document"]["id"]
    second = tree.doc_revise(
        document_id,
        base_revision=1,
        title="Shared notes revised",
        content="header\nkeep one\nnew\nkeep two\nfooter\n",
        note="clarify",
    )
    expected_diff = "\n".join(
        [
            "--- r1",
            "+++ r2",
            "@@ -2,3 +2,3 @@",
            " keep one",
            "-old",
            "+new",
            " keep two",
        ]
    )

    diff = tree.doc_diff(document_id, from_revision=1, to_revision=2, context_lines=1)

    assert diff["document"] == first["document"]
    assert diff["latest_revision"] == 2
    assert diff["from_revision"] == {
        **first["revision"],
        "revision_no": 1,
    }
    assert diff["from_revision"]["title"] == "Shared notes"
    assert diff["from_revision"]["note"] == "before"
    assert diff["to_revision"] == {
        **second["revision"],
        "revision_no": 2,
    }
    assert "content" not in diff["from_revision"]
    assert "content" not in diff["to_revision"]
    assert diff["context_lines"] == 1
    assert diff["max_lines"] == 80
    assert diff["changed"] is True
    assert diff["diff"] == expected_diff
    assert diff["total_lines"] == 7
    assert diff["returned_lines"] == 7
    assert diff["omitted_lines"] == 0
    assert diff["truncated"] is False

    reverse = tree.doc_diff(document_id, from_revision=2, to_revision=1, context_lines=1)
    assert reverse["changed"] is True
    assert reverse["from_revision"]["revision_no"] == 2
    assert reverse["to_revision"]["revision_no"] == 1
    assert reverse["diff"].splitlines()[:3] == ["--- r2", "+++ r1", "@@ -2,3 +2,3 @@"]
    assert "-new" in reverse["diff"] and "+old" in reverse["diff"]

    revised = tree.doc_revise(
        document_id,
        base_revision=2,
        title="Retitled with same prose",
        content="header\nkeep one\nnew\nkeep two\nfooter\n",
    )
    unchanged = tree.doc_diff(document_id, from_revision=2, to_revision=3)
    assert unchanged["changed"] is False
    assert unchanged["diff"] == ""
    assert unchanged["total_lines"] == unchanged["returned_lines"] == 0
    assert unchanged["omitted_lines"] == 0
    assert unchanged["truncated"] is False
    assert unchanged["from_revision"]["content_sha256"] == second["revision"]["content_sha256"]
    assert unchanged["to_revision"]["title"] == revised["revision"]["title"]
    assert "content" not in unchanged["to_revision"]

    same = tree.doc_diff(document_id, from_revision=3, to_revision=3)
    assert same["changed"] is False
    assert same["diff"] == ""
    assert same["from_revision"] == same["to_revision"]


def test_doc_diff_bounds_validation_archived_gate_and_read_only(tree, root_id):
    first = tree.doc_create(root_id, title="Notes", content="a\nb\nc\nd\ne\n")
    document_id = first["document"]["id"]
    tree.doc_revise(document_id, base_revision=1, title="Notes 2", content="a\nB\nc\nd\nAND\n")
    full = tree.doc_diff(document_id, from_revision=1, to_revision=2)
    assert full["total_lines"] > 8

    clipped = tree.doc_diff(document_id, from_revision=1, to_revision=2, max_lines=4)
    assert clipped["changed"] is True
    assert clipped["diff"] == "\n".join(full["diff"].splitlines()[:4])
    assert clipped["max_lines"] == 4
    assert clipped["total_lines"] == full["total_lines"]
    assert clipped["returned_lines"] == 4
    assert clipped["omitted_lines"] == full["total_lines"] - 4
    assert clipped["truncated"] is True
    exact_limit = tree.doc_diff(
        document_id,
        from_revision=1,
        to_revision=2,
        max_lines=full["total_lines"],
    )
    assert exact_limit["truncated"] is False
    assert exact_limit["omitted_lines"] == 0

    no_context = tree.doc_diff(
        document_id,
        from_revision=1,
        to_revision=2,
        context_lines=0,
        max_lines=500,
    )
    assert no_context["context_lines"] == 0
    assert " b" not in no_context["diff"].splitlines()
    assert no_context["truncated"] is False

    archived_branch = tree.branch_add(root_id, title="Archived notes")
    archived = tree.doc_create(archived_branch["id"], title="Old", content="one\ntwo\n")
    archived_doc = archived["document"]["id"]
    tree.doc_revise(archived_doc, base_revision=1, title="Old", content="one\nthree\n")
    tree.branch_archive(archived_branch["id"])
    before = tree.export_snapshot()["data"]

    archived_error = expect_error(
        ErrorCode.ARCHIVED,
        tree.doc_diff,
        archived_doc,
        from_revision=1,
        to_revision=2,
    )
    assert archived_error.details == {"node_id": archived_branch["id"]}
    included = tree.doc_diff(
        archived_doc,
        from_revision=1,
        to_revision=2,
        include_archived=True,
    )
    assert included["changed"] is True
    assert "-two" in included["diff"] and "+three" in included["diff"]

    for bad in ("", "not-a-document", 123, True):
        invalid = expect_error(
            ErrorCode.INVALID_ARGUMENT,
            tree.doc_diff,
            bad,
            from_revision=1,
            to_revision=2,
        )
        assert invalid.details["field"] == "document_id"
    for field in ("from_revision", "to_revision"):
        for bad in (0, -1, True, "2"):
            kwargs = {"from_revision": 1, "to_revision": 2, field: bad}
            invalid = expect_error(ErrorCode.INVALID_ARGUMENT, tree.doc_diff, document_id, **kwargs)
            assert invalid.details["field"] == field
    for field, bad in (
        ("context_lines", -1),
        ("context_lines", 21),
        ("context_lines", True),
        ("max_lines", 0),
        ("max_lines", 501),
        ("max_lines", False),
    ):
        kwargs = {"from_revision": 1, "to_revision": 2, "include_archived": False, field: bad}
        invalid = expect_error(ErrorCode.INVALID_ARGUMENT, tree.doc_diff, document_id, **kwargs)
        assert invalid.details["field"] == field
    invalid_bool = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.doc_diff,
        document_id,
        from_revision=1,
        to_revision=2,
        include_archived="yes",
    )
    assert invalid_bool.details["field"] == "include_archived"

    unknown_document = "00000000-0000-0000-0000-000000000000"
    absent = expect_error(
        ErrorCode.NOT_FOUND,
        tree.doc_diff,
        unknown_document,
        from_revision=1,
        to_revision=2,
    )
    assert absent.details == {"entity": "document", "id": unknown_document}
    for field, revision_no in (("from_revision", 3), ("to_revision", 3)):
        kwargs = {"from_revision": 1, "to_revision": 2, field: revision_no}
        absent_revision = expect_error(ErrorCode.NOT_FOUND, tree.doc_diff, document_id, **kwargs)
        assert absent_revision.details == {
            "entity": "document_revision",
            "document_id": document_id,
            "revision_no": revision_no,
        }
    assert tree.export_snapshot()["data"] == before


def test_doc_excerpt_returns_bounded_logical_line_windows_in_any_revision(tree, root_id):
    first = tree.doc_create(
        root_id,
        title="Long guide",
        content="  header  \r\nkeep one\r\n\r\nold\r\nfooter\r\n",
        note="before",
    )
    document_id = first["document"]["id"]
    revised = tree.doc_revise(
        document_id,
        base_revision=1,
        title="Long guide revised",
        content="header\nkeep one\nnew\nfooter\n",
        note="after",
    )

    window = tree.doc_excerpt(
        document_id,
        revision_no=1,
        start_line=2,
        max_lines=2,
    )
    assert window["document"] == first["document"]
    assert window["revision"] == first["revision"]
    assert "content" not in window["revision"]
    assert window["latest_revision"] == 2
    assert window["is_latest"] is False
    assert window["start_line"] == 2
    assert window["end_line"] == 3
    assert window["max_lines"] == 2
    assert window["content"] == "keep one\n"
    assert window["returned_lines"] == 2
    assert window["total_lines"] == 5
    assert window["omitted_lines"] == 3
    assert window["has_more"] is True
    assert window["next_start_line"] == 4

    tail = tree.doc_excerpt(document_id, revision_no=1, start_line=4, max_lines=10)
    assert tail["content"] == "old\nfooter"
    assert tail["start_line"] == 4
    assert tail["end_line"] == 5
    assert tail["max_lines"] == 10
    assert tail["returned_lines"] == 2
    assert tail["omitted_lines"] == 3
    assert tail["has_more"] is False
    assert tail["next_start_line"] is None

    latest = tree.doc_excerpt(document_id, start_line=2, max_lines=2)
    assert latest["revision"] == revised["revision"]
    assert latest["latest_revision"] == 2
    assert latest["is_latest"] is True
    assert latest["content"] == "keep one\nnew"
    assert latest["end_line"] == 3
    assert latest["total_lines"] == 4
    assert latest["omitted_lines"] == 2
    assert latest["has_more"] is True
    assert latest["next_start_line"] == 4

    exact_tail = tree.doc_excerpt(document_id, start_line=4, max_lines=1)
    assert exact_tail["content"] == "footer"
    assert exact_tail["returned_lines"] == 1
    assert exact_tail["has_more"] is False
    assert exact_tail["next_start_line"] is None

    whole = tree.doc_excerpt(document_id)
    assert whole["start_line"] == 1
    assert whole["end_line"] == 4
    assert whole["content"] == "header\nkeep one\nnew\nfooter"
    assert whole["returned_lines"] == whole["total_lines"] == 4
    assert whole["omitted_lines"] == 0
    assert whole["has_more"] is False
    assert whole["next_start_line"] is None
    assert whole["max_lines"] == 80


def test_doc_excerpt_validates_empty_documents_archived_and_read_only(tree, root_id):
    empty = tree.doc_create(root_id, title="Empty", content="")
    empty_id = empty["document"]["id"]
    excerpt = tree.doc_excerpt(empty_id)
    assert excerpt["revision"] == empty["revision"]
    assert excerpt["content"] == ""
    assert excerpt["start_line"] == 1
    assert excerpt["end_line"] is None
    assert excerpt["returned_lines"] == 0
    assert excerpt["total_lines"] == 0
    assert excerpt["omitted_lines"] == 0
    assert excerpt["has_more"] is False
    assert excerpt["next_start_line"] is None
    beyond_empty = expect_error(
        ErrorCode.INVALID_ARGUMENT, tree.doc_excerpt, empty_id, start_line=2
    )
    assert beyond_empty.details["field"] == "start_line"

    created = tree.doc_create(root_id, title="Lines", content="one\ntwo\nthree\n")
    document_id = created["document"]["id"]
    archived_branch = tree.branch_add(root_id, title="Archived excerpt")
    archived = tree.doc_create(archived_branch["id"], title="Old", content="secret\nkept\n")
    archived_id = archived["document"]["id"]
    tree.branch_archive(archived_branch["id"])
    before = tree.export_snapshot()["data"]

    for point in ("start_line",):
        for bad in (0, -1, True, "2", 1.5):
            invalid = expect_error(
                ErrorCode.INVALID_ARGUMENT, tree.doc_excerpt, document_id, **{point: bad}
            )
            assert invalid.details["field"] == point
    beyond = expect_error(ErrorCode.INVALID_ARGUMENT, tree.doc_excerpt, document_id, start_line=4)
    assert beyond.details["field"] == "start_line"
    for bad in (0, -1, 501, False, "2", 2.5):
        invalid = expect_error(
            ErrorCode.INVALID_ARGUMENT, tree.doc_excerpt, document_id, max_lines=bad
        )
        assert invalid.details["field"] == "max_lines"
    for bad in (0, -1, True, "1"):
        invalid = expect_error(
            ErrorCode.INVALID_ARGUMENT, tree.doc_excerpt, document_id, revision_no=bad
        )
        assert invalid.details["field"] == "revision_no"
    invalid_bool = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.doc_excerpt,
        document_id,
        include_archived="yes",
    )
    assert invalid_bool.details["field"] == "include_archived"
    for bad in ("", "not-a-document", 123, True):
        invalid = expect_error(ErrorCode.INVALID_ARGUMENT, tree.doc_excerpt, bad)
        assert invalid.details["field"] == "document_id"

    archived_error = expect_error(ErrorCode.ARCHIVED, tree.doc_excerpt, archived_id)
    assert archived_error.details == {"node_id": archived_branch["id"]}
    included = tree.doc_excerpt(archived_id, start_line=2, max_lines=1, include_archived=True)
    assert included["content"] == "kept"
    assert included["returned_lines"] == 1
    assert included["start_line"] == 2
    assert included["end_line"] == 2

    unknown_document = "00000000-0000-0000-0000-000000000000"
    absent = expect_error(ErrorCode.NOT_FOUND, tree.doc_excerpt, unknown_document)
    assert absent.details == {"entity": "document", "id": unknown_document}
    missing = expect_error(ErrorCode.NOT_FOUND, tree.doc_excerpt, document_id, revision_no=2)
    assert missing.details == {
        "entity": "document_revision",
        "document_id": document_id,
        "revision_no": 2,
    }
    assert tree.export_snapshot()["data"] == before


def test_revise_is_append_only_and_optimistic(tree, root_id, db_path, clock):
    created = tree.doc_create(root_id, title="Guide", content="v1 body", note="first")
    doc_id = created["document"]["id"]
    clock.advance(seconds=30)

    revised = tree.doc_revise(
        doc_id,
        base_revision=1,
        title="Guide v2",
        content="v2 body",
        note="add examples",
    )
    assert revised["document"] == created["document"]
    assert revised["revision"]["revision_no"] == 2
    assert revised["revision"]["title"] == "Guide v2"
    assert revised["revision"]["note"] == "add examples"
    assert revised["revision"]["id"] != created["revision"]["id"]
    assert revised["revision"]["content_sha256"] == hashlib.sha256(b"v2 body").hexdigest()
    assert revised["revision"]["created_at"] > created["revision"]["created_at"]

    latest = tree.doc_get(doc_id)
    assert latest["revision"]["content"] == "v2 body"
    assert latest["latest_revision"] == 2
    assert latest["is_latest"] is True
    old = tree.doc_get(doc_id, revision_no=1)
    assert old["revision"]["id"] == created["revision"]["id"]
    assert old["revision"]["title"] == "Guide"
    assert old["revision"]["content"] == "v1 body"
    assert old["latest_revision"] == 2
    assert old["is_latest"] is False

    err = expect_error(
        ErrorCode.REVISION_CONFLICT,
        tree.doc_revise,
        doc_id,
        base_revision=1,
        title="Stale",
        content="bad",
    )
    assert err.details == {
        "document_id": doc_id,
        "base_revision": 1,
        "latest_revision": 2,
    }
    expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.doc_revise,
        doc_id,
        base_revision=0,
        title="x",
        content="x",
    )
    expect_error(
        ErrorCode.NOT_FOUND,
        tree.doc_revise,
        "00000000-0000-0000-0000-000000000000",
        base_revision=1,
        title="x",
        content="x",
    )

    # A revision with the same body is still a distinct immutable record.
    third = tree.doc_revise(doc_id, base_revision=2, title="Guide v2", content="v2 body")
    assert third["revision"]["revision_no"] == 3
    assert third["revision"]["id"] not in {
        created["revision"]["id"],
        revised["revision"]["id"],
    }

    detail = tree.node_get(root_id)
    assert detail["documents"]["items"][0]["current_revision"] == 3
    assert detail["documents"]["items"][0]["title"] == "Guide v2"
    with sqlite3.connect(db_path) as conn:
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM document_revisions WHERE document_id = ?",
                (doc_id,),
            ).fetchone()[0]
            == 3
        )
        events = [
            row[0]
            for row in conn.execute(
                "SELECT type FROM events WHERE entity_id = ? ORDER BY seq", (doc_id,)
            )
        ]
        assert events == ["document.created", "document.revised", "document.revised"]


def test_summary_document_is_unique_per_branch_and_not_allowed_on_leaves(tree, root_id, db_path):
    leaf = tree.leaf_add(root_id, title="Task")
    err = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.doc_create,
        leaf["id"],
        role="summary",
        title="Summary",
        content="x",
    )
    assert err.details["field"] == "role"
    assert err.details["role"] == "summary"
    assert err.details["node_kind"] == "leaf"

    # Multiple material documents are allowed on a leaf and on a branch.
    tree.doc_create(leaf["id"], title="Material A", content="a")
    tree.doc_create(leaf["id"], title="Material B", content="b")
    tree.doc_create(root_id, title="Branch context", content="ctx")
    summary = tree.doc_create(
        root_id, role="summary", title="Trunk summary", content="first summary"
    )
    summary_id = summary["document"]["id"]
    assert summary["document"]["role"] == "summary"
    summary["revision"]["content_sha256"]

    err = expect_error(
        ErrorCode.REVISION_CONFLICT,
        tree.doc_create,
        root_id,
        role="summary",
        title="Another",
        content="x",
    )
    assert err.details == {
        "node_id": root_id,
        "existing_document_id": summary_id,
        "latest_revision": 1,
        "role": "summary",
    }
    revised = tree.doc_revise(
        summary_id, base_revision=1, title="Trunk summary", content="second summary"
    )
    assert revised["revision"]["revision_no"] == 2
    err = expect_error(
        ErrorCode.REVISION_CONFLICT,
        tree.doc_create,
        root_id,
        role="summary",
        title="Again",
        content="x",
    )
    assert err.details["existing_document_id"] == summary_id
    assert err.details["latest_revision"] == 2

    # A summary on a non-root branch is independent from the trunk summary.
    branch = tree.branch_add(root_id, title="Branch")
    other = tree.doc_create(branch["id"], role="summary", title="Branch summary", content="own")
    assert other["document"]["id"] != summary_id
    expect_error(
        ErrorCode.REVISION_CONFLICT,
        tree.doc_create,
        branch["id"],
        role="summary",
        title="Second",
        content="bad",
    )
    # A duplicate summary attempt must not leak a document shell or revision.
    with sqlite3.connect(db_path) as conn:
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM documents WHERE node_id = ? AND role='summary'",
                (branch["id"],),
            ).fetchone()[0]
            == 1
        )


def test_promoted_branch_can_gain_summary_beside_historical_leaf_material(tree, root_id):
    leaf = tree.leaf_add(root_id, title="Growing task")
    material = tree.doc_create(leaf["id"], title="Investigation", content="facts")
    promoted = tree.leaf_promote(leaf["id"])
    summary = tree.doc_create(
        promoted["id"], role="summary", title="Synthesis", content="conclusions"
    )
    detail = tree.node_get(promoted["id"])
    roles = {item["id"]: item["role"] for item in detail["documents"]["items"]}
    assert roles == {
        material["document"]["id"]: "material",
        summary["document"]["id"]: "summary",
    }
    assert tree.doc_get(material["document"]["id"])["revision"]["content"] == "facts"


def test_leaf_source_snapshot_and_origin_validation(tree, root_id, clock):
    plan = tree.branch_add(root_id, title="Plan")
    other = tree.branch_add(root_id, title="Other")
    doc = tree.doc_create(plan["id"], title="Requirements", content="R1")
    doc_id = doc["document"]["id"]
    first = tree.leaf_add(
        plan["id"],
        title="Implement R1",
        origin="document",
        document_id=doc_id,
        anchor="  R1  ",
    )
    assert first["origin"] == "document"
    assert first["source"] == {
        "origin": "document",
        "document_id": doc_id,
        "revision_no": 1,
        "anchor": "R1",
    }

    clock.advance(seconds=1)
    tree.doc_revise(doc_id, base_revision=1, title="Requirements", content="R1 and R2")
    by_latest = tree.leaf_add(
        plan["id"], title="Implement latest", origin="document", document_id=doc_id
    )
    assert by_latest["source"]["revision_no"] == 2
    by_revision = tree.leaf_add(
        plan["id"],
        title="Pinned",
        origin="document",
        doc_revision_id=doc["revision"]["id"],
    )
    assert by_revision["source"]["document_id"] == doc_id
    assert by_revision["source"]["revision_no"] == 1
    assert by_revision["source"]["anchor"] is None

    # Reading old leaves does not follow later revisions.
    assert tree.node_get(first["id"])["node"]["source"]["revision_no"] == 1
    err = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.leaf_add,
        other["id"],
        title="Wrong parent",
        origin="document",
        document_id=doc_id,
    )
    assert err.details["field"] == "document_id"
    assert err.details["document_node_id"] == plan["id"]
    assert err.details["parent_node_id"] == other["id"]
    expect_error(
        ErrorCode.NOT_FOUND,
        tree.leaf_add,
        plan["id"],
        title="Missing",
        origin="document",
        document_id="00000000-0000-0000-0000-000000000000",
    )
    expect_error(
        ErrorCode.NOT_FOUND,
        tree.leaf_add,
        plan["id"],
        title="Missing",
        origin="document",
        doc_revision_id="00000000-0000-0000-0000-000000000000",
    )
    err = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.leaf_add,
        plan["id"],
        title="Mismatch",
        origin="document",
        document_id=doc_id,
        doc_revision_id=doc["revision"]["id"],
        anchor="x" * 501,
    )
    assert err.details["field"] == "anchor"

    other_doc = tree.doc_create(other["id"], title="Other", content="O")
    err = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.leaf_add,
        plan["id"],
        title="Conflicting identity",
        origin="document",
        document_id=doc_id,
        doc_revision_id=tree.doc_get(other_doc["document"]["id"])["revision"]["id"],
    )
    assert err.details["field"] == "document_id"
    assert err.details["document_id"] == doc_id
    assert err.details["revision_document_id"] == other_doc["document"]["id"]


def test_documents_and_children_paginate_independently(tree, root_id, clock):
    children = []
    docs = []
    for index in range(3):
        clock.advance(seconds=1)
        children.append(tree.leaf_add(root_id, title=f"Child {index}"))
        docs.append(
            tree.doc_create(root_id, title=f"Doc {index}", content=f"body {index}")["document"][
                "id"
            ]
        )
    clock.advance(seconds=1)
    summary = tree.doc_create(root_id, role="summary", title="Summary", content="sum")["document"][
        "id"
    ]
    docs.append(summary)

    page1 = tree.node_get(root_id, children_limit=2, docs_limit=2)
    assert [c["id"] for c in page1["children"]["items"]] == [
        children[0]["id"],
        children[1]["id"],
    ]
    assert page1["children"]["truncated"] is True
    assert page1["children"]["next_cursor"] is not None
    assert [d["id"] for d in page1["documents"]["items"]] == [docs[0], docs[1]]
    assert page1["documents"]["truncated"] is True
    assert page1["documents"]["next_cursor"] is not None

    page2 = tree.node_get(
        root_id,
        children_limit=2,
        children_cursor=page1["children"]["next_cursor"],
        docs_limit=3,
        docs_cursor=page1["documents"]["next_cursor"],
    )
    assert [c["id"] for c in page2["children"]["items"]] == [children[2]["id"]]
    assert page2["children"]["truncated"] is False
    assert page2["children"]["next_cursor"] is None
    assert [d["id"] for d in page2["documents"]["items"]] == [docs[2], docs[3]]
    assert page2["documents"]["truncated"] is False
    assert page2["documents"]["next_cursor"] is None
    assert page2["documents"]["items"][1]["role"] == "summary"

    err = expect_error(
        ErrorCode.INVALID_ARGUMENT, tree.node_get, root_id, children_cursor="bad-cursor"
    )
    assert err.details["field"] == "children_cursor"
    err = expect_error(ErrorCode.INVALID_ARGUMENT, tree.node_get, root_id, docs_limit=0)
    assert err.details["field"] == "docs_limit"
    expect_error(ErrorCode.INVALID_ARGUMENT, tree.node_get, root_id, include_archived=1)


def test_archived_nodes_hide_documents_unless_explicitly_requested(tree, root_id, db_path):
    branch = tree.branch_add(root_id, title="Old work")
    doc = tree.doc_create(branch["id"], title="Archive me", content="old")
    doc_id = doc["document"]["id"]
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "UPDATE nodes SET archived_at = ? WHERE id = ?",
            ("2026-01-01T00:00:00.000Z", branch["id"]),
        )

    expect_error(ErrorCode.ARCHIVED, tree.node_get, branch["id"])
    hidden = tree.node_get(root_id)
    assert [c["id"] for c in hidden["children"]["items"]] == []
    expect_error(ErrorCode.ARCHIVED, tree.doc_get, doc_id)
    visible = tree.doc_get(doc_id, include_archived=True)
    assert visible["revision"]["content"] == "old"
    included = tree.node_get(branch["id"], include_archived=True)
    assert included["node"]["archived_at"] is not None
    assert [d["id"] for d in included["documents"]["items"]] == [doc_id]
    expect_error(
        ErrorCode.ARCHIVED,
        tree.doc_revise,
        doc_id,
        base_revision=1,
        title="x",
        content="new",
    )
    expect_error(ErrorCode.ARCHIVED, tree.doc_create, branch["id"], title="new", content="new")
    err = expect_error(ErrorCode.ARCHIVED, tree.branch_add, branch["id"], title="child")
    assert err.details["node_id"] == branch["id"]
    expect_error(ErrorCode.ARCHIVED, tree.leaf_add, branch["id"], title="child")


def test_doc_find_locates_case_insensitive_lines_with_bounded_snippets_and_paging(tree, root_id):
    long_line = "prefix " + "x" * 260 + " alpha tail"
    first = tree.doc_create(
        root_id,
        title="Find guide",
        content="Alpha heading\r\n  spaced    ALPHA   words  \r\n\r\nplain\r\n"
        + long_line
        + "\r\nalpha final alpha\r\n",
        note="before",
    )
    document_id = first["document"]["id"]
    revised = tree.doc_revise(
        document_id,
        base_revision=1,
        title="Find guide revised",
        content="alpha latest only\nsame\nALPHA second\n",
        note="after",
    )

    page = tree.doc_find(
        document_id,
        "  alpha  ",
        revision_no=1,
        start_line=1,
        limit=2,
    )
    assert page["document"] == first["document"]
    assert page["revision"] == first["revision"]
    assert "content" not in page["revision"]
    assert page["latest_revision"] == 2
    assert page["is_latest"] is False
    assert page["query"] == "alpha"
    assert page["start_line"] == 1
    assert page["limit"] == 2
    assert page["total_lines"] == 6
    assert page["total_matches"] == 4
    assert [match["line_no"] for match in page["matches"]] == [1, 2]
    assert page["matches"][0]["snippet"] == "Alpha heading"
    assert page["matches"][1]["snippet"] == "spaced ALPHA words"
    assert page["returned_matches"] == 2
    assert page["omitted_matches"] == 2
    assert page["has_more"] is True
    assert page["next_start_line"] == 3

    tail = tree.doc_find(
        document_id,
        "alpha",
        revision_no=1,
        start_line=page["next_start_line"],
        limit=2,
    )
    assert tail["revision"] == first["revision"]
    assert tail["start_line"] == 3
    assert tail["total_lines"] == 6
    assert tail["total_matches"] == 2
    assert [match["line_no"] for match in tail["matches"]] == [5, 6]
    assert len(tail["matches"][0]["snippet"]) == 200
    assert tail["matches"][0]["snippet"].startswith("…")
    assert tail["matches"][0]["snippet"].endswith("alpha tail")
    assert "alpha" in tail["matches"][0]["snippet"].casefold()
    assert tail["matches"][1]["snippet"] == "alpha final alpha"
    assert tail["returned_matches"] == 2
    assert tail["omitted_matches"] == 0
    assert tail["has_more"] is False
    assert tail["next_start_line"] is None

    latest = tree.doc_find(document_id, "alpha", limit=3)
    assert latest["revision"] == revised["revision"]
    assert latest["latest_revision"] == 2
    assert latest["is_latest"] is True
    assert latest["total_lines"] == 3
    assert latest["total_matches"] == 2
    assert [match["line_no"] for match in latest["matches"]] == [1, 3]
    assert latest["returned_matches"] == 2
    assert latest["omitted_matches"] == 0
    assert latest["has_more"] is False
    assert latest["next_start_line"] is None

    pinned = tree.doc_find(document_id, "alpha", revision_no=1, start_line=6)
    assert pinned["revision"] == first["revision"]
    assert pinned["start_line"] == 6
    assert pinned["total_matches"] == 1
    assert [match["line_no"] for match in pinned["matches"]] == [6]


def test_doc_find_validates_inputs_empty_archived_and_read_only(tree, root_id):
    empty = tree.doc_create(root_id, title="Empty", content="")
    empty_id = empty["document"]["id"]
    found = tree.doc_find(empty_id, "anything")
    assert found["revision"] == empty["revision"]
    assert found["query"] == "anything"
    assert found["matches"] == []
    assert found["start_line"] == 1
    assert found["returned_matches"] == 0
    assert found["total_lines"] == 0
    assert found["total_matches"] == 0
    assert found["omitted_matches"] == 0
    assert found["has_more"] is False
    assert found["next_start_line"] is None
    beyond_empty = expect_error(
        ErrorCode.INVALID_ARGUMENT, tree.doc_find, empty_id, "x", start_line=2
    )
    assert beyond_empty.details["field"] == "start_line"

    created = tree.doc_create(root_id, title="Lines", content="one\ntwo\nthree\n")
    document_id = created["document"]["id"]
    no_match = tree.doc_find(document_id, "absent")
    assert no_match["matches"] == []
    assert no_match["returned_matches"] == 0
    assert no_match["total_matches"] == 0
    assert no_match["has_more"] is False
    assert no_match["next_start_line"] is None

    archived_branch = tree.branch_add(root_id, title="Archived find")
    archived = tree.doc_create(archived_branch["id"], title="Old", content="secret\nkept\n")
    archived_id = archived["document"]["id"]
    tree.branch_archive(archived_branch["id"])
    before = tree.export_snapshot()["data"]

    for bad in ("", "   ", None, 42, True, "two\nlines", "x" * 201):
        invalid = expect_error(ErrorCode.INVALID_ARGUMENT, tree.doc_find, document_id, bad)
        assert invalid.details["field"] == "query"
    for point in ("start_line", "limit"):
        for bad in (
            (0, -1, True, "2", 1.5) if point == "start_line" else (0, -1, 51, False, "2", 2.5)
        ):
            invalid = expect_error(
                ErrorCode.INVALID_ARGUMENT,
                tree.doc_find,
                document_id,
                "two",
                **{point: bad},
            )
            assert invalid.details["field"] == point
    beyond = expect_error(
        ErrorCode.INVALID_ARGUMENT, tree.doc_find, document_id, "two", start_line=4
    )
    assert beyond.details["field"] == "start_line"
    for bad in (0, -1, True, "1"):
        invalid = expect_error(
            ErrorCode.INVALID_ARGUMENT, tree.doc_find, document_id, "two", revision_no=bad
        )
        assert invalid.details["field"] == "revision_no"
    invalid_bool = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.doc_find,
        document_id,
        "two",
        include_archived="yes",
    )
    assert invalid_bool.details["field"] == "include_archived"
    for bad in ("", "not-a-document", 123, True):
        invalid = expect_error(ErrorCode.INVALID_ARGUMENT, tree.doc_find, bad, "two")
        assert invalid.details["field"] == "document_id"

    archived_error = expect_error(ErrorCode.ARCHIVED, tree.doc_find, archived_id, "kept")
    assert archived_error.details == {"node_id": archived_branch["id"]}
    included = tree.doc_find(archived_id, "KEPT", start_line=2, limit=1, include_archived=True)
    assert [match["line_no"] for match in included["matches"]] == [2]
    assert included["matches"][0]["snippet"] == "kept"
    assert included["returned_matches"] == 1

    unknown_document = "00000000-0000-0000-0000-000000000000"
    absent = expect_error(ErrorCode.NOT_FOUND, tree.doc_find, unknown_document, "two")
    assert absent.details == {"entity": "document", "id": unknown_document}
    missing = expect_error(ErrorCode.NOT_FOUND, tree.doc_find, document_id, "two", revision_no=2)
    assert missing.details == {
        "entity": "document_revision",
        "document_id": document_id,
        "revision_no": 2,
    }
    assert tree.export_snapshot()["data"] == before


def test_doc_outline_reads_atx_and_setext_headings_with_bounded_paging(tree, root_id):
    long_heading = "## " + "long " * 50 + "tail"
    lines = [
        "# Intro",
        "",
        "##  Scope  ##",
        "```python",
        "# not a heading",
        "```",
        "   ### Third   level ###  ",
        "####### Too deep",
        "    # indented code",
        "#NoSpace",
        "> # quoted",
        "~~~",
        "# not a heading either",
        "~~~",
        "## Closing \\# kept",
        "## Empty ###",
        "###",
        long_heading,
        "## \u4e2d\u6587\u6807\u9898",
        "Setext",
        "========",
    ]
    first = tree.doc_create(root_id, title="Outline guide", content="\n".join(lines) + "\n")
    document_id = first["document"]["id"]
    revised = tree.doc_revise(
        document_id,
        base_revision=1,
        title="Outline guide revised",
        content="# Latest\r\n\r\n## Second\r\n",
    )

    page = tree.doc_outline(document_id, revision_no=1, limit=2)
    assert page["document"] == first["document"]
    assert page["revision"] == first["revision"]
    assert "content" not in page["revision"]
    assert page["latest_revision"] == 2
    assert page["is_latest"] is False
    assert page["start_line"] == 1
    assert page["limit"] == 2
    assert page["total_lines"] == len(lines)
    assert page["total_headings"] == 9
    assert page["headings"] == [
        {
            "line_no": 1,
            "level": 1,
            "title": "Intro",
            "parent_line_no": None,
            "section_end_line": 19,
        },
        {"line_no": 3, "level": 2, "title": "Scope", "parent_line_no": 1, "section_end_line": 14},
    ]
    assert page["returned_headings"] == 2
    assert page["omitted_headings"] == 7
    assert page["has_more"] is True
    assert page["next_start_line"] == 4

    tail = tree.doc_outline(
        document_id,
        revision_no=1,
        start_line=page["next_start_line"],
        limit=2,
    )
    assert tail["revision"] == first["revision"]
    assert tail["total_headings"] == 7
    assert [heading["line_no"] for heading in tail["headings"]] == [7, 15]
    assert tail["headings"][0] == {
        "line_no": 7,
        "level": 3,
        "title": "Third level",
        "parent_line_no": 3,
        "section_end_line": 14,
    }
    assert tail["headings"][1] == {
        "line_no": 15,
        "level": 2,
        "title": "Closing \\# kept",
        "parent_line_no": 1,
        "section_end_line": 15,
    }
    assert tail["returned_headings"] == 2
    assert tail["omitted_headings"] == 5
    assert tail["has_more"] is True
    assert tail["next_start_line"] == 16

    final = tree.doc_outline(document_id, revision_no=1, start_line=16, limit=10)
    assert final["total_headings"] == 5
    assert [heading["line_no"] for heading in final["headings"]] == [16, 17, 18, 19, 20]
    assert final["headings"][0] == {
        "line_no": 16,
        "level": 2,
        "title": "Empty",
        "parent_line_no": 1,
        "section_end_line": 17,
    }
    assert final["headings"][1] == {
        "line_no": 17,
        "level": 3,
        "title": "",
        "parent_line_no": 16,
        "section_end_line": 17,
    }
    bounded = final["headings"][2]
    assert bounded["level"] == 2
    assert len(bounded["title"]) == 200
    assert bounded["title"].startswith("long long")
    assert bounded["title"].endswith("\u2026")
    assert final["headings"][3] == {
        "line_no": 19,
        "level": 2,
        "title": "\u4e2d\u6587\u6807\u9898",
        "parent_line_no": 1,
        "section_end_line": 19,
    }
    assert final["headings"][4] == {
        "line_no": 20,
        "level": 1,
        "title": "Setext",
        "parent_line_no": None,
        "section_end_line": 21,
    }
    assert final["returned_headings"] == 5
    assert final["omitted_headings"] == 0
    assert final["has_more"] is False
    assert final["next_start_line"] is None

    latest = tree.doc_outline(document_id)
    assert latest["revision"] == revised["revision"]
    assert latest["latest_revision"] == 2
    assert latest["is_latest"] is True
    assert latest["headings"] == [
        {
            "line_no": 1,
            "level": 1,
            "title": "Latest",
            "parent_line_no": None,
            "section_end_line": 3,
        },
        {"line_no": 3, "level": 2, "title": "Second", "parent_line_no": 1, "section_end_line": 3},
    ]
    skipped = tree.doc_create(
        root_id,
        title="Skipped heading levels",
        content="# Top\n### Deep\n## Middle\n#### Leaf\n### Tail\n# Next\n",
    )
    trailing = tree.doc_create(
        root_id,
        title="Trailing logical blank line",
        content="# Top\n\n### Jump\n\n",
    )

    outlined = tree.doc_outline(skipped["document"]["id"])
    assert outlined["total_lines"] == 6
    assert outlined["headings"] == [
        {"line_no": 1, "level": 1, "title": "Top", "parent_line_no": None, "section_end_line": 5},
        {"line_no": 2, "level": 3, "title": "Deep", "parent_line_no": 1, "section_end_line": 2},
        {"line_no": 3, "level": 2, "title": "Middle", "parent_line_no": 1, "section_end_line": 5},
        {"line_no": 4, "level": 4, "title": "Leaf", "parent_line_no": 3, "section_end_line": 4},
        {"line_no": 5, "level": 3, "title": "Tail", "parent_line_no": 3, "section_end_line": 5},
        {"line_no": 6, "level": 1, "title": "Next", "parent_line_no": None, "section_end_line": 6},
    ]

    tail = tree.doc_outline(trailing["document"]["id"])
    assert tail["total_lines"] == 4
    assert tail["headings"] == [
        {"line_no": 1, "level": 1, "title": "Top", "parent_line_no": None, "section_end_line": 4},
        {"line_no": 3, "level": 3, "title": "Jump", "parent_line_no": 1, "section_end_line": 4},
    ]


def test_doc_outline_reads_setext_headings_as_bounded_source_line_previews(tree, root_id):
    long_title = "Long *inline* title " + ("word " * 45) + "tail"
    lines = [
        "Primary title",  # 1
        "=============",  # 2
        "",  # 3
        "  Secondary *emphasized* title  ",  # 4
        "  ---   ",  # 5
        "Intro line one",  # 6
        "Intro line two",  # 7
        "---",  # 8: multi-line paragraphs are deliberately not previewed
        "   == leading equals stay in the title",  # 9
        "===",  # 10: plain paragraph line followed by a valid underline
        "---",  # 11: previous line is an underline, not a title
        "",  # 12
        "- list item",  # 13
        "---",  # 14: list syntax is not a Setext title
        "1. numbered item",  # 15
        "===",  # 16: ordered list syntax is not a Setext title
        "> quoted text",  # 17
        "---",  # 18: blockquote syntax is not a Setext title
        "***",  # 19: thematic break is not a title
        "===",  # 20
        "```text",  # 21
        "not a heading",  # 22
        "===",  # 23: inside a fence
        "```",  # 24
        "still fenced",  # 25
        "~~~",  # 26: closes backtick? no; opens tilde fence only when not fenced
        "inside tilde",  # 27
        "---",  # 28: inside a tilde fence
        "~~~",  # 29
        "    indented code",  # 30
        "===",  # 31: indented code is not a title
        "# ATX wins",  # 32
        "---",  # 33: previous line is already an ATX heading
        "Underlined #title with hash",  # 34
        "-",  # 35: one hyphen is a level-two underline
        long_title,  # 36
        "=" * 9,  # 37
    ]
    created = tree.doc_create(root_id, title="Setext guide", content="\n".join(lines) + "\n")
    document_id = created["document"]["id"]
    before = tree.export_snapshot()["data"]

    outline = tree.doc_outline(document_id, limit=100)
    assert outline["headings"] == [
        {
            "line_no": 1,
            "level": 1,
            "title": "Primary title",
            "parent_line_no": None,
            "section_end_line": 8,
        },
        {
            "line_no": 4,
            "level": 2,
            "title": "Secondary *emphasized* title",
            "parent_line_no": 1,
            "section_end_line": 8,
        },
        {
            "line_no": 9,
            "level": 1,
            "title": "== leading equals stay in the title",
            "parent_line_no": None,
            "section_end_line": 31,
        },
        {
            "line_no": 32,
            "level": 1,
            "title": "ATX wins",
            "parent_line_no": None,
            "section_end_line": 35,
        },
        {
            "line_no": 34,
            "level": 2,
            "title": "Underlined #title with hash",
            "parent_line_no": 32,
            "section_end_line": 35,
        },
        {
            "line_no": 36,
            "level": 1,
            "title": long_title[:199] + "\u2026",
            "parent_line_no": None,
            "section_end_line": 37,
        },
    ]
    assert len(outline["headings"][-1]["title"]) == 200
    assert outline["total_headings"] == 6
    assert outline["total_lines"] == len(lines)

    page = tree.doc_outline(document_id, start_line=4, limit=1)
    assert page["headings"] == [
        {
            "line_no": 4,
            "level": 2,
            "title": "Secondary *emphasized* title",
            "parent_line_no": 1,
            "section_end_line": 8,
        }
    ]
    assert page["returned_headings"] == 1
    assert page["total_headings"] == 5
    assert page["omitted_headings"] == 4
    assert page["has_more"] is True
    assert page["next_start_line"] == 5

    after = tree.doc_outline(document_id, start_line=page["next_start_line"], limit=100)
    assert [heading["line_no"] for heading in after["headings"]] == [9, 32, 34, 36]

    # Starting on an underline line skips that two-line heading rather than
    # rediscovering it from a boundary that is no longer its source line.
    inside = tree.doc_outline(document_id, start_line=5, limit=100)
    assert [heading["line_no"] for heading in inside["headings"]] == [9, 32, 34, 36]
    assert tree.export_snapshot()["data"] == before


def test_doc_outline_validates_inputs_empty_archived_and_is_read_only(tree, root_id):
    empty = tree.doc_create(root_id, title="Empty", content="")
    empty_id = empty["document"]["id"]
    found = tree.doc_outline(empty_id)
    assert found["revision"] == empty["revision"]
    assert found["headings"] == []
    assert found["start_line"] == 1
    assert found["returned_headings"] == 0
    assert found["total_lines"] == 0
    assert found["total_headings"] == 0
    assert found["omitted_headings"] == 0
    assert found["has_more"] is False
    assert found["next_start_line"] is None
    beyond_empty = expect_error(
        ErrorCode.INVALID_ARGUMENT, tree.doc_outline, empty_id, start_line=2
    )
    assert beyond_empty.details["field"] == "start_line"

    created = tree.doc_create(root_id, title="Plain", content="# Kept\nbody\n# Tail\n")
    document_id = created["document"]["id"]
    archived_branch = tree.branch_add(root_id, title="Archived outline")
    archived = tree.doc_create(archived_branch["id"], title="Old", content="# Hidden\n# Shown\n")
    archived_id = archived["document"]["id"]
    tree.branch_archive(archived_branch["id"])
    before = tree.export_snapshot()["data"]

    for point in ("start_line", "limit"):
        for bad in (
            (0, -1, True, "2", 1.5) if point == "start_line" else (0, -1, 101, False, "2", 2.5)
        ):
            invalid = expect_error(
                ErrorCode.INVALID_ARGUMENT,
                tree.doc_outline,
                document_id,
                **{point: bad},
            )
            assert invalid.details["field"] == point
    beyond = expect_error(ErrorCode.INVALID_ARGUMENT, tree.doc_outline, document_id, start_line=4)
    assert beyond.details["field"] == "start_line"
    for bad in (0, -1, True, "1"):
        invalid = expect_error(
            ErrorCode.INVALID_ARGUMENT,
            tree.doc_outline,
            document_id,
            revision_no=bad,
        )
        assert invalid.details["field"] == "revision_no"
    invalid_bool = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.doc_outline,
        document_id,
        include_archived="yes",
    )
    assert invalid_bool.details["field"] == "include_archived"
    for bad in ("", "not-a-document", 123, True):
        invalid = expect_error(ErrorCode.INVALID_ARGUMENT, tree.doc_outline, bad)
        assert invalid.details["field"] == "document_id"

    archived_error = expect_error(ErrorCode.ARCHIVED, tree.doc_outline, archived_id)
    assert archived_error.details == {"node_id": archived_branch["id"]}
    included = tree.doc_outline(archived_id, start_line=2, limit=1, include_archived=True)
    assert included["headings"] == [
        {"line_no": 2, "level": 1, "title": "Shown", "parent_line_no": None, "section_end_line": 2}
    ]
    assert included["returned_headings"] == 1

    unknown_document = "00000000-0000-0000-0000-000000000000"
    absent = expect_error(ErrorCode.NOT_FOUND, tree.doc_outline, unknown_document)
    assert absent.details == {"entity": "document", "id": unknown_document}
    missing = expect_error(ErrorCode.NOT_FOUND, tree.doc_outline, document_id, revision_no=2)
    assert missing.details == {
        "entity": "document_revision",
        "document_id": document_id,
        "revision_no": 2,
    }
    assert tree.export_snapshot()["data"] == before


def test_doc_outline_filters_level_ranges_before_paging_and_keeps_full_section_ends(tree, root_id):
    lines = [
        "# Top",  # 1
        "intro",  # 2
        "## Scope",  # 3
        "### Detail",  # 4
        "#### Deep",  # 5
        "## Close",  # 6
        "### Tail",  # 7
        "# Next",  # 8
    ]
    created = tree.doc_create(root_id, title="Level outline", content="\n".join(lines) + "\n")
    document_id = created["document"]["id"]
    before = tree.export_snapshot()["data"]

    default = tree.doc_outline(document_id, limit=100)
    assert default["min_level"] == 1
    assert default["max_level"] == 6
    assert default["total_headings"] == 7
    assert default["headings"] == [
        {"line_no": 1, "level": 1, "title": "Top", "parent_line_no": None, "section_end_line": 7},
        {"line_no": 3, "level": 2, "title": "Scope", "parent_line_no": 1, "section_end_line": 5},
        {"line_no": 4, "level": 3, "title": "Detail", "parent_line_no": 3, "section_end_line": 5},
        {"line_no": 5, "level": 4, "title": "Deep", "parent_line_no": 4, "section_end_line": 5},
        {"line_no": 6, "level": 2, "title": "Close", "parent_line_no": 1, "section_end_line": 7},
        {"line_no": 7, "level": 3, "title": "Tail", "parent_line_no": 6, "section_end_line": 7},
        {"line_no": 8, "level": 1, "title": "Next", "parent_line_no": None, "section_end_line": 8},
    ]

    # Deep was filtered out, yet Scope and Detail still end before Close.
    # Their ranges come from the complete heading structure, not the match set.
    filtered = tree.doc_outline(document_id, min_level=2, max_level=3, limit=100)
    assert filtered["min_level"] == 2
    assert filtered["max_level"] == 3
    assert filtered["total_lines"] == 8
    assert filtered["total_headings"] == 4
    assert filtered["headings"] == [
        {"line_no": 3, "level": 2, "title": "Scope", "parent_line_no": 1, "section_end_line": 5},
        {"line_no": 4, "level": 3, "title": "Detail", "parent_line_no": 3, "section_end_line": 5},
        {"line_no": 6, "level": 2, "title": "Close", "parent_line_no": 1, "section_end_line": 7},
        {"line_no": 7, "level": 3, "title": "Tail", "parent_line_no": 6, "section_end_line": 7},
    ]

    first = tree.doc_outline(document_id, min_level=2, max_level=3, limit=2)
    assert first["returned_headings"] == 2
    assert first["total_headings"] == 4
    assert first["omitted_headings"] == 2
    assert first["has_more"] is True
    assert first["next_start_line"] == 5
    second = tree.doc_outline(
        document_id,
        start_line=first["next_start_line"],
        min_level=2,
        max_level=3,
        limit=2,
    )
    assert [heading["line_no"] for heading in second["headings"]] == [6, 7]
    assert [heading["section_end_line"] for heading in second["headings"]] == [7, 7]
    assert second["total_headings"] == 2
    assert second["returned_headings"] == 2
    assert second["omitted_headings"] == 0
    assert second["has_more"] is False
    assert second["next_start_line"] is None

    middle = tree.doc_outline(document_id, min_level=3, max_level=4, limit=2)
    assert middle["returned_headings"] == 2
    assert middle["total_headings"] == 3
    assert middle["omitted_headings"] == 1
    assert middle["next_start_line"] == 6
    resume = tree.doc_outline(
        document_id,
        start_line=middle["next_start_line"],
        min_level=3,
        max_level=4,
    )
    assert resume["headings"] == [
        {"line_no": 7, "level": 3, "title": "Tail", "parent_line_no": 6, "section_end_line": 7}
    ]
    assert resume["total_headings"] == 1
    assert resume["has_more"] is False

    # Omitted optional bounds use their defaults; both may also be set together.
    assert tree.doc_outline(document_id, min_level=3)["headings"] == [
        {"line_no": 4, "level": 3, "title": "Detail", "parent_line_no": 3, "section_end_line": 5},
        {"line_no": 5, "level": 4, "title": "Deep", "parent_line_no": 4, "section_end_line": 5},
        {"line_no": 7, "level": 3, "title": "Tail", "parent_line_no": 6, "section_end_line": 7},
    ]
    assert [
        heading["line_no"] for heading in tree.doc_outline(document_id, max_level=2)["headings"]
    ] == [
        1,
        3,
        6,
        8,
    ]
    assert tree.doc_outline(document_id, min_level=1, max_level=1)["total_headings"] == 2
    none = tree.doc_outline(document_id, min_level=5, max_level=6)
    assert none["min_level"] == 5
    assert none["max_level"] == 6
    assert none["headings"] == []
    assert none["returned_headings"] == 0
    assert none["total_headings"] == 0
    assert none["omitted_headings"] == 0
    assert none["has_more"] is False
    assert none["next_start_line"] is None
    assert none["total_lines"] == 8
    assert tree.export_snapshot()["data"] == before


def test_doc_outline_validates_heading_level_bounds_strictly(tree, root_id):
    created = tree.doc_create(root_id, title="Bounds", content="# One\n### Three\n")
    document_id = created["document"]["id"]
    before = tree.export_snapshot()["data"]
    for point in ("min_level", "max_level"):
        for bad in (0, 7, -1, True, "2", 2.5, None):
            invalid = expect_error(
                ErrorCode.INVALID_ARGUMENT,
                tree.doc_outline,
                document_id,
                **{point: bad},
            )
            assert invalid.details["field"] == point
    inverted = expect_error(
        ErrorCode.INVALID_ARGUMENT,
        tree.doc_outline,
        document_id,
        min_level=4,
        max_level=2,
    )
    assert inverted.details["field"] == "min_level"
    assert inverted.details["min_level"] == 4
    assert inverted.details["max_level"] == 2
    assert tree.export_snapshot()["data"] == before


def test_doc_outline_parent_links_follow_full_heading_structure_across_filters_and_pages(
    tree, root_id
):
    lines = [
        "# Root",  # 1
        "intro",  # 2
        "## Scope",  # 3
        "### Detail",  # 4
        "#### Deep",  # 5
        "## Close",  # 6
        "### Tail",  # 7
        "# Next",  # 8
        "Wrapped",  # 9
        "--------",  # 10
    ]
    created = tree.doc_create(root_id, title="Parent links", content="\n".join(lines) + "\n")
    document_id = created["document"]["id"]
    leading = tree.doc_create(
        root_id, title="No parent yet", content="### First\n##### Deep\n# Reset\n"
    )
    before = tree.export_snapshot()["data"]

    def parent_map(result):
        return [(heading["line_no"], heading["parent_line_no"]) for heading in result["headings"]]

    full = tree.doc_outline(document_id, limit=100)
    assert parent_map(full) == [
        (1, None),
        (3, 1),
        (4, 3),
        (5, 4),
        (6, 1),
        (7, 6),
        (8, None),
        (9, 8),
    ]

    filtered = tree.doc_outline(document_id, min_level=2, max_level=3, limit=100)
    assert parent_map(filtered) == [(3, 1), (4, 3), (6, 1), (7, 6), (9, 8)]

    first = tree.doc_outline(document_id, min_level=2, max_level=3, limit=2)
    second = tree.doc_outline(
        document_id,
        start_line=first["next_start_line"],
        min_level=2,
        max_level=3,
        limit=2,
    )
    third = tree.doc_outline(
        document_id,
        start_line=second["next_start_line"],
        min_level=2,
        max_level=3,
        limit=2,
    )
    assert parent_map(first) == [(3, 1), (4, 3)]
    assert parent_map(second) == [(6, 1), (7, 6)]
    assert parent_map(third) == [(9, 8)]
    assert third["next_start_line"] is None

    assert parent_map(tree.doc_outline(leading["document"]["id"])) == [
        (1, None),
        (2, 1),
        (3, None),
    ]
    assert tree.export_snapshot()["data"] == before
