"""
Dev Journal Google Docs CLI wrapper.
Thin CLI that imports from the bundled google_docs_client and handles
dev_journal-specific operations.

Usage:
    python gdocs_client.py init                                    -- Create both Google Docs, save IDs to config.json
    python gdocs_client.py read-journal                            -- Read current journal doc content
    python gdocs_client.py update-journal --entry-file F --tldr-file F --date YYYY-MM-DD  -- Upsert entry for date
    python gdocs_client.py update-linkedin --content-file F        -- Replace LinkedIn doc content
"""

import argparse
import json
import os
import sys

# Add local lib to path so we can import the bundled client
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lib'))
from google_docs_client import GoogleDocsClient

from format_utils import parse_markdown, build_formatting_requests


SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(SCRIPT_DIR, 'config.json')

# Section markers used in the journal doc for TLDR replacement
TLDR_MARKER = 'TLDR'


def load_config():
    with open(CONFIG_PATH, 'r') as f:
        return json.load(f)


def save_config(config):
    with open(CONFIG_PATH, 'w') as f:
        json.dump(config, f, indent=2)
        f.write('\n')


def get_client(config):
    client = GoogleDocsClient(config['credentials_path'], config['token_path'])
    client.authenticate()
    return client


def cmd_init(args):
    """Create both Google Docs and save their IDs to config.json."""
    config = load_config()
    client = get_client(config)

    journal_title = config.get('journal_doc_title', 'Dev Journal')
    linkedin_title = config.get('linkedin_doc_title', 'Technical Portfolio \u2014 LinkedIn Ready')

    created = False

    if not config.get('journal_doc_id'):
        doc_id = client.create_doc(journal_title)
        config['journal_doc_id'] = doc_id
        print(f"Created journal doc: {doc_id}")

        # Set up initial structure with TLDR section markers
        initial_content = (
            "## TLDR \u2014 Current Focus\n"
            "<!-- SECTION:TLDR -->\n"
            "No entries yet. Run /shipslog to generate your first entry.\n"
            "<!-- /SECTION:TLDR -->\n"
            "\n---\n\n"
        )
        client.prepend_content(doc_id, initial_content)
        created = True
    else:
        print(f"Journal doc already exists: {config['journal_doc_id']}")

    if not config.get('linkedin_doc_id'):
        doc_id = client.create_doc(linkedin_title)
        config['linkedin_doc_id'] = doc_id
        print(f"Created LinkedIn doc: {doc_id}")

        initial_content = (
            "Last updated: (pending first /shipslog run)\n\n"
            "Run /shipslog to generate your technical portfolio summaries.\n"
        )
        client.prepend_content(doc_id, initial_content)
        created = True
    else:
        print(f"LinkedIn doc already exists: {config['linkedin_doc_id']}")

    if created:
        save_config(config)
        print("Config updated with doc IDs.")

    print("Done.")


def cmd_read_journal(args):
    """Read and print the current journal doc content."""
    config = load_config()
    if not config.get('journal_doc_id'):
        print("ERROR: No journal doc ID. Run 'init' first.", file=sys.stderr)
        sys.exit(1)

    # Force UTF-8 encoding for stdout to handle Unicode from Google Docs (Windows safe)
    sys.stdout.reconfigure(encoding='utf-8')

    client = get_client(config)
    content = client.read_doc(config['journal_doc_id'])
    print(content)


