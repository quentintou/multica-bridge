# multica-bridge

![The Voice-Controlled, Sovereign AI Crew Architecture](docs/architecture-diagram.png)

> Full architecture article on X: [How I'm Building a Voice-Controlled, Open-Source AI Crew From My iPhone](https://x.com/quentin_t/status/2125882634320392372) · [Demo video](https://x.com/quentin_t/status/2125882687898464533)


A tiny, zero-dependency Python CLI + headless Zeron plugin that connects **Zeron iOS Voice** (or any local coding agent CLI: Claude Code, Codex, Hermes, Pi, OpenCode) to all your **Multica** workspaces.

Instead of asking a voice model to juggle raw workspace UUIDs and verbose JSON payloads, `multica-bridge` resolves workspaces by name, locates tickets across workspaces by short ID (`MED-14`, `AGY-12`, `PRD-08`), and returns concise `--voice` briefs ready to be read aloud in 10 seconds.

## Features

- **Multi-workspace brief (`brief --voice`)**: Consolidated inbox counts, tasks awaiting human review, active autopilots, and online runtimes across every workspace.
- **Short-ID resolution**: Run `show MED-14`, `comment MED-14`, or `status MED-14 done` without specifying a workspace UUID.
- **Live run steering**: Pass `--steer-active` on `comment` to inject voice feedback directly into a running Multica agent turn (`v0.13+`).
- **Headless Zeron plugin**: Includes `zeron-plugin-multica-bridge/` (`service.luau`) exposing 5 native tools to Zeron chat and iOS Voice sessions.
- **Zero dependencies**: Standard-library Python 3.10+ wrapping the official local `multica` CLI.

## Quick Install

```bash
git clone https://github.com/quentintou/multica-bridge.git
cd multica-bridge
chmod +x multica_bridge.py
mkdir -p ~/.local/bin
ln -sf "$PWD/multica_bridge.py" ~/.local/bin/multica-bridge
```

Make sure the official `multica` CLI is installed and authenticated (`multica login` or Multica Desktop running).

## Usage

```bash
# Consolidated brief across all workspaces (spoken-friendly)
multica-bridge brief --voice

# List issues awaiting human review
multica-bridge issues --status in_review --voice

# Inspect one issue + its 5 most recent comments
multica-bridge show MED-14 --voice

# Create and assign a task to an agent, squad, or human teammate
multica-bridge create --workspace studio \
  --title "Product Launch Short" \
  --assignee "Video Squad" --voice

# Approve and steer an active agent run in one shot
multica-bridge comment MED-14 \
  --body "Voiceover approved. Start production." \
  --steer-active --status production --voice

# Inspect active autopilots and squads
multica-bridge autopilots --voice
multica-bridge squads --voice
```

## Optional: Install the Headless Zeron Plugin

1. Copy `zeron.luau` from any existing Zeron plugin SDK into `zeron-plugin-multica-bridge/`.
2. In Zeron Desktop, open **Settings → Plugins → Install…** and select `zeron-plugin-multica-bridge/`.
3. Approve the permissions (`service`, `commands: multica-bridge`, `tools`).

## Agent Skill

Copy `SKILL.md` into `~/.agents/skills/multica-bridge/SKILL.md` (or your agent's skills directory) so Claude Code, Codex, Hermes, Pi, or Zeron Voice immediately know how to query and steer your Multica workspaces.

## Tests

```bash
pytest -q
```

## License

MIT — built with Claude Code as part of an open-source multi-human, multi-agent workflow (`Multica + Zeron + Hermes + Hindsight`).
