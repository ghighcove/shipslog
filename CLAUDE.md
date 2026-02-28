# shipslog (dev_journal)

Cross-project daily journal system that scans all active projects, synthesizes journal entries, and pushes to Google Docs. Includes LinkedIn-ready portfolio summaries.

## Architecture

- **Python handles I/O**: `scanner.py` discovers projects, `gdocs_client.py` manages Google Docs
- **Claude Code handles synthesis**: The `/shipslog` skill orchestrates everything — LLM writes the entries
- **Google Docs client**: Bundled in `lib/google_docs_client.py`

## Key Files

| File | Purpose |
|------|---------|
| `config.json` | Project roots, Google Doc IDs, auth paths (git-ignored) |
| `config.example.json` | Template — copy to `config.json` and fill in values |
| `scanner.py` | Discover projects, read context.md, output JSON |
| `gdocs_client.py` | CLI wrapper for Google Docs operations |
| `lib/google_docs_client.py` | Bundled Google Docs/Drive API client |
| `.state/known_projects.json` | Tracks previously seen projects (for new detection) |
| `.auth/token.json` | OAuth token (Docs/Drive scopes, git-ignored) |

## Auth

- GCP credentials path set in `config.json` → `credentials_path`
- Token auto-saved to `config.json` → `token_path` (default: `.auth/token.json`)
- First run triggers browser OAuth flow
- See SETUP.md for full walkthrough

## Running

- `/shipslog` — the primary entry point (Claude Code skill)
- `python scanner.py` — scan projects and output JSON
- `python gdocs_client.py init` — create Google Docs (first time)
- `python gdocs_client.py read-journal` — read current journal content

## Known Issues & Rules

- **Google Docs bold body text**: Paragraph style reset MUST run before text style reset in `format_utils.py`. If body text goes bold, run `python debug_formatting.py --date YYYY-MM-DD` to diagnose.
