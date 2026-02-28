---
name: shipslog
description: This skill should be used when the user says "/shipslog", "update dev journal",
  "journal entry", "push to journal", "run shipslog", or needs to scan all projects,
  synthesize a daily dev journal entry, and push to Google Docs with LinkedIn-ready
  portfolio summaries.
version: 1.0.0
model: sonnet
---

# shipslog — Cross-Project Daily Journal

Scans all active projects, synthesizes a daily journal entry with evolving TLDR, and pushes it to Google Docs. A second Google Doc maintains LinkedIn-ready technical portfolio summaries.

## Setup

Set the `SHIPSLOG_DIR` environment variable to your shipslog install path, or replace `{SHIPSLOG_DIR}` in each command below with the absolute path to your shipslog install directory.

**Key principle**: Python handles I/O (file scanning, Google API calls). You (Claude Code) handle synthesis — you are the LLM doing the writing.

## Procedure

### Step 1: Scan Projects

Run the project scanner:

```bash
python {SHIPSLOG_DIR}/scanner.py
```

Parse the JSON output. Note:
- Which projects have `context.md` updated in the last 7 days (these are "active")
- Any new projects detected
- Total project count and stats

If the scanner fails, troubleshoot the error. Common issues: missing config.json, inaccessible directories.

### Step 2: Read Existing Journal (for TLDR context)

First, check if Google Docs have been initialized:

```bash
python {SHIPSLOG_DIR}/gdocs_client.py read-journal
```

If this fails with "No journal doc ID", run initialization first:

```bash
python {SHIPSLOG_DIR}/gdocs_client.py init
```

This will open a browser for OAuth (first time only), create two Google Docs, and save their IDs to config.json. After init succeeds, re-run read-journal.

The existing journal content gives you context for re-summarizing the TLDR.

### Step 3: Synthesize Journal Entry

Write the journal entry yourself (you are the LLM).

**Same-day re-runs**: If today's date already has an entry in the journal (from Step 2), write a **complete re-summary** of the full day. Incorporate everything from the existing entry plus any new work. The result should read as a single comprehensive daily summary — not an update or follow-up. Never reference that this is a re-run, update, or follow-up. Each entry should stand on its own as the definitive summary of the day. Never use "(Update)" or similar suffixes in titles.

**CRITICAL — Never drop detail**: When re-summarizing, the new entry must be **at least as detailed** as the existing entry. Every specific fact, metric, file name, and decision from the existing entry must be preserved in the new version. Add new work on top — never compress or paraphrase existing detail to make room.

**Past days are immutable**: Only re-summarize today's entry. Never modify entries for previous dates during a regular journal run.

The entry should contain:

**Title line**: `## YYYY-MM-DD — [Descriptive Title]`
- The title should capture the day's main themes across all active projects
- Example: "GEO Optimization Sprint & API Pipeline Hardening"

**Entry TLDR**: `**TLDR**: [1-2 sentences summarizing the day]`

**Plain-language narrative**: `**What happened today**: [1-2 paragraphs]`
- Written for a non-technical audience
- No jargon, no code references, no file paths
- Think "what would I tell a friend or manager who asked what I worked on today?"

**Per-project sections**: For each project with context.md updated in the last 7 days:
```
### [Project Name] ([path])
- Status: [one-line status from context]
- Changes: [what changed, from Recent Changes section]
- Key decisions: [if any]
- Next steps: [from context]
```

**CRITICAL — Project formatting consistency**:
- **Project names must be human-readable Title Case**, not raw folder names
- **Changes sections must be full, flowing sentences with complete details**
- **Include specific numbers, file names, and technical details** from the context
- **Write in past tense with active verbs** (implemented, created, fixed, built)
- **Each bullet should be 1-3 sentences** with complete information, not fragments

**New projects detected**: List any newly discovered projects, or "None".

### Step 4: Synthesize Overall TLDR

Write an updated overall TLDR (2-3 sentences) that covers the current state of ALL active work across projects. This replaces the previous TLDR in the doc — it should always reflect the latest state, not just today's changes.

### Step 5: Synthesize LinkedIn Summaries

Write the LinkedIn portfolio document with hybrid ordering (recency + impressiveness).

**Ordering Strategy**:
1. **Primary sort**: Order by `context_last_updated` date (newest first)
2. **Secondary sort**: Within each date tier, order by impressiveness score:
   - +3 points: Production-ready/Published
   - +2 points: Novel/creative solution
   - +2 points: Scale/Complexity (large datasets, comprehensive tests, multi-phase workflow)

**"About" section draft**: A paragraph summarizing your overall work — tools, technologies, focus areas. Written in third person professional tone.

**Per-project highlights**: For each active project with meaningful progress, ordered by recency + impressiveness:
- 1-2 bullet points, LinkedIn-appropriate language
- Emphasize skills/tools used
- Frame as accomplishments: "Built X with Y, achieving Z"

Include a `Last updated: YYYY-MM-DD` line at the top.

### Step 6: Push to Google Docs

Write the synthesized content to temp files, then push:

1. Write the journal entry to `{SHIPSLOG_DIR}/tmp_entry.md`
2. Write the TLDR to `{SHIPSLOG_DIR}/tmp_tldr.md`
3. Write the LinkedIn content to `{SHIPSLOG_DIR}/tmp_linkedin.md`
4. Push the journal (use today's date in YYYY-MM-DD format):

```bash
python {SHIPSLOG_DIR}/gdocs_client.py update-journal --entry-file {SHIPSLOG_DIR}/tmp_entry.md --tldr-file {SHIPSLOG_DIR}/tmp_tldr.md --date YYYY-MM-DD
```

5. Push the LinkedIn doc:

```bash
python {SHIPSLOG_DIR}/gdocs_client.py update-linkedin --content-file {SHIPSLOG_DIR}/tmp_linkedin.md
```

6. Clean up temp files after successful push.

### Step 7: Confirm

Report to the user:
- The journal entry title + TLDR
- Number of active projects included
- Any new projects detected
- Links to the Google Docs:
  - Journal: `https://docs.google.com/document/d/{journal_doc_id}/edit`
  - LinkedIn: `https://docs.google.com/document/d/{linkedin_doc_id}/edit`
  (Read doc IDs from `{SHIPSLOG_DIR}/config.json`)

## Guidelines

- Only include projects with `context.md` updated in the last 7 days in per-project sections
- The TLDR should evolve — it's a living summary, not a copy of today's entry
- LinkedIn content should be cumulative — include all notable projects, not just today's active ones
- Keep the plain-language narrative genuinely accessible. Use "built", "fixed", "improved", "set up" rather than "implemented", "refactored", "deployed"
- If there are no active projects (no context.md updated recently), say so and skip the entry. Don't fabricate activity.
- If this is the first run, the journal and LinkedIn docs will be mostly boilerplate — that's fine, it bootstraps the system
