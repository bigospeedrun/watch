#!/usr/bin/env python3
"""Private copies of the sources behind the Lean Verified rows (Nil, 2026-12-28; task b7bd2500).

A row pins a public repo and a commit. When the author deletes the repo, nobody can rerun the row. This job keeps one git
bundle per source repo in ~/nil/bigospeedrun-evidence-bundles, with the commits that a row pins (and the pinned solution
dependencies from the row's receipt), and manifest.json with rows, commits and SHA-256. It runs every day from the systemd
user timer bigospeedrun-evidence-bundles.timer and copies only commits that no bundle has yet.

- Data only: git fetch into a bare repo over https. No checkout, hook, submodule, LFS file or build. Nothing is published.
- The names come from strangers: a repo URL, commit or receipt path that does not match its pattern is refused.
- Each source file in the commit must have the SHA-256 of the row's receipt.
- A new bundle takes the place of an old one only after it was restored alone into an empty repo and has every commit of the
  old one. The job never deletes a bundle, also when the source repo is gone.
- Limits, before the fetch (GitHub's size) and after it (the real size): MAX_REPO, MAX_TOTAL, MIN_FREE.

evidence-bundles.local.json (ignored by git): last_ok, the last run that could decide about every row; problems, one line per
row that has no copy because of a limit, a source that is gone (404) or a wrong file. Those rows do not fail the run. Dead-man
items: evidence-bundles (no good run for 50 h) and evidence-source (each problem, once).
"""
import fcntl
import hashlib
import io
import json
import os
import re
import resource
import shutil
import subprocess
import sys
import tempfile
import zipfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STATE = 'evidence-bundles.local.json'
OUT = Path.home() / 'nil/bigospeedrun-evidence-bundles'
SITE = 'repos/bigospeedrun/site/contents/data/'
MB = 2**20
MAX_REPO = 700 * MB          # one new source repo
MAX_TOTAL = 3 * 1024 * MB    # all bundles
MIN_FREE = 20 * 1024 * MB    # free disk that must stay
REPO_URL = re.compile(r'https://github\.com/([A-Za-z0-9][A-Za-z0-9-]*)/([A-Za-z0-9._-]+?)(?:\.git)?/?')
SHA = re.compile(r'[0-9a-f]{40}')
RECEIPT = re.compile(r'sources/[A-Za-z0-9][A-Za-z0-9._-]*\.json')
REFS = 'refs/archive/*:refs/archive/*'
# git's text for a fetch that fails because of the source itself, so it fails again every day: a problem of the row, not of the run.
BAD_SOURCE = {'not our ref': 'its commit is gone from the source {}', 'died of signal 25': 'a file of the source {} is over the size limit',
              'fsck error': 'git refuses a malformed object in the history of {}'}
GIT = ['/usr/bin/git', '-c', 'protocol.allow=never', '-c', 'core.hooksPath=/dev/null', '-c', 'fetch.recurseSubmodules=false',
       '-c', 'fetch.fsckObjects=true', '-c', 'http.followRedirects=initial', '-c', 'credential.helper=']


class Problem(Exception):
    """Why a row has no copy: for the lead, not a failed run."""


def github(path, raw=False):
    """A GitHub GET. None when it does not exist."""
    out = subprocess.run(['gh', 'api', '-X', 'GET', path, *(['-H', 'Accept: application/vnd.github.raw'] if raw else [])],
                         capture_output=True, timeout=300)
    if out.returncode:
        if b'HTTP 404' in out.stderr:
            return None
        raise RuntimeError('GitHub read failed: ' + path)
    return out.stdout


def size_of(owner, repo):
    """GitHub's size of the repo in bytes, or None when it is gone."""
    data = github(f'repos/{owner}/{repo}')
    return None if data is None else json.loads(data)['size'] * 1024


def source_url(owner, repo):
    return f'https://github.com/{owner}/{repo}.git'


def git(repo, *args, protocol=None, timeout=900):
    """One git command without the user's configuration. No file it writes can be over 2 * MAX_REPO."""
    env = {'PATH': '/usr/bin:/bin', 'HOME': str(repo), 'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': os.devnull,
           'GIT_TERMINAL_PROMPT': '0', 'GIT_LFS_SKIP_SMUDGE': '1', 'LC_ALL': 'C'}
    allow = ['-c', f'protocol.{protocol}.allow=always'] if protocol else []
    out = subprocess.run([*GIT, *allow, '-C', str(repo), *args], env=env, timeout=timeout, capture_output=True,
                         preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (2 * MAX_REPO,) * 2))
    if out.returncode:
        raise RuntimeError(f'git {args[0]} failed: ' + out.stderr.decode('utf-8', 'replace').strip()[-300:])
    return out.stdout