def cmd_update_journal(args):
    """Upsert a journal entry for the given date. Replaces if date exists, prepends if new."""
    config = load_config()
    if not config.get('journal_doc_id'):
        print("ERROR: No journal doc ID. Run 'init' first.", file=sys.stderr)
        sys.exit(1)

    client = get_client(config)
    doc_id = config['journal_doc_id']
    date = args.date

    # Read entry content from file
    with open(args.entry_file, 'r', encoding='utf-8') as f:
        entry_content = f.read()

    # Update TLDR section if tldr file provided
    if args.tldr_file:
        with open(args.tldr_file, 'r', encoding='utf-8') as f:
            tldr_content = f.read()
        try:
            # Parse markdown to get clean text for insertion
            clean_tldr, tldr_directives = parse_markdown(tldr_content)
            section_start = client.replace_section(doc_id, TLDR_MARKER, clean_tldr + '\n')
            # Apply formatting with correct length (includes the trailing '\n')
            fmt_requests = build_formatting_requests(tldr_directives, section_start, len(clean_tldr) + 1)
            client.apply_formatting(doc_id, fmt_requests)
        except ValueError as e:
            print(f"WARNING: Could not update TLDR section: {e}", file=sys.stderr)
            print("TLDR section markers may be missing from the doc.", file=sys.stderr)

    # Wrap entry with date markers (markers are added here, not in the temp file)
    date_marker = f'DATE:{date}'
    wrapped_entry_md = (
        f'<!-- SECTION:{date_marker} -->\n'
        f'{entry_content}\n'
        f'<!-- /SECTION:{date_marker} -->'
    )
    # Parse the full wrapped entry (markers + content) to get clean text + directives
    clean_wrapped, wrapped_directives = parse_markdown(wrapped_entry_md)

    # Check if this date already has an entry
    doc_text = client.read_doc(doc_id)
    start_marker = f'<!-- SECTION:{date_marker} -->'
    end_marker = f'<!-- /SECTION:{date_marker} -->'

    if start_marker in doc_text and end_marker in doc_text:
        # Same-day re-run: replace the existing date section in-place
        try:
            clean_entry, entry_directives = parse_markdown(entry_content)
            section_start = client.replace_section(doc_id, date_marker, clean_entry + '\n')
            # Apply formatting with correct length (includes the trailing '\n')
            fmt_requests = build_formatting_requests(entry_directives, section_start, len(clean_entry) + 1)
            client.apply_formatting(doc_id, fmt_requests)
            print(f"Journal entry for {date} replaced in doc {doc_id}")
            return
        except ValueError as e:
            print(f"WARNING: Could not replace date section: {e}", file=sys.stderr)
            print("Falling back to prepend.", file=sys.stderr)

    # New date: prepend after the TLDR/--- separator
    tldr_end_marker = '<!-- /SECTION:TLDR -->'
    marker_pos = doc_text.find(tldr_end_marker)

    if marker_pos != -1:
        separator_pos = doc_text.find('---', marker_pos)
        if separator_pos != -1:
            doc = client.docs_service.documents().get(documentId=doc_id).execute()
            char_count = 0
            insert_index = None

            for element in doc.get('body', {}).get('content', []):
                if 'paragraph' in element:
                    para_text = ''
                    for part in element['paragraph'].get('elements', []):
                        if 'textRun' in part:
                            para_text += part['textRun']['content']

                    if '---' in para_text and char_count >= marker_pos:
                        insert_index = element['endIndex']
                        break

                    char_count += len(para_text)
                else:
                    start = element.get('startIndex', 0)
                    end = element.get('endIndex', 0)
                    char_count += (end - start)

            if insert_index:
                insert_text = '\n' + clean_wrapped + '\n'
                requests = [
                    {
                        'insertText': {
                            'location': {'index': insert_index},
                            'text': insert_text,
                        }
                    }
                ]
                client.docs_service.documents().batchUpdate(
                    documentId=doc_id,
                    body={'requests': requests},
                ).execute()
                # Apply formatting — offset by insert_index + 1 for the leading '\n'
                fmt_requests = build_formatting_requests(wrapped_directives, insert_index + 1, len(clean_wrapped))
                client.apply_formatting(doc_id, fmt_requests)
                print(f"Journal entry for {date} prepended to doc {doc_id}")
                return

    # Fallback: just prepend at the top
    clean_fallback = clean_wrapped + '\n---\n'
    client.prepend_content(doc_id, clean_fallback)
    # Apply formatting at index 1 (start of doc body)
    fmt_requests = build_formatting_requests(wrapped_directives, 1, len(clean_wrapped))
    client.apply_formatting(doc_id, fmt_requests)
    print(f"Journal entry for {date} prepended to doc {doc_id} (fallback mode)")


def cmd_update_linkedin(args):
    """Replace the LinkedIn doc content entirely."""
    config = load_config()
    if not config.get('linkedin_doc_id'):
        print("ERROR: No LinkedIn doc ID. Run 'init' first.", file=sys.stderr)
        sys.exit(1)

    client = get_client(config)

    with open(args.content_file, 'r', encoding='utf-8') as f:
        content = f.read()

    client.replace_all_content(config['linkedin_doc_id'], content)
    print(f"LinkedIn doc updated: {config['linkedin_doc_id']}")


def main():
    # Force UTF-8 encoding for stdout and stderr (Windows safe)
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')

    parser = argparse.ArgumentParser(description='Dev Journal Google Docs CLI')
    subparsers = parser.add_subparsers(dest='command', required=True)

    # init
    subparsers.add_parser('init', help='Create Google Docs and save IDs')

    # read-journal
    subparsers.add_parser('read-journal', help='Read current journal doc')

    # update-journal
    uj = subparsers.add_parser('update-journal', help='Upsert journal entry for a date')
    uj.add_argument('--entry-file', required=True, help='Path to entry markdown file')
    uj.add_argument('--tldr-file', required=True, help='Path to TLDR markdown file')
    uj.add_argument('--date', required=True, help='Entry date in YYYY-MM-DD format')

    # update-linkedin
    ul = subparsers.add_parser('update-linkedin', help='Replace LinkedIn doc content')
    ul.add_argument('--content-file', required=True, help='Path to LinkedIn content markdown file')

    args = parser.parse_args()

    if args.command == 'init':
        cmd_init(args)
    elif args.command == 'read-journal':
        cmd_read_journal(args)
    elif args.command == 'update-journal':
        cmd_update_journal(args)
    elif args.command == 'update-linkedin':
        cmd_update_linkedin(args)


if __name__ == '__main__':
    main()
