#!/usr/bin/env python3
"""Minimal Zeron <-> Multica bridge CLI for voice and agent orchestration.

Wraps the local Multica CLI across all workspaces so a voice agent (such as
Zeron iOS Codex Voice) or any local coding agent can query inbox status,
inspect issues, create tasks, steer active runs, and inspect autopilots
without juggling workspace UUIDs or verbose JSON.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

DEFAULT_MAC_MULTICA_BIN = Path(
    "/Applications/Multica.app/Contents/Resources/app.asar.unpacked/resources/bin/multica"
)
DEFAULT_DESKTOP_PROFILE = "desktop-multica.myagents.run"  # ancien Multica cloud (desktop-api.multica.ai) plus utilisé depuis le 15/12/2026
ATTENTION_STATUSES = ("in_review", "blocked", "in_progress", "production")


class BridgeError(RuntimeError):
    """Raised when the underlying Multica CLI fails or cannot be resolved."""


def find_multica_bin() -> str:
    """Resolve the Multica CLI executable path."""
    env_bin = os.environ.get("MULTICA_BIN")
    if env_bin and Path(env_bin).exists():
        return env_bin
    on_path = shutil.which("multica")
    if on_path:
        return on_path
    if DEFAULT_MAC_MULTICA_BIN.exists():
        return str(DEFAULT_MAC_MULTICA_BIN)
    raise BridgeError(
        "Multica CLI not found. Install Multica Desktop or set MULTICA_BIN."
    )


def detect_profile() -> str | None:
    """Resolve the active Multica CLI profile."""
    if "MULTICA_PROFILE" in os.environ:
        val = os.environ["MULTICA_PROFILE"].strip()
        return val or None
    desktop_dir = Path.home() / ".multica" / "profiles" / DEFAULT_DESKTOP_PROFILE
    if desktop_dir.is_dir():
        return DEFAULT_DESKTOP_PROFILE
    return None


def run_multica(
    args: list[str],
    *,
    workspace_id: str | None = None,
    expect_json: bool = True,
) -> Any:
    """Execute the Multica CLI and parse its output."""
    cmd: list[str] = [find_multica_bin()]
    profile = detect_profile()
    if profile:
        cmd.extend(["--profile", profile])
    if workspace_id:
        cmd.extend(["--workspace-id", workspace_id])
    cmd.extend(args)
    if expect_json and "--output" not in args:
        cmd.extend(["--output", "json"])

    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        msg = (proc.stderr or proc.stdout or f"exit code {proc.returncode}").strip()
        raise BridgeError(msg)

    raw = proc.stdout.strip()
    if not expect_json:
        return raw
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise BridgeError(f"Invalid JSON from multica: {raw[:200]}") from exc


def list_workspaces() -> list[dict[str, Any]]:
    data = run_multica(["workspace", "list"])
    return data if isinstance(data, list) else []


def resolve_workspace(query: str, workspaces: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Match a workspace by id, slug, or case-insensitive name."""
    pool = workspaces if workspaces is not None else list_workspaces()
    needle = query.strip().lower()
    for ws in pool:
        if (
            str(ws.get("id", "")).lower() == needle
            or str(ws.get("slug", "")).lower() == needle
            or str(ws.get("name", "")).lower() == needle
        ):
            return ws
    for ws in pool:
        if needle in str(ws.get("name", "")).lower() or needle in str(ws.get("slug", "")).lower():
            return ws
    available = ", ".join(f"{w.get('name')} ({w.get('slug')})" for w in pool)
    raise BridgeError(f"Workspace '{query}' not found. Available: {available}")