def write(path, data):
    part = path.with_name(path.name + '.tmp')
    part.write_text(json.dumps(data, indent=2, sort_keys=True) + '\n')
    part.replace(path)


def short(key):
    """direct-issue-94:<hash of the submission> -> direct-issue-94"""
    return key.split(':')[0]


def parse_source(url, commit):
    match = REPO_URL.fullmatch(url or '')
    if not match or not SHA.fullmatch(commit or ''):
        raise Problem('the source is not a GitHub repo with a full commit id')
    return match.groups()


def receipt_of(path):
    """(file hashes, source folder, dependencies) of a row, from its proof artifact on the site."""
    if not RECEIPT.fullmatch(path or ''):
        raise Problem('the row has no receipt')
    data = github(SITE + path[:-5] + '.zip', raw=True)
    if data is None:
        raise Problem('the proof artifact is not on the site')
    inner = zipfile.ZipFile(io.BytesIO(zipfile.ZipFile(io.BytesIO(data)).read('proof-artifact.zip')))
    receipt = json.loads(inner.read('receipt.json')) if 'receipt.json' in inner.namelist() else {}
    folder = (receipt.get('request') or {}).get('source_subdir') or (receipt.get('profile') or {}).get('source_subdir') or ''
    return json.loads(inner.read('source-sha256.json')), folder.strip('/'), receipt.get('solution_dependencies') or []


def check_files(bare, commit, hashes, folder, dependencies):
    """Each file of the receipt has its SHA-256 in the commit. A file of a dependency is not in it."""
    tree = {}
    paths = [f'{folder}/{name}' if folder else name for name in hashes]
    for start in range(0, len(paths), 1000):  # only these paths: a small tree can list to billions of files
        for entry in git(bare, '--literal-pathspecs', 'ls-tree', '-z', commit, '--', *paths[start:start + 1000]).split(b'\0'):
            if entry and entry.split()[1] == b'blob':
                meta, path = entry.split(b'\t', 1)
                tree[path.decode('utf-8', 'replace')] = meta.split()[2].decode()
    match = 0
    for name, want in hashes.items():
        path = f'{folder}/{name}' if folder else name
        if path in tree:
            if hashlib.sha256(git(bare, 'cat-file', 'blob', tree[path])).hexdigest() != want:
                raise Problem('a source file differs from the receipt')
            match += 1
        elif not dependencies:
            raise Problem('a source file of the receipt is not in the commit')
    if not match:
        raise Problem('no source file of the receipt is in the commit')
    return {'match': match, 'from_dependency': len(hashes) - match}


def merged(old, new):
    """The manifest entry of a commit that gets another row."""
    if not old:
        return new
    return {'rows': sorted({*old['rows'], *new['rows']}), 'files_match': {**old['files_match'], **new['files_match']},
            'dependencies': {**old.get('dependencies', {}), **new['dependencies']}}


def folder_size(path):
    return sum(p.stat().st_size for p in path.rglob('*') if p.is_file())


def limits(size, old, total):
    """old: size of the bundle that would be replaced. The work needs room for the fetch, the new bundle and the restore."""
    if size > MAX_REPO:
        raise Problem(f'the repo is over {MAX_REPO // MB} MB')
    if total - old + max(old, size) > MAX_TOTAL:
        raise Problem(f'the bundles would be over {MAX_TOTAL // MB} MB in total')
    if shutil.disk_usage(OUT).free - 3 * size < MIN_FREE:
        raise Problem(f'free disk would be under {MIN_FREE // MB} MB')


def fetch_checked(bare, owner, repo, commits, held, problems):
    """Fetch each commit and check it for its rows. The manifest entries of the commits that at least one row can use."""
    entries = {}
    for commit, users in commits.items():
        ref, good, checks = f'refs/archive/{commit}', dict(users), {}
        try:
            git(bare, 'fetch', '-q', '--no-tags', source_url(owner, repo), f'{commit}:{ref}', protocol='https')
        except RuntimeError as error:
            why = next((text for sign, text in BAD_SOURCE.items() if sign in str(error)), None)
            if not why:
                raise
            problems += [f'{short(key)}: ' + why.format(f'{owner}/{repo}') for key in users]
            continue
        for key, data in users.items():
            try:
                if data:
                    checks[key] = check_files(bare, commit, *data)
            except Problem as problem:
                problems.append(f'{short(key)}: {problem}')
                del good[key]
        if good:
            entries[commit] = {'rows': sorted(short(k) if data else short(k) + ' (dependency)' for k, data in good.items()),
                               'files_match': checks,
                               'dependencies': {k: [[d['repo_url'], d['commit']] for d in data[2]] for k, data in good.items() if data and data[2]}}
        elif commit not in held:  # a commit of the old bundle stays for its other rows
            git(bare, 'update-ref', '-d', ref)
    return entries


