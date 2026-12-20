#!/usr/bin/env python3
"""The version is one number everywhere a reader or ComfyUI sees it: pyproject.toml's `version` (what ComfyUI's
manager shows), `__version__` in __init__.py (what the startup line prints), the newest heading of CHANGELOG.md, the
startup line README.md quotes, and, when the checkout has tags, the newest tag v<version> (CI fetches them).
A release's pull request names its version before the tag exists (the tag goes on the merged commit): with
RELEASE_PENDING=1 (check.yml sets it for pull requests and pushes to main) a version newer than every tag passes.

  tools/ci/check-version.py [ROOT]          exit 1 on a mismatch
"""
import os
import re
import subprocess
import sys

root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
VER = r'(\d+\.\d+\.\d+)'


def text(path):
    return open(os.path.join(root, path), encoding='utf-8').read()


def first(pattern, path):
    m = re.search(pattern, text(path), re.M)
    return m.group(1) if m else None


found = {
    'pyproject.toml version': first(r'^version = "' + VER + '"', 'pyproject.toml'),
    '__init__.py __version__': first(r'^__version__ = "' + VER + '"', '__init__.py'),
    'CHANGELOG.md newest heading': first(r'^## ' + VER + r' \(', 'CHANGELOG.md'),
    'README.md startup line': first(r'^ComfyUI-GPU-Offload ' + VER + ': on;', 'README.md'),
}
out = subprocess.run(['git', '-C', root, 'tag', '-l', 'v*'], capture_output=True, text=True).stdout.split()
tags = sorted((t[1:] for t in out if re.fullmatch(r'v' + VER, t)), key=lambda v: [int(x) for x in v.split('.')])
mine = {v for k, v in found.items() if v}
pending = (len(mine) == 1 and tags and os.environ.get('RELEASE_PENDING') == '1' and
           [int(x) for x in next(iter(mine)).split('.')] > [int(x) for x in tags[-1].split('.')])
if tags and pending:
    print(f'release: {next(iter(mine))} is not tagged yet: once merged, git tag -a v{next(iter(mine))} on the merged '
          f'commit and push the tag (newest tag: v{tags[-1]})')
elif tags:
    found['newest tag'] = tags[-1]
problems = [f'{where}: not found' for where, v in found.items() if v is None]
values = {v for v in found.values() if v}
if len(values) > 1:
    problems.append('the version differs: ' + '; '.join(f'{w} {v}' for w, v in found.items()))
print('version: ' + ', '.join(f'{w} {v}' for w, v in found.items())
      + ('' if tags else ' (no tags in this checkout: not compared with one)'))
for p in problems:
    print('MISMATCH', p)
sys.exit(1 if problems else 0)
