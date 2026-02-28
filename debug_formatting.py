"""
Debug tool to inspect actual formatting in Google Docs.

Queries the Google Docs API to reveal the true formatting state of text,
including fontSize, bold, foregroundColor for each text segment.

Usage:
    python debug_formatting.py                           -- Inspect entire journal doc
    python debug_formatting.py --date 2026-02-10        -- Focus on specific date entry
    python debug_formatting.py --range 1000-2000        -- Inspect specific character range
"""

import argparse
import json
import os
import sys
from datetime import datetime

# Add local lib to path so we can import the bundled client
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lib'))
from google_docs_client import GoogleDocsClient

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(SCRIPT_DIR, 'config.json')


def load_config():
    with open(CONFIG_PATH, 'r') as f:
        return json.load(f)


def get_client(config):
    client = GoogleDocsClient(config['credentials_path'], config['token_path'])
    client.authenticate()
    return client


def format_color(rgb_color):
    """Convert Google Docs RGB color to hex string."""
    if not rgb_color:
        return "#000000"
    r = int(rgb_color.get('red', 0) * 255)
    g = int(rgb_color.get('green', 0) * 255)
    b = int(rgb_color.get('blue', 0) * 255)
    return f"#{r:02x}{g:02x}{b:02x}"


def format_size(size_obj):
    """Extract font size in points."""
    if not size_obj:
        return "default"
    magnitude = size_obj.get('magnitude', 11)
    unit = size_obj.get('unit', 'PT')
    return f"{magnitude}{unit.lower()}"


