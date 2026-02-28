"""
Project scanner for Dev Journal.
Discovers projects across configured roots, reads context.md files,
and outputs structured JSON to stdout.
"""

__version__ = "1.1.0"

import argparse
import json
import os
import sys
from datetime import datetime, timezone


def load_config(config_path=None):
    if config_path is None:
        config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'config.json')
    with open(config_path, 'r') as f:
        return json.load(f)


def load_known_projects(state_path):
    if os.path.exists(state_path):
        with open(state_path, 'r') as f:
            return json.load(f)
    return []


def save_known_projects(state_path, projects):
    os.makedirs(os.path.dirname(state_path), exist_ok=True)
    with open(state_path, 'w') as f:
        json.dump(sorted(set(projects)), f, indent=2)


def read_file_safe(path, max_lines=None):
    """Read a file, optionally limiting to max_lines. Returns None if file doesn't exist."""
    if not os.path.exists(path):
        return None
    try:
        with open(path, 'r', encoding='utf-8', errors='replace') as f:
            if max_lines:
                lines = []
                for i, line in enumerate(f):
                    if i >= max_lines:
                        break
                    lines.append(line)
                return ''.join(lines)
            return f.read()
    except (PermissionError, OSError):
        return None


def get_file_mtime(path):
    """Get file modification time as ISO date string."""
    try:
        mtime = os.path.getmtime(path)
        return datetime.fromtimestamp(mtime).strftime('%Y-%m-%d')
    except OSError:
        return None


def is_project_dir(path):
    """Check if a directory looks like a project (has tasks/context.md or CLAUDE.md)."""
    return (
        os.path.isfile(os.path.join(path, 'tasks', 'context.md'))
        or os.path.isfile(os.path.join(path, 'CLAUDE.md'))
    )


def scan_root(root_path):
    """Scan a root directory for projects. Checks direct children and one level deeper."""
    projects = []

    if not os.path.isdir(root_path):
        return projects

    try:
        entries = os.listdir(root_path)
    except PermissionError:
        return projects

    for entry in entries:
        child = os.path.join(root_path, entry)
        if not os.path.isdir(child):
            continue

        # Skip hidden directories and common non-project dirs
        if entry.startswith('.') or entry in ('node_modules', '__pycache__', '.git', 'venv', '.venv'):
            continue

        if is_project_dir(child):
            projects.append(child)

        # Check one level deeper (for patterns like skillslab/seo-for-llms-skill/)
        try:
            sub_entries = os.listdir(child)
        except PermissionError:
            continue

        for sub_entry in sub_entries:
            grandchild = os.path.join(child, sub_entry)
            if not os.path.isdir(grandchild):
                continue
            if sub_entry.startswith('.') or sub_entry in ('node_modules', '__pycache__', '.git', 'venv', '.venv'):
                continue
            if is_project_dir(grandchild):
                projects.append(grandchild)

    return projects


def build_project_info(project_path):
    """Build info dict for a single project."""
    context_path = os.path.join(project_path, 'tasks', 'context.md')
    claude_md_path = os.path.join(project_path, 'CLAUDE.md')

    has_context = os.path.isfile(context_path)
    has_claude_md = os.path.isfile(claude_md_path)

    info = {
        'name': os.path.basename(project_path),
        'path': project_path,
        'has_context': has_context,
        'context_last_updated': get_file_mtime(context_path) if has_context else None,
        'context_content': read_file_safe(context_path) if has_context else None,
        'has_claude_md': has_claude_md,
        'claude_md_summary': read_file_safe(claude_md_path, max_lines=20) if has_claude_md else None,
    }

    return info


def main():
    parser = argparse.ArgumentParser(description='Scan projects for Dev Journal')
    parser.add_argument('--config', default=None, help='Path to config JSON (default: config.json in script dir)')
    args = parser.parse_args()

    config = load_config(args.config)
    script_dir = os.path.dirname(os.path.abspath(__file__))

    # State file name derived from config path to avoid cross-profile conflicts
    if args.config:
        state_suffix = os.path.splitext(os.path.basename(args.config))[0]
    else:
        state_suffix = 'known_projects'
    state_path = os.path.join(script_dir, '.state', f'{state_suffix}.json')

    known_projects = load_known_projects(state_path)

    # Discover all projects
    all_project_paths = []
    for root in config['project_roots']:
        all_project_paths.extend(scan_root(root))

    # Deduplicate by normalizing paths
    seen = set()
    unique_paths = []
    for p in all_project_paths:
        normalized = os.path.normpath(p).lower()
        if normalized not in seen:
            seen.add(normalized)
            unique_paths.append(os.path.normpath(p))

    # Build project info
    projects = [build_project_info(p) for p in unique_paths]

    # Sort: projects with context first (by last updated desc), then alphabetically
    projects.sort(key=lambda p: (
        not p['has_context'],
        -(datetime.strptime(p['context_last_updated'], '%Y-%m-%d').timestamp()
          if p['context_last_updated'] else 0),
        p['name'].lower(),
    ))

    # Identify new projects
    known_normalized = {os.path.normpath(k).lower() for k in known_projects}
    new_projects = [
        p['path'] for p in projects
        if os.path.normpath(p['path']).lower() not in known_normalized
    ]

    # Update known projects
    all_paths = [p['path'] for p in projects]
    save_known_projects(state_path, all_paths)

    # Stats
    with_context = sum(1 for p in projects if p['has_context'])

    result = {
        'scan_date': datetime.now().strftime('%Y-%m-%d'),
        'projects': projects,
        'new_projects': new_projects,
        'stats': {
            'total_scanned': len(projects),
            'with_context': with_context,
            'new_since_last': len(new_projects),
        },
    }

    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
