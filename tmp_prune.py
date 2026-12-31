#!/usr/bin/env python3
"""Delete finished BOS work trees in /tmp (Lead, task a0fb60bf: they grew from 3 to 24 GB in a week).

Runs every day from the systemd user timer bigospeedrun-tmp-prune.timer. It looks at the directories in /tmp with a name of ours
(NAMES; w1-* is not ours, it belongs to Wall Game): the directory itself when it is a git tree, else the git trees directly inside
it. It deletes a tree only when all of this is true, and lists every other one with the reason and the size:
  - it is a work tree of ~/nil/bigospeedrun-*, or a clone of such a folder or of a GitHub repository (we clone the
    repositories of submissions). Never one of nmamano/*: those projects belong to other rooms of the office;
  - nothing in it changed for MIN_AGE (1 day): the newest mtime or ctime of all its files and directories;
  - it is clean: no change, no untracked file, no ignored file except build output (REGROWS), no merge or rebase
    in progress. An untracked symlink is no content (node_modules), so it does not count;
  - it has no commit that git could lose: each commit is on a remote branch, or origin/main has the same patch (bos-safe-push.sh
    cherry-picks, so the pushed commit has another id). In a work tree a branch, a tag or refs/keep/* of the repository is enough,
    because they stay when the tree goes. In a clone they go too, so there all branches and the stash must be pushed;
  - no process uses it: no working directory, open file, mapped file or command line in it.
Two limits: a commit that is only in the reflog (amended, or left with a checkout) does not keep a tree; the repository of a work
tree still has the object until git gc, a deleted clone does not. And everything in a REGROWS directory counts as build output,
also a file written by hand in dist/ or a patched package in .lake/packages. To keep such a tree, run git worktree lock.
Loose files and directories without git stay: /tmp entries age out after 10 days (/etc/tmpfiles.d/tmp.conf).

Without --delete it only prints what it would do. --delete runs only in the host's process namespace: an agent session sees
only its own processes, so it cannot know if a tree is in use.
The state file tmp-prune.local.json (ignored by git) holds the last run. The dead-man item tmp-prune (deadman.py)
alerts when no run has succeeded for 50 h.
"""
import argparse
import json
import os
import re
import shutil
import stat
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STATE = 'tmp-prune.local.json'
BASE = Path('/tmp')
REPOS = Path.home() / 'nil'
# n327, sub339: the number of a verifier issue. Every room writes to /tmp, so a new name needs an exact pattern.
NAMES = re.compile(r'(?:ops|rev|dp|dftkey)-.+|(?:n|sub)[0-9]{3,4}(?:-.+)?|ver-swap[0-9]+[a-z]?')
MIN_AGE = 86400
REGROWS = {'node_modules', 'dist', '.astro', '__pycache__', '.lake', '.venv', '.refresh-venv', '.refresh-dist', '.refresh-previous'}
IN_PROGRESS = ('rebase-merge', 'rebase-apply', 'MERGE_HEAD', 'CHERRY_PICK_HEAD', 'REVERT_HEAD', 'BISECT_LOG')
ORIGIN = re.compile(r'(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)(?!nmamano/)[A-Za-z0-9-]+/[A-Za-z0-9._-]+/?', re.I)
HOST_PID_NAMESPACE = 4026531836  # PROC_PID_INIT_INO of the kernel


class Skip(Exception):
    """Why a tree stays."""
    size = 0  # unknown: the survey did not end


def git(tree, *args):
    """The output of a git command that only reads. No lock, no hook and no monitor program of the tree's own config."""
    result = subprocess.run(['git', '-c', 'core.fsmonitor=false', '-c', 'core.hooksPath=/dev/null', '--no-optional-locks', '-C', str(tree), *args],
                            capture_output=True, text=True, errors='surrogateescape', timeout=300)
    if result.returncode:
        raise Skip(f'git {args[0]} failed')
    return result.stdout


def own_directory(path):
    try:
        info = os.lstat(path)
    except FileNotFoundError:  # it vanished after the directory was read
        return False
    return stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid()


def candidates(base):
    """(git trees, directories without one)."""
    trees, loose = [], []
    for path in sorted(p for p in base.iterdir() if NAMES.fullmatch(p.name)):
        if not own_directory(path):
            continue
        found = [path] if os.path.lexists(path / '.git') else \
            [p for p in sorted(path.iterdir()) if own_directory(p) and os.path.lexists(p / '.git')]
        trees += found
        if not found:
            loose.append(path)
    return trees, loose


