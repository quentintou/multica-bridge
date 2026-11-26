---
name: multica-bridge
description: >
  Operate multiple Multica workspaces from Zeron (including iOS Codex Voice)
  or any local agent CLI via `multica-bridge`. Use when asked for a status
  brief across workspaces, to inspect or create an issue, to approve a step,
  or to steer a live running agent.
---

# Multica Bridge (Zeron Voice & Agents → Multica)

Use `multica-bridge` to read and steer Multica workspaces without handling raw workspace UUIDs or verbose JSON.

## Core Commands

- Consolidated multi-workspace brief:
  `multica-bridge brief --voice`
- List filtered issues:
  `multica-bridge issues [--workspace agency|studio|product] [--status in_review] --voice`
- Inspect an issue and its recent comments:
  `multica-bridge show MED-14 --voice`
- Create and assign a task (human, agent, or squad):
  `multica-bridge create --workspace studio --title "..." --assignee "Video Squad" --voice`
- Comment, steer a live running agent, and optionally advance status:
  `multica-bridge comment MED-14 --body "Approved, start production." [--steer-active] [--status production] --voice`
- List autopilots and squads:
  `multica-bridge autopilots --voice`
  `multica-bridge squads --voice`

## Voice Mode Guidelines

1. Always prefer `--voice` when replying aloud, then summarize in 2–3 natural sentences.
2. Execute read-only commands (`brief`, `issues`, `show`, `autopilots`, `squads`) directly.
3. Confirm the target issue or workspace in one short sentence before triggering paid or external-facing runs if the request is ambiguous.
