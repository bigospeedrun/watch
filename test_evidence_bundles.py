"""Tests of evidence_bundles.py with real git repositories in a temporary folder. No network."""
import contextlib
import hashlib
import io
import json
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import evidence_bundles as eb

URL = 'https://github.com/{}/{}'


def sh(repo, *args):
    return subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@localhost', '-C', str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


class Bundles(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name)
        self.out, self.root = self.tmp / 'out', self.tmp / 'root'
        self.out.mkdir(); self.root.mkdir()
        eb.write(self.out / 'manifest.json', {'schema_version': 1, 'repos': {}})
        self.states, self.zips, self.sizes, self.reads = {}, {}, {}, []
        real = eb.git
        self.calls = []

        def git(repo, *args, protocol=None, **kw):
            self.calls.append((args, protocol))
            return real(repo, *args, protocol='file' if protocol else None, **kw)
        for name, value in {'OUT': self.out, 'ROOT': self.root, 'git': git, 'github': self.github,
                            'source_url': lambda o, r: str(self.tmp / 'src' / o / r)}.items():
            patch = mock.patch.object(eb, name, value); patch.start(); self.addCleanup(patch.stop)

    def github(self, path, raw=False):
        self.reads.append(path)
        if path == eb.SITE + 'direct-submissions.json':
            return json.dumps({'final_states': self.states}).encode()
        if path.startswith(eb.SITE):
            return self.zips.get(path.removeprefix(eb.SITE))
        name = path.removeprefix('repos/')
        if not (self.tmp / 'src' / name).exists():
            return None
        return json.dumps({'size': self.sizes.get(name, 1)}).encode()

    def commit(self, name, files):
        repo = self.tmp / 'src' / name
        if not repo.exists():
            repo.mkdir(parents=True); sh(repo, 'init', '-q')
        for path, text in files.items():
            (repo / path).parent.mkdir(parents=True, exist_ok=True); (repo / path).write_text(text)
        sh(repo, 'add', '-A'); sh(repo, 'commit', '-qm', 'x')
        return sh(repo, 'rev-parse', 'HEAD')

    def row(self, number, name, commit, files, folder='', deps=None, decision='lean-verified', suffix='h'):
        inner, outer = io.BytesIO(), io.BytesIO()
        with zipfile.ZipFile(inner, 'w') as z:
            z.writestr('source-sha256.json', json.dumps({p: hashlib.sha256(t.encode()).hexdigest() for p, t in files.items()}))
            z.writestr('receipt.json', json.dumps({'request': {'source_subdir': folder}, 'solution_dependencies': deps or []}))
        with zipfile.ZipFile(outer, 'w') as z:
            z.writestr('proof-artifact.zip', inner.getvalue())
        self.zips[f'sources/direct-issue-{number}-{suffix}.zip'] = outer.getvalue()
        self.states[f'direct-issue-{number}:{suffix}'] = {
            'decision': decision, 'submission': {'repo_url': URL.format(*name.split('/')), 'commit': commit},
            'evidence': {'receipt_path': f'sources/direct-issue-{number}-{suffix}.json'}}

    def main(self):
        with contextlib.redirect_stdout(io.StringIO()):
            code = eb.main()
        state = json.loads((self.root / eb.STATE).read_text())
        return code, state

    def manifest(self):
        return json.loads((self.out / 'manifest.json').read_text())['repos']

    def restored(self, name):
        """The commits of a bundle, restored without the source."""
        repo = self.tmp / 'restore'
        if not repo.exists():
            repo.mkdir(); sh(repo, 'init', '-q', '--bare')
        sh(repo, 'fetch', '-q', str(self.out / (name.replace('/', '__') + '.bundle')), eb.REFS)
        return set(sh(repo, 'for-each-ref', '--format=%(objectname)').split())

    def test_a_new_verified_row_is_copied_once_and_can_be_restored(self):
        files = {'Submission.lean': 'a'}
        commit = self.commit('ann/proof', {'p/Submission.lean': 'a'})
        self.row(1, 'ann/proof', commit, files, folder='p')
        self.row(2, 'ann/proof', commit, files, folder='p', decision='pending')
        code, state = self.main()
        self.assertEqual((code, state['problems']), (False, [])); self.assertIn('last_ok', state)
        entry = self.manifest()['ann/proof']
        self.assertEqual(entry['commits'][commit]['rows'], ['direct-issue-1'])
        bundle = self.out / entry['bundle']
        self.assertEqual(entry['sha256'], hashlib.sha256(bundle.read_bytes()).hexdigest())
        self.assertEqual(self.restored('ann/proof'), {commit})
        self.reads.clear(); self.main()
        self.assertEqual(self.reads, [eb.SITE + 'direct-submissions.json'], 'nothing new: no other read')
        self.assertEqual([p.name for p in self.out.iterdir() if p.name.startswith('.work')], [])

    def test_it_only_fetches(self):
        commit = self.commit('ann/proof', {'Submission.lean': 'a'})
        self.row(1, 'ann/proof', commit, {'Submission.lean': 'a'}); self.main()
        self.assertEqual({args[0] for args, _ in self.calls},
                         {'init', 'fetch', '--literal-pathspecs', 'cat-file', 'bundle', 'fsck', 'for-each-ref'})
        self.assertEqual([p for args, p in self.calls if args[0] == 'fetch'], ['https', 'file'])
        for option in ('core.hooksPath=/dev/null', 'fetch.recurseSubmodules=false', 'protocol.allow=never', 'credential.helper='):
            self.assertIn(option, eb.GIT)

    def test_a_new_commit_is_added_and_the_old_ones_stay_when_the_source_loses_them(self):
        one = self.commit('ann/proof', {'Submission.lean': 'a'})
        self.row(1, 'ann/proof', one, {'Submission.lean': 'a'}); self.main()
        subprocess.run(['rm', '-rf', str(self.tmp / 'src/ann/proof')], check=True)
        two = self.commit('ann/proof', {'Submission.lean': 'b'})
        self.row(2, 'ann/proof', two, {'Submission.lean': 'b'}); self.main()
        self.assertEqual(self.restored('ann/proof'), {one, two})
        self.assertEqual(set(self.manifest()['ann/proof']['commits']), {one, two})

    def test_a_gone_source_names_the_row_does_not_fail_the_run_and_keeps_the_bundle(self):
        one = self.commit('ann/proof', {'Submission.lean': 'a'})
        self.row(1, 'ann/proof', one, {'Submission.lean': 'a'}); self.main()
        subprocess.run(['rm', '-rf', str(self.tmp / 'src/ann/proof')], check=True)
        self.row(2, 'ann/proof', 'b' * 40, {'Submission.lean': 'b'})
        code, state = self.main()
        self.assertFalse(code)
        self.assertEqual(state['problems'], ['direct-issue-2: the source ann/proof is gone from GitHub (404)'])
        self.assertEqual(self.restored('ann/proof'), {one})
        self.commit('ann/proof', {'Submission.lean': 'c'})  # the repo is back, without the commit
        self.assertEqual(self.main()[1]['problems'], ['direct-issue-2: its commit is gone from the source ann/proof'])

    def test_a_file_that_differs_stops_only_its_own_row(self):
        good, bad = (self.commit('ann/proof', {'Submission.lean': t}) for t in 'ab')
        self.row(1, 'ann/proof', good, {'Submission.lean': 'a'}); self.row(2, 'ann/proof', bad, {'Submission.lean': 'x'})
        self.row(3, 'ann/proof', good, {'Submission.lean': 'a', 'Other.lean': 'y'})
        code, state = self.main()
        self.assertFalse(code)
        self.assertEqual(sorted(state['problems']), ['direct-issue-2: a source file differs from the receipt',
                                                     'direct-issue-3: a source file of the receipt is not in the commit'])
        self.assertEqual(self.restored('ann/proof'), {good})
        self.assertEqual(self.manifest()['ann/proof']['commits'][good]['rows'], ['direct-issue-1'])

    def test_a_wrong_file_on_a_held_commit_does_not_stop_a_new_commit(self):
        one = self.commit('ann/proof', {'p/S.lean': 'a', 'q/S.lean': 'b'})
        self.row(1, 'ann/proof', one, {'S.lean': 'a'}, folder='p'); self.main()
        two = self.commit('ann/proof', {'p/S.lean': 'c'})
        self.row(2, 'ann/proof', one, {'S.lean': 'x'}, folder='q'); self.row(3, 'ann/proof', two, {'S.lean': 'c'}, folder='p')
        code, state = self.main()
        self.assertEqual((code, state['problems']), (False, ['direct-issue-2: a source file differs from the receipt']))
        self.assertEqual(self.restored('ann/proof'), {one, two})
        self.row(4, 'ann/proof', one, {'S.lean': 'b'}, folder='q'); self.main()
        self.assertEqual(self.manifest()['ann/proof']['commits'][one]['rows'], ['direct-issue-1', 'direct-issue-4'], 'both rows of one commit')

    def test_a_source_that_git_refuses_or_that_is_too_large_does_not_fail_the_run(self):
        import random
        noise = random.Random(1).randbytes(1_000_000).hex()
        self.row(1, 'ann/large', self.commit('ann/large', {'S.lean': noise}), {'S.lean': noise})
        self.commit('bob/old', {'S.lean': 'a'}); repo = self.tmp / 'src/bob/old'; tree = sh(repo, 'rev-parse', 'HEAD^{tree}')
        bad = subprocess.run(['git', '-C', str(repo), 'hash-object', '-t', 'commit', '-w', '--stdin', '--literally'], check=True, capture_output=True,
                             text=True, input=f'tree {tree}\nauthor t <t@x> 1 +0000\ncommitter t <t@x>1 +0000\n\nx\n').stdout.strip()
        commit = sh(repo, 'commit-tree', tree, '-p', bad, '-m', 'y'); sh(repo, 'update-ref', 'refs/heads/new', commit)
        self.row(2, 'bob/old', commit, {'S.lean': 'a'})
        with mock.patch.object(eb, 'MAX_REPO', 300_000):
            code, state = self.main()
        self.assertEqual((code, state['problems']), (False, ['direct-issue-1: a file of the source ann/large is over the size limit',
                                                            'direct-issue-2: git refuses a malformed object in the history of bob/old']))

    def test_only_the_paths_of_the_receipt_are_listed(self):
        repo = self.tmp / 'src/ann/bomb'; repo.mkdir(parents=True); sh(repo, 'init', '-q')

        def make(lines):
            return subprocess.run(['git', '-C', str(repo), 'mktree'], input=lines, check=True, capture_output=True, text=True).stdout.strip()
        (repo / 'a').write_text('a'); blob = sh(repo, 'hash-object', '-w', 'a'); tree = make(f'100644 blob {blob}\ta\n')
        for _ in range(10):  # ten billion paths in ten small trees
            tree = make(''.join(f'040000 tree {tree}\td{i}\n' for i in range(10)))
        commit = sh(repo, 'commit-tree', make(f'100644 blob {blob}\tS.lean\n040000 tree {tree}\tx\n'), '-m', 'x'); sh(repo, 'update-ref', 'refs/heads/new', commit)
        self.row(1, 'ann/bomb', commit, {'S.lean': 'a'})
        self.assertEqual(self.main()[1]['problems'], []); self.assertEqual(self.restored('ann/bomb'), {commit})

    def test_a_dependency_is_copied_too_and_a_missing_one_stays_a_problem(self):
        dep = self.commit('lib/base', {'Base.lean': 'q'})
        commit = self.commit('ann/proof', {'Submission.lean': 'a'})
        files = {'Submission.lean': 'a', 'Base.lean': 'q'}
        self.row(1, 'ann/proof', commit, files, deps=[{'repo_url': URL.format('lib', 'base'), 'commit': dep}])
        (self.tmp / 'src/lib/base').rename(self.tmp / 'away')
        for _ in range(2):
            self.assertEqual(self.main()[1]['problems'], ['direct-issue-1: the source lib/base is gone from GitHub (404)'])
        (self.tmp / 'away').rename(self.tmp / 'src/lib/base')
        self.assertEqual(self.main()[1]['problems'], [])
        self.assertEqual(self.manifest()['lib/base']['commits'][dep]['rows'], ['direct-issue-1 (dependency)'])
        self.assertEqual(self.manifest()['ann/proof']['commits'][commit]['files_match']['direct-issue-1:h'], {'match': 1, 'from_dependency': 1})

    def test_each_limit_stops_before_the_fetch_and_names_the_row(self):
        commit = self.commit('ann/proof', {'Submission.lean': 'a'})
        self.row(1, 'ann/proof', commit, {'Submission.lean': 'a'})
        self.sizes['ann/proof'] = 701 * 1024
        cases = [({}, 'over 700 MB'), ({'MAX_REPO': 800 * eb.MB, 'MAX_TOTAL': 700 * eb.MB}, 'in total'),
                 ({'MAX_REPO': 800 * eb.MB, 'MIN_FREE': 10**18}, 'free disk')]
        for limits, text in cases:
            with self.subTest(text), contextlib.ExitStack() as stack:
                for name, value in limits.items():
                    stack.enter_context(mock.patch.object(eb, name, value))
                self.calls.clear(); code, state = self.main()
                self.assertFalse(code); self.assertEqual(len(state['problems']), 1); self.assertIn(text, state['problems'][0])
                self.assertEqual(self.calls, []); self.assertEqual(self.manifest(), {})

    def test_the_real_size_counts_when_github_reports_less(self):
        import random
        noise = random.Random(1).randbytes(400_000).hex()
        commit = self.commit('ann/proof', {'Submission.lean': noise})
        self.row(1, 'ann/proof', commit, {'Submission.lean': noise})
        with mock.patch.object(eb, 'MAX_REPO', 300_000):
            code, state = self.main()
        self.assertFalse(code); self.assertIn('over 0 MB', state['problems'][0]); self.assertEqual(self.manifest(), {})

    def test_strange_names_never_reach_git_or_a_path(self):
        good = 'a' * 40
        for url, commit in [('https://github.com/a/../b', good), ('https://github.com/-x/b', good), ('https://github.com/a/b/c', good),
                            ('http://github.com/a/b', good), ('https://github.com.evil.org/a/b', good), ('https://github.com/a/b\n', good),
                            ('https://github.com/a/b', 'main'), ('https://github.com/a/b', '--upload-pack=x'), (None, None)]:
            with self.subTest(url=url, commit=commit), self.assertRaises(eb.Problem):
                eb.parse_source(url, commit)
        self.assertEqual(eb.parse_source('https://github.com/a/b.git', good), ('a', 'b'))
        for path in ('../x.json', 'sources/../../x.json', 'sources/a/b.json', 'sources/x.zip', None):
            with self.subTest(path=path), self.assertRaises(eb.Problem):
                eb.receipt_of(path)

    def test_a_failed_read_fails_the_run_and_keeps_the_last_good_time(self):
        commit = self.commit('ann/proof', {'Submission.lean': 'a'})
        self.row(1, 'ann/proof', commit, {'Submission.lean': 'a'}); good = self.main()[1]['last_ok']
        two = self.commit('bob/proof', {'Submission.lean': 'b'}); self.row(2, 'bob/proof', two, {'Submission.lean': 'b'})
        with mock.patch.object(eb, 'size_of', side_effect=RuntimeError('down')):
            code, state = self.main()
        self.assertTrue(code); self.assertEqual(state['last_ok'], good)

    def test_a_restore_that_fails_keeps_the_old_bundle(self):
        one = self.commit('ann/proof', {'Submission.lean': 'a'})
        self.row(1, 'ann/proof', one, {'Submission.lean': 'a'}); self.main()
        before = (self.out / 'ann__proof.bundle').read_bytes()
        two = self.commit('ann/proof', {'Submission.lean': 'b'}); self.row(2, 'ann/proof', two, {'Submission.lean': 'b'})
        real = eb.git

        def broken(repo, *args, **kw):
            if args[0] == 'for-each-ref':
                return one.encode()
            return real(repo, *args, **kw)
        with mock.patch.object(eb, 'git', broken):
            self.assertTrue(self.main()[0])
        self.assertEqual((self.out / 'ann__proof.bundle').read_bytes(), before)
        self.assertEqual(set(self.manifest()['ann/proof']['commits']), {one})

    def test_a_second_run_at_the_same_time_stops(self):
        import fcntl
        with open(self.out / '.lock', 'w') as other:
            fcntl.flock(other, fcntl.LOCK_EX)
            with self.assertRaises(BlockingIOError):
                eb.main()


if __name__ == '__main__':
    unittest.main()