def analyze_formatting(doc_id, client, start_char=None, end_char=None, date_filter=None):
    """
    Query the document and analyze actual formatting for each text segment.

    Args:
        doc_id: Google Doc ID
        client: Authenticated GoogleDocsClient
        start_char: Optional start character index to focus analysis
        end_char: Optional end character index to focus analysis
        date_filter: Optional date string (YYYY-MM-DD) to focus on specific entry
    """
    # Force UTF-8 for console output
    sys.stdout.reconfigure(encoding='utf-8')

    # Get full document structure with textStyle data
    doc = client.docs_service.documents().get(documentId=doc_id).execute()

    print("=" * 80)
    print(f"FORMATTING ANALYSIS: {doc.get('title', 'Untitled')}")
    print(f"Document ID: {doc_id}")
    print(f"Analysis time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 80)
    print()

    # If date filter, find the date section first
    if date_filter:
        doc_text = client.read_doc(doc_id)
        date_marker = f'<!-- SECTION:DATE:{date_filter} -->'
        end_marker = f'<!-- /SECTION:DATE:{date_filter} -->'

        if date_marker not in doc_text or end_marker not in doc_text:
            print(f"ERROR: Date {date_filter} not found in document")
            return

        start_pos = doc_text.find(date_marker)
        end_pos = doc_text.find(end_marker) + len(end_marker)

        print(f"Filtering to date section: {date_filter}")
        print(f"Section text position: {start_pos} - {end_pos}")
        print()

        # Map text positions to actual character indices (approximate)
        # This is a simplification - for exact mapping we'd need to walk the doc structure
        start_char = start_pos
        end_char = end_pos

    # Walk through document content
    body = doc.get('body', {})
    content = body.get('content', [])

    issues_found = []
    total_segments = 0

    for element in content:
        if 'paragraph' in element:
            para = element['paragraph']
            para_style = para.get('paragraphStyle', {})
            named_style = para_style.get('namedStyleType', 'NORMAL_TEXT')

            for text_element in para.get('elements', []):
                if 'textRun' not in text_element:
                    continue

                text_run = text_element['textRun']
                content_text = text_run.get('content', '')
                start_idx = text_element.get('startIndex', 0)
                end_idx = text_element.get('endIndex', 0)

                # Apply range filter if specified
                if start_char is not None and end_idx < start_char:
                    continue
                if end_char is not None and start_idx > end_char:
                    continue

                # Get text style
                text_style = text_run.get('textStyle', {})
                font_size = format_size(text_style.get('fontSize'))
                bold = text_style.get('bold', False)
                fg_color_obj = text_style.get('foregroundColor', {}).get('color', {}).get('rgbColor', {})
                fg_color = format_color(fg_color_obj)

                # Determine expected formatting based on paragraph style
                expected_size = "11pt"
                expected_bold = False
                expected_color = "#000000"

                if named_style == 'HEADING_2':
                    expected_size = "16pt"  # Google Docs default H2 size
                    expected_bold = True
                    expected_color = "#1a73e8"  # Google Blue
                elif named_style == 'HEADING_3':
                    expected_size = "14pt"  # Google Docs default H3 size
                    expected_bold = True

                # Check for issues
                is_issue = False
                issue_notes = []

                # Check for tiny text (likely inherited from markers)
                if font_size in ['1pt', '6pt'] and '<!--' not in content_text:
                    is_issue = True
                    issue_notes.append(f"TINY FONT: {font_size} (should be {expected_size})")

                # Check for unexpected bold
                if bold != expected_bold and named_style == 'NORMAL_TEXT':
                    is_issue = True
                    issue_notes.append(f"BOLD: {bold} (should be {expected_bold})")

                # Check for white text (hidden) when not a marker
                if fg_color == "#ffffff" and '<!--' not in content_text and content_text.strip():
                    is_issue = True
                    issue_notes.append(f"INVISIBLE: white text on white background")

                # Display segment
                total_segments += 1
                text_preview = content_text[:60].replace('\n', '\\n')
                if len(content_text) > 60:
                    text_preview += '...'

                status = '✗ ISSUE' if is_issue else '✓'

                if is_issue or (start_char is not None or date_filter is not None):
                    # Show more detail when filtering or when there's an issue
                    print(f"[{start_idx:5d}-{end_idx:5d}] {status} \"{text_preview}\"")
                    print(f"  Style: {named_style}")
                    print(f"  fontSize: {font_size}, bold: {bold}, color: {fg_color}")
                    if issue_notes:
                        for note in issue_notes:
                            print(f"  ⚠ {note}")
                        issues_found.append({
                            'range': (start_idx, end_idx),
                            'text': text_preview,
                            'issues': issue_notes,
                            'actual': {'size': font_size, 'bold': bold, 'color': fg_color},
                            'expected': {'size': expected_size, 'bold': expected_bold, 'color': expected_color}
                        })
                    print()

    # Summary
    print("=" * 80)
    print("SUMMARY")
    print("=" * 80)
    print(f"Total text segments analyzed: {total_segments}")
    print(f"Issues found: {len(issues_found)}")

    if issues_found:
        print()
        print("ISSUE DETAILS:")
        for i, issue in enumerate(issues_found, 1):
            print(f"\n{i}. Range {issue['range'][0]}-{issue['range'][1]}: \"{issue['text']}\"")
            for note in issue['issues']:
                print(f"   {note}")
            print(f"   Actual: {issue['actual']}")
            print(f"   Expected: {issue['expected']}")
    else:
        print("\n✓ No formatting issues detected!")

    print()


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')

    parser = argparse.ArgumentParser(description='Inspect Google Docs formatting')
    parser.add_argument('--date', help='Filter to specific date entry (YYYY-MM-DD)')
    parser.add_argument('--range', help='Character range to inspect (e.g., "1000-2000")')

    args = parser.parse_args()

    # Parse range if provided
    start_char = None
    end_char = None
    if args.range:
        try:
            parts = args.range.split('-')
            start_char = int(parts[0])
            end_char = int(parts[1])
        except (ValueError, IndexError):
            print("ERROR: Range must be in format START-END (e.g., 1000-2000)", file=sys.stderr)
            sys.exit(1)

    # Load config and authenticate
    config = load_config()
    if not config.get('journal_doc_id'):
        print("ERROR: No journal doc ID in config. Run 'python gdocs_client.py init' first.", file=sys.stderr)
        sys.exit(1)

    client = get_client(config)
    doc_id = config['journal_doc_id']

    # Analyze formatting
    analyze_formatting(doc_id, client, start_char, end_char, args.date)


if __name__ == '__main__':
    main()