def survey(path):
    """(newest change, bytes on disk, {(device, inode)}) of everything in path. Links are not followed. Raises Skip when
    a file vanishes during the read: something changes the path now."""
    newest, size, seen = 0, 0, set()

    def fail(error):
        raise error
    try:
        for folder, _, files in os.walk(path, onerror=fail):
            for name in ['', *files]:
                info = os.lstat(os.path.join(folder, name) if name else folder)
                newest = max(newest, info.st_mtime, info.st_ctime)
                if (info.st_dev, info.st_ino) not in seen:
                    seen.add((info.st_dev, info.st_ino))
                    size += info.st_blocks * 512
    except FileNotFoundError as error:
        raise Skip('changes now') from error
    return newest, size, seen


def our_repository(tree, repos):
    """(the git directory, the main repository of a work tree or None for a clone). Raises Skip when it is not ours."""
    dot = tree / '.git'
    if dot.is_symlink():
        raise Skip('.git is a link')
    if dot.is_file():
        target = dot.read_text(errors='replace').removeprefix('gitdir: ').strip()
        match = re.fullmatch(re.escape(str(repos)) + r'/(bigospeedrun[A-Za-z0-9-]*)/\.git/worktrees/[^/]+', target)
        if not match:
            raise Skip('a work tree of another repository')
        back = Path(target) / 'gitdir'
        if not back.is_file() or back.read_text().strip() != str(dot):
            raise Skip('its repository does not list it as a work tree')
        if (Path(target) / 'locked').exists():
            raise Skip('locked work tree')
        return Path(target), repos / match[1]
    try:
        origin = git(tree, 'config', '--local', '--get', 'remote.origin.url').strip()
    except Skip:
        origin = ''
    local = origin.removeprefix('file://')
    if not ORIGIN.fullmatch(origin) and not (os.path.dirname(local) == str(repos) and os.path.basename(local).startswith('bigospeedrun')):
        raise Skip('not a clone that we may delete')
    if (dot / 'worktrees').is_dir() and any((dot / 'worktrees').iterdir()):
        raise Skip('a clone with work trees of its own')
    if (dot / 'modules').exists():
        raise Skip('a clone with submodules')  # their commits and stashes are not checked
    return dot, None


def links_or_skip(tree):
    """The untracked symlinks of a clean tree. Raises Skip when the tree holds anything else that is not in git."""
    links = []
    # git status hides a change in a file with the flag skip-worktree (S) or assume-unchanged (small letter).
    for entry in git(tree, 'ls-files', '-v', '-z').split('\0'):
        if entry and (entry[0] == 'S' or entry[0].islower()):
            raise Skip(f'git status is told to ignore {entry[2:]}')
    for entry in git(tree, 'status', '--porcelain', '-z', '--untracked-files=all', '--ignored=matching', '--no-renames').split('\0'):
        if not entry:
            continue
        code, name = entry[:2], entry[3:].rstrip('/')
        if code in ('??', '!!') and (tree / name).is_symlink():
            links.append(tree / name)
        elif code != '!!' or os.path.basename(name) not in REGROWS and not name.endswith('.pyc'):
            kind = {'??': 'untracked', '!!': 'ignored'}.get(code, 'changed')
            raise Skip(f'not clean: {kind} {name}')
    return links


def pushed_or_skip(tree, clone):
    kept = [] if clone else ['--branches', '--tags', '--glob=refs/keep/*']  # not --all: that includes HEAD itself
    head = set(git(tree, 'rev-list', 'HEAD', '--not', '--remotes', *kept).split())
    if clone:
        if set(git(tree, 'rev-list', '--all', '--not', '--remotes').split()) - head:
            raise Skip('unpushed commit on a branch or in the stash, or on a tag')
    if not head:
        return
    if git(tree, 'rev-list', '--merges', 'HEAD', '--not', '--remotes').strip():
        raise Skip('unpushed merge commit')
    if any(not line.startswith('- ') for line in git(tree, 'cherry', 'refs/remotes/origin/main', 'HEAD').splitlines()):
        raise Skip('unpushed commit')


