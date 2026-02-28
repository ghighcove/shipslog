![shipslog hero](assets/hero.jpg)

# shipslog

> A captain keeps a log. So should you.

Auto-journals your daily AI/dev work. Scans your project context files, asks Claude to
synthesize what you built, and pushes a long-form entry + LinkedIn-ready brief to Google Docs.

## What you get

- Long-form daily journal entry (Google Doc, updated daily)
- LinkedIn-ready brief (separate doc, always current)
- "New projects detected" surfacing
- Runs unattended overnight via Task Scheduler or cron

## Requirements

- [Claude Code](https://claude.ai/code) (free tier works)
- Google account + GCP project (Docs + Drive APIs)
- Projects with `tasks/context.md` files

## Quick Start

1. Clone: `git clone https://github.com/ghighcove/shipslog`
2. `cp config.example.json config.json` and fill in your values
3. `python gdocs_client.py init` — creates your Google Docs, triggers OAuth
4. `python scanner.py` — verify it finds your projects
5. Copy `skill/SKILL.md` → `~/.claude/skills/shipslog/SKILL.md`
6. Set `SHIPSLOG_DIR` to your install path (or edit `{SHIPSLOG_DIR}` in the skill file)
7. Run `/shipslog` in Claude Code

→ See [SETUP.md](SETUP.md) for the full GCP OAuth walkthrough

## How it works

shipslog uses a simple convention: if a project has a `tasks/context.md` file updated in the
last 7 days, it's "active" and gets included in the journal. The context file is typically
maintained by Claude Code's `/save-context` skill — but any markdown file works.

Claude Code reads these context files and synthesizes a journal entry: a plain-language
narrative of what you actually built, per-project status, and an evolving TLDR. It pushes
the result to Google Docs so you always have a persistent, searchable record.

## Config reference

```json
{
  "project_roots": ["~/projects", "~/code"],
  "journal_doc_id": "...",
  "linkedin_doc_id": "...",
  "journal_doc_title": "Dev Journal — Your Name",
  "linkedin_doc_title": "Technical Portfolio — LinkedIn Ready",
  "credentials_path": "path/to/credentials.json",
  "token_path": ".auth/token.json"
}
```

## Running unattended

Schedule `python gdocs_client.py` via Task Scheduler (Windows) or cron (Linux/macOS) —
but note that Claude Code synthesis requires an active session. The scanner and doc-push
scripts are fully unattended; the synthesis step runs in Claude Code.

## License

MIT
