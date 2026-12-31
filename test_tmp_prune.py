"""Offline checks for the prune of finished work trees: real git repositories in a temporary directory."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import tmp_prune as tp

LATER = 2 * 86400


def sh(cwd, *args):
    env = dict(os.environ, GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_NOSYSTEM='1', GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@t', GIT_COMMITTER_NAME='t', GIT_COMMITTER_EMAIL='t@t')
    return subprocess.run(['git', *args], cwd=cwd, env=env, check=True, capture_output=True, text=True).stdout


class TmpPruneTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        top = Path(temp.name).resolve()
        self.base, self.repos, self.root = top / 'tmp', top / 'nil', top / 'state'
        for folder in (self.base, self.repos, self.root):
            folder.mkdir()
        self.remote = top / 'remote.git'
        sh(top, 'init', '-q', '--bare', '-b', 'main', str(self.remote))
        self.main = self.repos / 'bigospeedrun-site'
        sh(top, 'clone', '-q', str(self.remote), str(self.main))
        sh(self.main, 'checkout', '-q', '-b', 'main')
        self.commit(self.main, 'a.txt', 'one')
        (self.main / '.gitignore').write_text('node_modules/\ndist/\n.env\n')
        sh(self.main, 'add', '.gitignore')
        sh(self.main, 'commit', '-q', '-m', 'ignore')
        sh(self.main, 'push', '-q', '-u', 'origin', 'main')
        self.enterContext(patch.object(tp, 'HOST_PID_NAMESPACE', os.stat('/proc/self/ns/pid').st_ino))

    def commit(self, tree, name, text):
        (tree / name).write_text(text)
        sh(tree, 'add', name)
        sh(tree, 'commit', '-q', '-m', name)

    def worktree(self, name='dp-x'):
        path = self.base / name
        path.parent.mkdir(exist_ok=True)
        sh(self.main, 'worktree', 'add', '-q', '--detach', str(path), 'origin/main')
        return path

    def clone(self, name='ops-c', url='https://github.com/someone/proof'):
        path = self.base / name
        sh(self.base, 'clone', '-q', str(self.remote), str(path))
        sh(path, 'remote', 'set-url', 'origin', url)
        return path

    def go(self, delete=True, after=LATER):
        return tp.run(delete, base=self.base, repos=self.repos, root=self.root, now=time.time() + after)

    def stays(self, path, reason, **kw):
        result = self.go(**kw)
        self.assertEqual(result['deleted'], [])
        self.assertEqual([r['path'] for r in result['skipped']], [str(path)])
        self.assertIn(reason, result['skipped'][0]['reason'])
        self.assertTrue(path.exists())

    def test_a_clean_pushed_old_tree_goes_with_its_registration_and_a_print_only_run_deletes_nothing(self):
        tree = self.worktree()
        os.symlink(self.repos, tree / 'node_modules')  # untracked: .gitignore names only a directory
        (tree / 'dist').mkdir()
        (tree / 'dist' / 'x').write_text('built')
        os.chmod(tree / 'dist', 0o500)
        self.assertEqual([r['path'] for r in self.go(delete=False)['deleted']], [str(tree)])
        self.assertTrue((tree / 'node_modules').is_symlink())
        self.assertFalse((self.root / tp.STATE).exists())
        result = self.go()
        self.assertEqual(([r['path'] for r in result['deleted']], result['errors']), ([str(tree)], []))
        self.assertFalse(tree.exists())
        self.assertNotIn('dp-x', sh(self.main, 'worktree', 'list'))
        self.assertTrue((self.main / 'a.txt').exists())  # nothing behind the link was touched
        self.assertTrue(json.loads((self.root / tp.STATE).read_text())['last_ok'])

    def test_a_tree_inside_a_scratch_directory_goes_and_the_loose_files_stay(self):
        tree = self.worktree('ops-n1/site')
        (self.base / 'ops-n1' / 'notes.md').write_text('keep')
        (self.base / 'rev-loose').mkdir()
        (self.base / 'other-y').mkdir()
        os.symlink(self.main, self.base / 'rev-link')
        result = self.go()
        self.assertEqual([r['path'] for r in result['deleted']], [str(tree)])
        self.assertEqual([(r['path'], r['reason']) for r in result['skipped']], [(str(self.base / 'rev-loose'), 'no git tree')])
        self.assertTrue((self.base / 'ops-n1' / 'notes.md').exists() and (self.base / 'other-y').exists() and self.main.exists())

    def test_a_young_tree_stays_also_when_only_one_deep_file_is_new(self):
        tree = self.worktree()
        self.stays(tree, 'changed 0.9 days ago', after=0.9 * 86400)
        (tree / 'dist' / 'deep').mkdir(parents=True)
        future = time.time() + LATER - 3600
        (tree / 'dist' / 'deep' / 'x').write_text('')
        os.utime(tree / 'dist' / 'deep' / 'x', (future, future))
        self.stays(tree, 'changed 0.0 days ago')

    def test_a_tree_with_any_work_that_is_not_in_git_stays(self):
        tree = self.worktree()
        (tree / 'new.txt').write_text('x')
        self.stays(tree, 'untracked new.txt')
        (tree / 'new.txt').unlink()
        (tree / '.env').write_text('x')
        self.stays(tree, 'ignored .env')
        (tree / '.env').unlink()
        (tree / 'a.txt').write_text('changed')
        self.stays(tree, 'changed a.txt')
        sh(tree, 'add', 'a.txt')
        self.stays(tree, 'changed a.txt')
        sh(tree, 'reset', '-q', '--hard')
        git_dir = Path(sh(tree, 'rev-parse', '--git-dir').strip())
        (git_dir / 'MERGE_HEAD').write_text('x')
        self.stays(tree, 'MERGE_HEAD in progress')
        (git_dir / 'MERGE_HEAD').unlink()
        sh(self.main, 'worktree', 'lock', str(tree))
        self.stays(tree, 'locked')

    def test_an_unpushed_commit_stays_until_main_has_the_same_patch(self):
        tree = self.worktree()
        self.commit(tree, 'b.txt', 'two')
        self.stays(tree, 'unpushed commit')
        self.commit(self.main, 'c.txt', 'other')
        sh(self.main, 'cherry-pick', sh(tree, 'rev-parse', 'HEAD').strip())
        self.stays(tree, 'unpushed commit')  # on the local main only
        sh(self.main, 'push', '-q')
        self.assertEqual(len(self.go()['deleted']), 1)

    def test_a_ref_of_the_repository_keeps_the_commit_so_its_work_tree_goes(self):
        for name, ref in (('dp-keep', 'refs/keep/dp-keep'), ('dp-branch', 'refs/heads/side'), ('dp-tag', 'refs/tags/t1')):
            tree = self.worktree(name)
            self.commit(tree, 'b.txt', name)
            self.stays(tree, 'unpushed commit')
            commit = sh(tree, 'rev-parse', 'HEAD').strip()
            sh(self.main, 'update-ref', ref, commit)
            self.commit(tree, 'c.txt', name)
            self.stays(tree, 'unpushed commit')  # the ref does not hold the newest commit
            sh(tree, 'checkout', '-q', commit)
            self.assertEqual([r['path'] for r in self.go()['deleted']], [str(tree)])
            self.assertEqual(sh(self.main, 'rev-parse', ref).strip(), commit)

    def test_a_ref_in_a_clone_does_not_keep_its_commit(self):
        tree = self.clone()
        self.commit(tree, 'b.txt', 'two')
        sh(tree, 'update-ref', 'refs/keep/x', 'HEAD')
        self.stays(tree, 'unpushed commit')

    def test_only_names_of_ours_are_read(self):
        ours = ['ops-a', 'rev-454', 'dp-444', 'dftkey-star-site', 'n327', 'n321-fix', 'sub339', 'ver-swap2a']
        for name in ours + ['w1-dberr', 'n5', 'notes', 'n327x', 'sub', 'subs339', 'ver-1.2', 'nmamano-site', 'ops-']:
            (self.base / name).mkdir()
        self.assertEqual(sorted(p.name for p in tp.candidates(self.base)[1]), sorted(ours))

    def test_an_unpushed_merge_stays(self):
        tree = self.worktree()
        sh(self.main, 'checkout', '-q', '-b', 'side', 'HEAD~1')
        self.commit(self.main, 's.txt', 's')
        sh(self.main, 'push', '-q', 'origin', 'side')
        sh(tree, 'merge', '-q', '--no-ff', '-m', 'm', 'side')
        self.stays(tree, 'unpushed merge commit')

    def test_a_clone_goes_only_without_unpushed_branches_and_stash(self):
        tree = self.clone()
        sh(tree, 'checkout', '-q', '-b', 'work')
        self.commit(tree, 'w.txt', 'w')
        sh(tree, 'checkout', '-q', 'main')
        self.stays(tree, 'on a branch or in the stash')
        sh(tree, 'branch', '-q', '-D', 'work')
        (tree / 'a.txt').write_text('stashed')
        sh(tree, 'stash', '-q')
        self.stays(tree, 'on a branch or in the stash')
        sh(tree, 'stash', 'drop', '-q')
        sh(tree, 'worktree', 'add', '-q', '--detach', str(self.base / 'elsewhere'))
        self.stays(tree, 'work trees of its own')
        sh(tree, 'worktree', 'remove', str(self.base / 'elsewhere'))
        self.assertEqual(len(self.go()['deleted']), 1)
        self.assertFalse(tree.exists())

    def test_a_new_commit_keeps_a_work_tree_with_old_files(self):
        tree = self.worktree()  # its index, HEAD and reflog are in the main repository
        index = Path(sh(tree, 'rev-parse', '--git-dir').strip()) / 'index'
        future = time.time() + LATER - 3600
        os.utime(index, (future, future))
        self.stays(tree, 'changed 0.0 days ago')

    def test_a_change_that_git_status_does_not_show_stays(self):
        tree = self.worktree()
        (tree / 'a.txt').write_text('hidden work')
        for flag in ('skip-worktree', 'assume-unchanged'):
            sh(tree, 'update-index', '--' + flag, 'a.txt')
            self.assertEqual(sh(tree, 'status', '--porcelain'), '')
            self.stays(tree, 'git status is told to ignore a.txt')
            sh(tree, 'update-index', '--no-' + flag, 'a.txt')

    def test_a_clone_with_an_unpushed_commit_on_a_tag_stays(self):
        tree = self.clone()
        sh(tree, 'checkout', '-q', '--detach')
        self.commit(tree, 't.txt', 't')
        sh(tree, 'tag', 'keep')
        sh(tree, 'checkout', '-q', 'main')
        self.stays(tree, 'or on a tag')

    def test_a_clone_with_submodules_stays(self):
        tree = self.clone()
        (tree / '.git' / 'modules' / 'sub').mkdir(parents=True)
        self.stays(tree, 'submodules')

    def test_only_our_work_trees_and_clones_that_we_may_delete(self):
        tree = self.clone(url='https://github.com/nmamano/isomux')
        for url in ('https://github.com/nmamano/isomux', 'git@github.com:NMamano/wallgame.git', '/somewhere/else', 'https://evil.example/bigospeedrun/site',
                    str(self.repos / 'isomux'), str(self.repos / 'bigospeedrun-x/../isomux')):
            sh(tree, 'remote', 'set-url', 'origin', url)
            self.stays(tree, 'not a clone that we may delete')
        for url in ('https://github.com/bigospeedrun/site.git', 'git@github.com:someone/proof.git', str(self.main), 'file://' + str(self.main)):
            sh(tree, 'remote', 'set-url', 'origin', url)
            self.assertEqual(len(self.go(delete=False)['deleted']), 1, url)
        sh(tree, 'remote', 'remove', 'origin')
        self.stays(tree, 'not a clone that we may delete')

    def test_a_work_tree_of_another_repository_or_with_a_wrong_registration_stays(self):
        os.rename(self.main, self.repos / 'isomux')
        self.main = self.repos / 'isomux'
        tree = self.worktree()
        self.stays(tree, 'another repository')
        os.rename(self.main, self.repos / 'bigospeedrun-site')
        (tree / '.git').write_text(f'gitdir: {self.repos}/bigospeedrun-site/.git/worktrees/dp-x\n')
        (self.repos / 'bigospeedrun-site/.git/worktrees/dp-x/gitdir').write_text('/elsewhere/.git\n')
        self.stays(tree, 'does not list it')

    def test_a_tree_that_a_process_uses_stays(self):
        tree = self.worktree()
        (tree / 'dist').mkdir()
        wait = 'import sys; print("up", flush=True); sys.stdin.read()'
        uses = (('cwd', dict(args=[sys.executable, '-c', wait], cwd=tree / 'dist')),
                ('an open file', dict(args=[sys.executable, '-c', 'import os; f = os.open("a.txt", 0); os.chdir("/"); ' + wait], cwd=tree)),
                ('a mapped file', dict(args=[sys.executable, '-c', 'import mmap, os; f = open("a.txt"); m = mmap.mmap(f.fileno(), 0, prot=mmap.PROT_READ); '
                                             'os.closerange(3, 50); os.chdir("/"); ' + wait], cwd=tree)),
                ('the command line', dict(args=[sys.executable, '-c', wait, f'--dir={tree}/dist'], cwd='/')))
        for what, spec in uses:
            process = subprocess.Popen(**spec, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
            try:
                self.assertEqual(process.stdout.readline(), 'up\n')
                self.stays(tree, 'in use: ' + what)
            finally:
                process.communicate('')
        process = subprocess.Popen([sys.executable, '-c', wait, f'{tree}-2'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        try:
            process.stdout.readline()
            self.assertEqual(len(self.go()['deleted']), 1)  # another tree with a longer name
        finally:
            process.communicate('')

    def test_delete_refuses_outside_the_process_namespace_of_the_host(self):
        tree = self.worktree()
        with patch.object(tp, 'HOST_PID_NAMESPACE', 1), self.assertRaisesRegex(RuntimeError, 'process namespace'):
            self.go()
        self.assertTrue(tree.exists())

    def test_a_file_that_vanishes_during_the_survey_is_a_skip_and_a_good_run(self):
        tree, loose = self.worktree('dp-a'), self.base / 'dp-loose'
        loose.mkdir(); (loose / 'busy').write_text('x'); (tree / 'busy').write_text('x')
        real = os.lstat
        def lstat(path, **kwargs):
            if os.path.basename(path) == 'busy':
                raise FileNotFoundError(path)
            return real(path, **kwargs)
        with patch.object(tp.os, 'lstat', side_effect=lstat):
            result = self.go()
        self.assertEqual((result['deleted'], result['errors']), ([], []))
        self.assertEqual({(r['path'], r['reason']) for r in result['skipped']}, {(str(tree), 'changes now'), (str(loose), 'changes now')})
        self.assertIsNotNone(json.loads((self.root / tp.STATE).read_text())['last_ok'])
        self.assertTrue(tree.exists())

    def test_an_error_on_one_tree_does_not_stop_the_others_and_is_no_good_run(self):
        self.go()
        good = json.loads((self.root / tp.STATE).read_text())['last_ok']
        first, second = self.worktree('dp-a'), self.worktree('dp-b')
        real = tp.survey
        with patch.object(tp, 'survey', side_effect=lambda p: (_ for _ in ()).throw(OSError('x')) if p == first else real(p)):
            result = self.go(after=2 * LATER)
        self.assertEqual(([r['path'] for r in result['deleted']], [r['path'] for r in result['errors']]), ([str(second)], [str(first)]))
        self.assertEqual(json.loads((self.root / tp.STATE).read_text())['last_ok'], good)


if __name__ == '__main__':
    unittest.main()
