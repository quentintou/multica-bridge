# Zeron Plugin — Multica Bridge

Headless Zeron plugin that exposes your local Multica workspaces, issues, squads, and autopilots directly to Zeron chat and iOS Voice agents.

## Prerequisites

1. Multica CLI authenticated locally (`multica login` or Multica Desktop running).
2. `multica-bridge` executable installed on your `PATH` (for example `~/.local/bin/multica-bridge`).

## Install in Zeron

1. Open Zeron Desktop → **Settings → Plugins → Install…**
2. Select this folder (`zeron-plugin-multica-bridge`).
3. Approve the permissions (`service`, `commands: multica-bridge`, `tools`).

## Exposed Agent Tools

- `multica_brief` — Consolidated status across all workspaces (`--voice` supported).
- `multica_show_issue` — Details and recent comments for an issue (`MED-14`, `AGY-12`, etc.).
- `multica_create_issue` — Create and assign a task to an agent, squad, or human teammate.
- `multica_comment_issue` — Comment, steer an active run (`--steer-active`), or advance status.
- `multica_list_autopilots` — Inspect active scheduled/webhook autopilots.