def used_by(tree, inodes, proc=Path('/proc')):
    """What a process does with the tree, or None. A process that we cannot read (another user, systemd) is only known by
    its command line."""
    inside = re.compile(re.escape(os.fsencode(str(tree))) + rb'(?![A-Za-z0-9._-])')
    for process in proc.iterdir():
        if not process.name.isdigit() or int(process.name) == os.getpid():
            continue
        try:
            if inside.search((process / 'cmdline').read_bytes()):
                return f'the command line of process {process.name}'
            for link in [process / 'cwd', process / 'root', process / 'exe', *(process / 'fd').iterdir()]:
                try:
                    info = os.stat(link)
                except OSError:
                    continue
                if (info.st_dev, info.st_ino) in inodes:
                    return f'{link.name if link.parent == process else "an open file"} of process {process.name}'
            for line in (process / 'maps').read_text(errors='replace').splitlines():
                device, inode = line.split()[3:5]
                if inode != '0' and (os.makedev(*(int(n, 16) for n in device.split(':'))), int(inode)) in inodes:
                    return f'a mapped file of process {process.name}'
        except OSError:
            continue  # it ended, or it is not ours
    return None


def make_writable(tree):
    """Lean build directories can be read-only; a directory must be writable before its entries can go."""
    for folder, _, _ in os.walk(tree):
        mode = os.lstat(folder).st_mode
        if mode & 0o700 != 0o700:
            os.chmod(folder, stat.S_IMODE(mode) | 0o700)


def handle(tree, repos, now, delete):
    """The size of a tree that is deleted (or would be). Raises Skip when it stays."""
    newest, size, inodes = survey(tree)
    try:
        git_dir, main = our_repository(tree, repos)
        if main:  # the index, HEAD and reflog of a work tree are outside it: a commit changes no file in the tree
            newest = max(newest, survey(git_dir)[0])
        if now - newest < MIN_AGE:
            raise Skip(f'changed {(now - newest) / 86400:.1f} days ago')
        busy = [name for name in IN_PROGRESS if (git_dir / name).exists()]
        if busy:
            raise Skip(f'{busy[0]} in progress')
        links = links_or_skip(tree)
        pushed_or_skip(tree, clone=main is None)
        use = used_by(tree, inodes)
        if use:
            raise Skip('in use: ' + use)
        if delete:
            make_writable(tree)
            if main:
                for link in links:
                    link.unlink()
                # Without --force: git checks again that the tree is clean.
                git(main, 'worktree', 'remove', str(tree))
            else:
                shutil.rmtree(tree)
    except Skip as skip:
        skip.size = size
        raise
    return size


def run(delete, base=BASE, repos=REPOS, root=ROOT, now=None):
    now = now or time.time()
    if delete and os.stat('/proc/self/ns/pid').st_ino != HOST_PID_NAMESPACE:
        raise RuntimeError('--delete needs the process namespace of the host (run it from the systemd unit)')
    trees, loose = candidates(base)
    deleted, skipped, errors = [], [], []
    for tree in trees:
        try:
            deleted.append(dict(path=str(tree), bytes=handle(tree, repos, now, delete)))
        except Skip as skip:
            skipped.append(dict(path=str(tree), reason=str(skip), bytes=skip.size))
        except (OSError, subprocess.TimeoutExpired) as error:
            errors.append(dict(path=str(tree), reason=type(error).__name__))
    for path in loose:
        try:
            skipped.append(dict(path=str(path), reason='no git tree', bytes=survey(path)[1]))
        except Skip as skip:
            skipped.append(dict(path=str(path), reason=str(skip), bytes=skip.size))
        except OSError as error:
            errors.append(dict(path=str(path), reason=type(error).__name__))
    result = dict(deleted=deleted, skipped=skipped, errors=errors)
    if delete:
        path = root / STATE
        state = json.loads(path.read_text()) if path.exists() else {}
        stamp = datetime.fromtimestamp(now, timezone.utc).isoformat(timespec='seconds')
        state = dict(result, last_run=stamp, last_ok=state.get('last_ok') if errors else stamp)
        tmp = path.with_name(path.name + '.tmp')
        tmp.write_text(json.dumps(state, indent=2) + '\n')
        tmp.replace(path)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--delete', action='store_true', help='delete the trees; without it, only print')
    args = parser.parse_args()
    result = run(args.delete)
    for label, rows in (('deleted' if args.delete else 'would delete', result['deleted']), ('stays', result['skipped']), ('error', result['errors'])):
        for row in rows:
            size = f" {row['bytes'] / 1e6:.0f} MB" if 'bytes' in row else ''
            print(ascii(f"{label}:{size} {row['path']}" + (f" ({row['reason']})" if 'reason' in row else ''))[1:-1])
    print(f"{len(result['deleted'])} {'deleted' if args.delete else 'to delete'} ({sum(r['bytes'] for r in result['deleted']) / 1e6:.0f} MB), "
          f"{len(result['skipped'])} stay ({sum(r['bytes'] for r in result['skipped']) / 1e6:.0f} MB), {len(result['errors'])} errors")
    if result['errors']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