def extract_issues(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        items = payload.get("issues")
        if isinstance(items, list):
            return items
    return []


def resolve_issue_across_workspaces(
    identifier: str,
    workspace_hint: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Find an issue by identifier (e.g. MED-14, AGY-12) or UUID across workspaces."""
    workspaces = list_workspaces()
    if workspace_hint:
        candidates = [resolve_workspace(workspace_hint, workspaces)]
    else:
        candidates = workspaces

    needle = identifier.strip().lower()
    for ws in candidates:
        wid = str(ws["id"])
        issues = extract_issues(run_multica(["issue", "list"], workspace_id=wid))
        for issue in issues:
            ident = str(issue.get("identifier", "")).lower()
            iid = str(issue.get("id", "")).lower()
            if needle in (ident, iid):
                return ws, issue
    raise BridgeError(f"Issue '{identifier}' not found in checked workspaces.")


def build_brief(workspace_filter: str | None = None) -> dict[str, Any]:
    """Gather a consolidated multi-workspace operational brief."""
    workspaces = list_workspaces()
    if workspace_filter:
        workspaces = [resolve_workspace(workspace_filter, workspaces)]

    summary_workspaces: list[dict[str, Any]] = []
    total_unread = 0
    attention_items: list[dict[str, Any]] = []

    for ws in workspaces:
        wid = str(ws["id"])
        issues = extract_issues(run_multica(["issue", "list"], workspace_id=wid))
        agents_raw = run_multica(["agent", "list"], workspace_id=wid)
        agents = agents_raw if isinstance(agents_raw, list) else []
        runtimes_raw = run_multica(["runtime", "list"], workspace_id=wid)
        runtimes = runtimes_raw if isinstance(runtimes_raw, list) else []
        autos_raw = run_multica(["autopilot", "list"], workspace_id=wid)
        autos = (
            autos_raw.get("autopilots", [])
            if isinstance(autos_raw, dict)
            else (autos_raw if isinstance(autos_raw, list) else [])
        )
        inbox = run_multica(["inbox", "count"], workspace_id=wid)
        unread = int(inbox.get("unread", 0)) if isinstance(inbox, dict) else 0
        total_unread += unread

        online_runtimes = [r.get("name") for r in runtimes if r.get("status") == "online"]
        ws_attention = [
            {
                "workspace": ws.get("name"),
                "workspace_slug": ws.get("slug"),
                "identifier": i.get("identifier"),
                "title": i.get("title"),
                "status": i.get("status"),
            }
            for i in issues
            if str(i.get("status", "")).lower() in ATTENTION_STATUSES
        ]
        attention_items.extend(ws_attention)

        summary_workspaces.append(
            {
                "id": wid,
                "name": ws.get("name"),
                "slug": ws.get("slug"),
                "unread_inbox": unread,
                "agents": [a.get("name") for a in agents],
                "online_runtimes": len(online_runtimes),
                "total_runtimes": len(runtimes),
                "autopilots": len(autos),
                "active_issues": len(
                    [i for i in issues if str(i.get("status", "")).lower() not in ("done", "cancelled")]
                ),
                "attention": ws_attention,
            }
        )

    return {
        "total_workspaces": len(summary_workspaces),
        "total_unread_inbox": total_unread,
        "attention_count": len(attention_items),
        "attention": attention_items,
        "workspaces": summary_workspaces,
    }


def format_brief_voice(brief: dict[str, Any]) -> str:
    """Format the operational brief as concise spoken-friendly plain text."""
    lines: list[str] = []
    lines.append(
        f"Multica brief across {brief['total_workspaces']} workspace(s): "
        f"{brief['total_unread_inbox']} unread inbox item(s), "
        f"{brief['attention_count']} active or review task(s)."
    )
    for ws in brief["workspaces"]:
        lines.append(
            f"- {ws['name']} ({ws['slug']}): {ws['active_issues']} open, "
            f"{ws['autopilots']} autopilot(s), {ws['online_runtimes']} runtime(s) online."
        )
        for item in ws["attention"][:4]:
            lines.append(f"  * {item['identifier']} [{item['status']}]: {item['title']}")
    return "\n".join(lines)


def cmd_brief(args: argparse.Namespace) -> int:
    brief = build_brief(args.workspace)
    if args.voice:
        print(format_brief_voice(brief))
    else:
        print(json.dumps(brief, ensure_ascii=False, indent=2))
    return 0


def cmd_issues(args: argparse.Namespace) -> int:
    workspaces = (
        [resolve_workspace(args.workspace)] if args.workspace else list_workspaces()
    )
    results: list[dict[str, Any]] = []
    for ws in workspaces:
        wid = str(ws["id"])
        issues = extract_issues(run_multica(["issue", "list"], workspace_id=wid))
        for issue in issues:
            status = str(issue.get("status", "")).lower()
            if args.status and status != args.status.strip().lower():
                continue
            results.append(
                {
                    "workspace": ws.get("name"),
                    "workspace_slug": ws.get("slug"),
                    "id": issue.get("id"),
                    "identifier": issue.get("identifier"),
                    "title": issue.get("title"),
                    "status": issue.get("status"),
                }
            )
    results = results[: args.limit]
    if args.voice:
        if not results:
            print("No matching issues.")
            return 0
        for r in results:
            print(f"{r['identifier']} ({r['workspace_slug']}, {r['status']}): {r['title']}")
    else:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    ws, issue = resolve_issue_across_workspaces(args.identifier, args.workspace)
    wid = str(ws["id"])
    iid = str(issue["id"])
    detail = run_multica(["issue", "get", iid], workspace_id=wid)
    comments_raw = run_multica(["issue", "comment", "list", iid], workspace_id=wid)
    comments = comments_raw if isinstance(comments_raw, list) else comments_raw.get("comments", [])
    payload = {
        "workspace": {"id": wid, "name": ws.get("name"), "slug": ws.get("slug")},
        "issue": detail,
        "recent_comments": comments[-5:] if isinstance(comments, list) else [],
    }
    if args.voice:
        print(
            f"{detail.get('identifier')} in {ws.get('name')} [{detail.get('status')}]: "
            f"{detail.get('title')}"
        )
        desc = str(detail.get("description") or "").strip()
        if desc:
            print(f"Summary: {desc[:280]}")
        for c in payload["recent_comments"]:
            body = str(c.get("content") or c.get("body") or "").strip().replace("\n", " ")
            print(f"- Comment: {body[:200]}")
    else:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def cmd_create(args: argparse.Namespace) -> int:
    ws = resolve_workspace(args.workspace)
    wid = str(ws["id"])
    cli_args: list[str] = ["issue", "create", "--title", args.title]
    if args.description:
        cli_args.extend(["--description", args.description])
    if args.assignee:
        cli_args.extend(["--assignee", args.assignee])
    if args.status:
        cli_args.extend(["--status", args.status])
    if args.project:
        projects_raw = run_multica(["project", "list"], workspace_id=wid)
        projects = projects_raw if isinstance(projects_raw, list) else []
        needle = args.project.strip().lower()
        match = next(
            (
                p
                for p in projects
                if needle in (str(p.get("id", "")).lower(), str(p.get("title", "")).lower(), str(p.get("name", "")).lower())
                or needle in str(p.get("title", "") or p.get("name", "")).lower()
            ),
            None,
        )
        if not match:
            raise BridgeError(f"Project '{args.project}' not found in workspace {ws.get('name')}.")
        cli_args.extend(["--project", str(match["id"])])

    created = run_multica(cli_args, workspace_id=wid)
    if args.voice:
        print(
            f"Created {created.get('identifier')} in {ws.get('name')}: "
            f"{created.get('title')} [{created.get('status')}]"
        )
    else:
        print(json.dumps(created, ensure_ascii=False, indent=2))
    return 0


def cmd_comment(args: argparse.Namespace) -> int:
    ws, issue = resolve_issue_across_workspaces(args.identifier, args.workspace)
    wid = str(ws["id"])
    iid = str(issue["id"])
    cli_args = ["issue", "comment", "add", iid, "--content", args.body]
    if args.steer_active:
        cli_args.append("--steer-active")
    comment_res = run_multica(cli_args, workspace_id=wid)

    status_res: Any = None
    if args.status:
        st_args = ["issue", "status", iid, args.status]
        if args.no_start:
            st_args.append("--no-start")
        status_res = run_multica(st_args, workspace_id=wid, expect_json=False)

    out = {
        "workspace": ws.get("slug"),
        "identifier": issue.get("identifier"),
        "comment": comment_res,
        "status_change": status_res,
    }
    if args.voice:
        extra = f" and moved to {args.status}" if args.status else ""
        steer = " (steered active run)" if args.steer_active else ""
        print(f"Commented on {issue.get('identifier')}{steer}{extra}.")
    else:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    ws, issue = resolve_issue_across_workspaces(args.identifier, args.workspace)
    wid = str(ws["id"])
    iid = str(issue["id"])
    cli_args = ["issue", "status", iid, args.status_key]
    if args.no_start:
        cli_args.append("--no-start")
    res = run_multica(cli_args, workspace_id=wid, expect_json=False)
    if args.voice:
        print(f"Moved {issue.get('identifier')} to {args.status_key}.")
    else:
        print(
            json.dumps(
                {
                    "workspace": ws.get("slug"),
                    "identifier": issue.get("identifier"),
                    "status": args.status_key,
                    "output": res,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    return 0


def cmd_autopilots(args: argparse.Namespace) -> int:
    workspaces = (
        [resolve_workspace(args.workspace)] if args.workspace else list_workspaces()
    )
    items: list[dict[str, Any]] = []
    for ws in workspaces:
        wid = str(ws["id"])
        raw = run_multica(["autopilot", "list"], workspace_id=wid)
        autos = raw.get("autopilots", []) if isinstance(raw, dict) else (raw if isinstance(raw, list) else [])
        for a in autos:
            items.append(
                {
                    "workspace": ws.get("name"),
                    "workspace_slug": ws.get("slug"),
                    "id": a.get("id"),
                    "title": a.get("title"),
                    "mode": a.get("execution_mode") or a.get("mode"),
                    "status": a.get("status"),
                }
            )
    if args.voice:
        if not items:
            print("No autopilots configured.")
            return 0
        for a in items:
            print(f"{a['title']} ({a['workspace_slug']}, {a['mode']}, {a['status']}) [{a['id']}]")
    else:
        print(json.dumps(items, ensure_ascii=False, indent=2))
    return 0


def cmd_squads(args: argparse.Namespace) -> int:
    workspaces = (
        [resolve_workspace(args.workspace)] if args.workspace else list_workspaces()
    )
    out: list[dict[str, Any]] = []
    for ws in workspaces:
        wid = str(ws["id"])
        agents = run_multica(["agent", "list"], workspace_id=wid)
        squads = run_multica(["squad", "list"], workspace_id=wid)
        out.append(
            {
                "workspace": ws.get("name"),
                "workspace_slug": ws.get("slug"),
                "agents": [a.get("name") for a in agents] if isinstance(agents, list) else [],
                "squads": [s.get("name") for s in squads] if isinstance(squads, list) else [],
            }
        )
    if args.voice:
        for row in out:
            print(
                f"{row['workspace']}: agents={', '.join(row['agents']) or 'none'}; "
                f"squads={', '.join(row['squads']) or 'none'}"
            )
    else:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="multica-bridge",
        description="Voice- and agent-friendly bridge from Zeron to Multica workspaces.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_brief = sub.add_parser("brief", help="Consolidated status across all workspaces")
    p_brief.add_argument("--workspace", help="Filter to one workspace (slug, name, or UUID)")
    p_brief.add_argument("--voice", action="store_true", help="Concise spoken-friendly output")
    p_brief.set_defaults(func=cmd_brief)

    p_issues = sub.add_parser("issues", help="List issues across workspaces")
    p_issues.add_argument("--workspace", help="Filter to one workspace")
    p_issues.add_argument("--status", help="Filter by status key (e.g. in_review, todo)")
    p_issues.add_argument("--limit", type=int, default=20, help="Max issues to return")
    p_issues.add_argument("--voice", action="store_true", help="Concise spoken-friendly output")
    p_issues.set_defaults(func=cmd_issues)

    p_show = sub.add_parser("show", help="Show one issue and its recent comments")
    p_show.add_argument("identifier", help="Issue identifier (e.g. MED-14, AGY-12) or UUID")
    p_show.add_argument("--workspace", help="Optional workspace hint")
    p_show.add_argument("--voice", action="store_true", help="Concise spoken-friendly output")
    p_show.set_defaults(func=cmd_show)

    p_create = sub.add_parser("create", help="Create a new Multica issue")
    p_create.add_argument("--workspace", required=True, help="Target workspace (slug or name)")
    p_create.add_argument("--title", required=True, help="Issue title")
    p_create.add_argument("--description", help="Issue description")
    p_create.add_argument("--assignee", help="Member, agent, or squad name")
    p_create.add_argument("--project", help="Project name or UUID")
    p_create.add_argument("--status", help="Initial status key (e.g. todo, backlog)")
    p_create.add_argument("--voice", action="store_true", help="Concise spoken-friendly output")
    p_create.set_defaults(func=cmd_create)

    p_comment = sub.add_parser("comment", help="Add a comment (and optionally steer or move status)")
    p_comment.add_argument("identifier", help="Issue identifier (e.g. MED-14, AGY-12) or UUID")
    p_comment.add_argument("--body", required=True, help="Comment text")
    p_comment.add_argument("--workspace", help="Optional workspace hint")
    p_comment.add_argument(
        "--steer-active",
        action="store_true",
        help="Inject comment into an active running agent turn",
    )
    p_comment.add_argument("--status", help="Optional new status key after commenting")
    p_comment.add_argument("--no-start", action="store_true", help="Do not auto-start run on status change")
    p_comment.add_argument("--voice", action="store_true", help="Concise spoken-friendly output")
    p_comment.set_defaults(func=cmd_comment)

    p_status = sub.add_parser("status", help="Change an issue status")
    p_status.add_argument("identifier", help="Issue identifier (e.g. MED-14, AGY-12) or UUID")
    p_status.add_argument("status_key", help="Target status key (e.g. todo, in_review, done)")
    p_status.add_argument("--workspace", help="Optional workspace hint")
    p_status.add_argument("--no-start", action="store_true", help="Change status without starting a run")
    p_status.add_argument("--voice", action="store_true", help="Concise spoken-friendly output")
    p_status.set_defaults(func=cmd_status)

    p_auto = sub.add_parser("autopilots", help="List autopilots across workspaces")
    p_auto.add_argument("--workspace", help="Filter to one workspace")
    p_auto.add_argument("--voice", action="store_true", help="Concise spoken-friendly output")
    p_auto.set_defaults(func=cmd_autopilots)

    p_squads = sub.add_parser("squads", help="List agents and squads across workspaces")
    p_squads.add_argument("--workspace", help="Filter to one workspace")
    p_squads.add_argument("--voice", action="store_true", help="Concise spoken-friendly output")
    p_squads.set_defaults(func=cmd_squads)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except BridgeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