def copy(owner, repo, commits, manifest, problems):
    """commits: {commit: {row key: receipt data, or None for a dependency}}, all new for the bundle of this repo."""
    name = f'{owner}/{repo}'
    have = manifest['repos'].get(name, {'commits': {}, 'bytes': 0})
    file = OUT / f'{owner}__{repo}.bundle'  # an owner has no underscore, so two repos never share a name
    total = sum(r['bytes'] for r in manifest['repos'].values())
    size = size_of(owner, repo)
    if size is None:
        raise Problem(f'the source {name} is gone from GitHub (404)')
    limits(size, have['bytes'], total)
    with tempfile.TemporaryDirectory(prefix='.work-', dir=OUT) as work:
        bare, test, part = Path(work) / 'bare', Path(work) / 'test', Path(work) / 'new.bundle'
        for path in (bare, test):
            path.mkdir()
            git(path, 'init', '-q', '--bare')
        if have['commits']:
            git(bare, 'fetch', '-q', str(file), REFS, protocol='file')
        entry = fetch_checked(bare, owner, repo, commits, have['commits'], problems)
        if not entry:
            return
        limits(folder_size(bare), have['bytes'], total)
        git(bare, 'bundle', 'create', '-q', str(part), '--all')
        git(test, 'fetch', '-q', str(part), REFS, protocol='file')
        git(test, 'fsck', '--connectivity-only')
        kept = {**have['commits'], **{c: merged(have['commits'].get(c), e) for c, e in entry.items()}}
        if set(git(test, 'for-each-ref', '--format=%(objectname)').decode().split()) != set(kept):
            raise RuntimeError(f'the restored bundle of {name} does not have exactly the pinned commits')
        part.chmod(0o400)
        with open(part, 'rb') as handle:
            digest = hashlib.file_digest(handle, 'sha256').hexdigest()
        size = part.stat().st_size
        part.replace(file)
    manifest['repos'][name] = {'bundle': file.name, 'bytes': size, 'sha256': digest, 'commits': kept,
                               'copied_at': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}
    write(OUT / 'manifest.json', manifest)
    print(f'{name}: {len(entry)} new commit(s), {len(kept)} in the bundle, {size / MB:.1f} MB')


def run():
    """(problems, errors), one line each. An error is a failed run: the next run tries again."""
    manifest_file = OUT / 'manifest.json'
    manifest = json.loads(manifest_file.read_text())
    states = json.loads(github(SITE + 'direct-submissions.json', raw=True))['final_states']
    problems, errors, wanted, held = [], [], defaultdict(lambda: defaultdict(dict)), {}
    for repo in manifest['repos'].values():
        for commit in repo['commits'].values():
            held.update({key: commit.get('dependencies', {}).get(key, []) for key in commit['files_match']})
    for key, state in states.items():
        if state.get('decision') != 'lean-verified':
            continue
        try:
            needs = held.get(key)
            if needs is None:
                source = state.get('submission') or {}
                repo = parse_source(source.get('repo_url'), source.get('commit'))
                data = receipt_of((state.get('evidence') or {}).get('receipt_path'))
                needs = [[d.get('repo_url'), d.get('commit')] for d in data[2]]
                wanted[repo][source['commit']][key] = data
            for url, commit in needs:
                other = parse_source(url, commit)
                if commit not in manifest['repos'].get('/'.join(other), {'commits': {}})['commits']:
                    wanted[other][commit].setdefault(key, None)
        except Problem as problem:
            problems.append(f'{short(key)}: {problem}')
        except Exception as error:
            errors.append(f'{short(key)}: {type(error).__name__}: {error}')
    for repo, commits in sorted(wanted.items()):
        rows = sorted({short(key) for users in commits.values() for key in users})
        try:
            copy(*repo, commits, manifest, problems)
        except Problem as problem:
            problems += [f'{row}: {problem}' for row in rows]
        except Exception as error:
            errors += [f'{row}: {type(error).__name__}: {error}' for row in rows]
    return problems, errors


def main():
    with open(OUT / '.lock', 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)  # one run at a time
        for left in OUT.glob('.work-*'):  # of a run that was killed
            shutil.rmtree(left)
        problems, errors = run()
        path = ROOT / STATE
        state = json.loads(path.read_text()) if path.exists() else {}
        state['problems'] = problems
        if not errors:
            state['last_ok'] = datetime.now(timezone.utc).isoformat()
        write(path, state)
    for line in [*problems, *errors]:
        print(line)
    print(f'evidence bundles: {len(problems)} problem(s), {len(errors)} error(s)')
    return bool(errors)


if __name__ == '__main__':
    sys.exit(main())
