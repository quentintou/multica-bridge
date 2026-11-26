"""Unit tests for multica_bridge."""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import patch

import multica_bridge as mb
import pytest

WORKSPACES = [
    {"id": "ws-1", "name": "Client Agency", "slug": "agency"},
    {"id": "ws-2", "name": "Media Studio", "slug": "studio"},
]


def test_resolve_workspace_by_slug_and_name() -> None:
    assert mb.resolve_workspace("studio", WORKSPACES)["id"] == "ws-2"
    assert mb.resolve_workspace("Client Agency", WORKSPACES)["id"] == "ws-1"
    with pytest.raises(mb.BridgeError):
        mb.resolve_workspace("unknown", WORKSPACES)


def test_build_brief_and_voice_output() -> None:
    def fake_run(
        args: list[str], *, workspace_id: str | None = None, expect_json: bool = True
    ) -> Any:
        if args == ["workspace", "list"]:
            return WORKSPACES
        if args == ["issue", "list"] and workspace_id == "ws-1":
            return {
                "issues": [
                    {
                        "id": "i1",
                        "identifier": "AGY-12",
                        "title": "Client Proposal Deck",
                        "status": "in_review",
                    }
                ]
            }
        if args == ["issue", "list"] and workspace_id == "ws-2":
            return {
                "issues": [
                    {
                        "id": "i2",
                        "identifier": "MED-14",
                        "title": "Product Launch Short",
                        "status": "production",
                    }
                ]
            }
        if args == ["agent", "list"]:
            return [{"name": "Coordinator"}]
        if args == ["runtime", "list"]:
            return [{"name": "Claude Code", "status": "online"}]
        if args == ["autopilot", "list"]:
            return (
                {"autopilots": [{"id": "ap-1", "title": "Nightly Brief"}]}
                if workspace_id == "ws-2"
                else {"autopilots": []}
            )
        if args == ["inbox", "count"]:
            return {"unread": 1 if workspace_id == "ws-1" else 0}
        return {}

    with patch.object(mb, "run_multica", side_effect=fake_run):
        brief = mb.build_brief()
        assert brief["total_workspaces"] == 2
        assert brief["total_unread_inbox"] == 1
        assert brief["attention_count"] == 2
        voice = mb.format_brief_voice(brief)
        assert "AGY-12 [in_review]: Client Proposal Deck" in voice
        assert "MED-14 [production]: Product Launch Short" in voice


def test_comment_with_steer_and_status(capsys: pytest.CaptureFixture[str]) -> None:
    calls: list[tuple[list[str], str | None]] = []

    def fake_run(
        args: list[str], *, workspace_id: str | None = None, expect_json: bool = True
    ) -> Any:
        calls.append((args, workspace_id))
        if args == ["workspace", "list"]:
            return WORKSPACES
        if args == ["issue", "list"] and workspace_id == "ws-2":
            return {
                "issues": [
                    {
                        "id": "uuid-med14",
                        "identifier": "MED-14",
                        "title": "Product Launch Short",
                        "status": "in_review",
                    }
                ]
            }
        if args == ["issue", "list"]:
            return {"issues": []}
        if args[:3] == ["issue", "comment", "add"]:
            return {"id": "c-1"}
        if args[:2] == ["issue", "status"]:
            return "ok"
        return {}

    with patch.object(mb, "run_multica", side_effect=fake_run):
        rc = mb.main(
            [
                "comment",
                "MED-14",
                "--body",
                "Approved, ship it",
                "--steer-active",
                "--status",
                "production",
                "--voice",
            ]
        )
        assert rc == 0
        out = capsys.readouterr().out
        assert (
            "Commented on MED-14 (steered active run) and moved to production." in out
        )
        assert any("--steer-active" in c[0] for c in calls)


def test_issues_json_filter(capsys: pytest.CaptureFixture[str]) -> None:
    def fake_run(
        args: list[str], *, workspace_id: str | None = None, expect_json: bool = True
    ) -> Any:
        if args == ["workspace", "list"]:
            return WORKSPACES
        if args == ["issue", "list"] and workspace_id == "ws-1":
            return {
                "issues": [
                    {
                        "id": "i1",
                        "identifier": "AGY-12",
                        "title": "Client Proposal Deck",
                        "status": "in_review",
                    }
                ]
            }
        return {"issues": []}

    with patch.object(mb, "run_multica", side_effect=fake_run):
        rc = mb.main(["issues", "--status", "in_review"])
        assert rc == 0
        parsed = json.loads(capsys.readouterr().out)
        assert len(parsed) == 1
        assert parsed[0]["identifier"] == "AGY-12"
