#!/usr/bin/env python3
"""Validate the public documentation index, relative links and source ID counts."""
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs'


def main():
    files = [ROOT / 'README.md', ROOT / 'PROJECT_ARCHITECTURE.md', ROOT / 'MERGE_REPORT.md', ROOT / 'static/ui/images/ASSET_PROVENANCE.md', *sorted(DOCS.glob('*.md')), *sorted((DOCS / 'sprints').glob('*.md'))]
    errors = []
    links = 0
    for file in files:
        if not file.is_file():
            errors.append(f'Missing document: {file.relative_to(ROOT)}')
            continue
        content = file.read_text(encoding='utf-8')
        if content.count('```') % 2:
            errors.append(f'Unclosed code fence: {file.relative_to(ROOT)}')
        for target in re.findall(r'!?\[[^\]]*\]\(([^)\s]+)\)', content):
            parsed = urlsplit(target)
            if parsed.scheme or parsed.netloc or not parsed.path:
                continue
            path = (file.parent / unquote(parsed.path)).resolve()
            if not path.is_relative_to(ROOT) or not path.exists():
                errors.append(f'{file.relative_to(ROOT)}: broken link {target}')
            links += 1
        for source in re.findall(r'`([^`\n]+)`', content):
            if re.fullmatch(r'(?:[A-Za-z_][A-Za-z0-9_.-]*/)+[A-Za-z0-9_.-]+\.py', source):
                if not (ROOT / source).is_file():
                    errors.append(f'{file.relative_to(ROOT)}: missing source file {source}')
    expected = [('requirements.md', 'UC', 23), ('requirements.md', 'US', 44), ('testing.md', 'STC', 36)]
    for name, prefix, count in expected:
        content = (DOCS / name).read_text(encoding='utf-8')
        ids = re.findall(r'^\| (' + prefix + r'-[A-Z0-9-]+) \|', content, re.MULTILINE)
        if len(ids) != count or len(set(ids)) != count:
            errors.append(f'{name}: expected {count} unique {prefix} IDs, found {len(ids)} rows / {len(set(ids))} unique')
    for number in range(1, 10):
        if not (DOCS / 'sprints' / f'{number:02}-sprint.md').is_file():
            errors.append(f'Missing sprint {number}')
    if errors:
        print('\n'.join(errors), file=sys.stderr)
        return 1
    print(f'PASS: {len(files)} Markdown files, {links} relative links, 23 use cases, 44 stories, 36 system cases, 9 sprint pages')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
