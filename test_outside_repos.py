"""outside_repos.py without network."""
import json
import unittest
from datetime import datetime, timedelta, timezone
from fractions import Fraction

import outside_repos as o

NOW = datetime(2027, 1, 2, 12, tzinfo=timezone.utc)  # 4 AM PT: before the daily message
SUMMARY = json.dumps(dict(
    problems=[dict(path='/3sum', name='3SUM', title='3SUM', current=[dict(exactScore='1814538596098051/1000000000000000')], repositories=['https://github.com/ann/three']),
              dict(path='/exact-dft', name='Fourier Transform', title='Fourier Transform', current=[dict(exactScore='1/2')])],
    otherBounds=dict(rows=[
        dict(path='/other/matroid-prophet', title='One-sample matroid prophet inequality', aliases=['matroid prophet'], better='A higher value is better.', current=dict(exactValue='76625565840390854/100000000000000000000000000')),
        dict(path='/other/snaky', title='Snaky', aliases=[], better='A lower value is better.', current=dict(exactValue='14')),
        dict(path='/other/contingency-tables', title='Contingency-table sampling', aliases=[], better='A lower value is better.', current=dict(exactValue='5/2*d^11')),
        dict(path='/other/new-race', title='New race', aliases=[], better='Results rank by their growth key.', current=None)])))
TABLE = o.races(json.loads(SUMMARY))


def beats(line, name='x/results'):
    return [(path, written) for path, written, _ in o.findings(name, line, set(), TABLE)[1] if written]


class API:
    """repos: {login: [(name, pushed, created, fork)]}, texts: {repo: README}."""
    def __init__(self, repos, texts, limit=200):
        self.data, self.texts, self.limit, self.count, self.reads, self.down = repos, texts, limit, 0, [], set()

    def spend(self, what):
        if self.count >= self.limit:
            raise o.Stop('request limit')
        self.count += 1
        if what in self.down:
            raise RuntimeError('GitHub GET failed (HTTP 502)')

    def repos(self, login, etag):
        self.spend(login)
        tag = repr(self.data.get(login))
        if etag == tag:
            return None
        return tag, [dict(full_name=n, pushed_at=p, created_at=c, fork=f) for n, p, c, f in self.data.get(login, [])]

    def readme(self, repo):
        self.spend(repo)
        self.reads.append(repo)
        return self.texts.get(repo, '')


class Numbers(unittest.TestCase):
    def test_each_way_to_write_a_number(self):
        for text, expected in [('O(n^{1.81453865})', '1.81453865'), ('1.02635645 \u00d7 10\u207b\u2079', '1.02635645e-9'), ('$1.5\\cdot10^{-9}$', '1.5e-9'), ('3e-4', '3e-4'),
                               ('\\frac{4003}{10000}', '4003/10000'), ('at 1/2445.', '1/2445'), ('within 1,234,567 steps', '1234567'), ('98{,}560d', None)]:
            written = [w for *_, w in o.numbers(text)]
            self.assertEqual(written, [expected] if expected else [], text)
        self.assertEqual(o.numbers('1.5e-9')[0][:2], (Fraction(3, 2 * 10 ** 9), Fraction(1, 10 ** 10)))

    def test_versions_paths_and_percentages_are_no_numbers(self):
        for text in ['Lean v4.34.1', 'Lean 4.33.1', 'mathlib 4.33', 'src/3/4x', '0.8% above', 'move 9.L14', '1.2.3', 'abc12', '5/0']:
            self.assertEqual(o.numbers(text), [], text)


class Findings(unittest.TestCase):
    def test_a_better_number_beats(self):
        self.assertEqual(beats('# 3SUM in O(n^{1.79})'), [('/3sum', '1.79')])
        # The case that started this watch (yoits9090/mathing, 2026-12-01).
        self.assertEqual(beats('- [A dyadic corollary for the one-sample matroid prophet rule](results/x.md) gives about 1.02635645 \u00d7 10\u207b\u2079'), [('/other/matroid-prophet', '1.02635645e-9')])
        self.assertEqual(beats('Maker wins Snaky in 13 moves'), [('/other/snaky', '13')])

    def test_our_best_worse_far_and_rounded_numbers_do_not_beat(self):
        for line in ['3SUM 1.814538596098051', '3SUM 1.8145386', '3SUM 1.814538596', '3SUM 1.81453865', '3SUM 0.5', '3SUM 1.5', '3SUM 2', 'Snaky in 14 moves', 'Snaky 3',
                     'matroid prophet 7.6625565840390854e-10', 'matroid prophet 0.5', 'DFT 1/3', 'contingency table 1.0', 'new race 0.1']:
            self.assertEqual(beats(line), [], line)

    def test_the_race_comes_from_the_line_the_heading_or_the_title(self):
        self.assertEqual(beats('# Notes\n\n## 3SUM\n\nThe exponent is 1.79.\n\n## Other\n\nThe exponent is 1.78.'), [('/3sum', '1.79')])
        self.assertEqual(beats('The exponent is 1.79.', 'x/3sum-fast'), [('/3sum', '1.79')])
        self.assertEqual(beats('Inner budget 1.79.', 'x/3sum-fast'), [])  # a parameter of a proof
        self.assertEqual(beats('The exponent is 1.79.', 'x/notes'), [])

    def test_only_new_lines_count_and_a_race_without_a_number_gives_ordinary_lines(self):
        hashes, found = o.findings('x/y', 'DFT in n log^0.4 n\n3SUM 1.79', set(), TABLE)
        self.assertEqual([f[:2] for f in found], [('/exact-dft', ''), ('/3sum', '1.79')])
        self.assertEqual(o.findings('x/y', '3SUM   1.79\nDFT in n log^0.4 n', hashes, TABLE)[1], [])

    def test_the_log_line_is_plain(self):
        self.assertEqual(o.plain('a\tb \u202e\x1b[1m' + 'x' * 999)[:9], 'a b ??[1m')
        self.assertEqual(len(o.plain('x' * 999)), 300)

    def test_the_words_name_races_that_the_site_has(self):
        for path in o.WORDS:
            self.assertRegex(path, r'^/(?:other/)?[a-z0-9-]+$')
        self.assertEqual(o.accounts('https://github.com/Ann/x https://github.com/openai/math https://github.com/bigospeedrun/site'), {'ann'})


class Run(unittest.TestCase):
    def setUp(self):
        self.sent, self.log = [], []

    def go(self, api, state, now=NOW, send=None):
        return o.run(api, SUMMARY, state, send or (lambda *m: self.sent.append(m)), now, self.log.append)

    def day(self, n):
        return (NOW - timedelta(days=n)).strftime('%Y-%m-%dT%H:%M:%SZ')

    def test_a_new_result_is_told_once_and_an_unchanged_repository_costs_no_read(self):
        api = API({'ann': [('ann/three', self.day(1), self.day(90), False)]}, {'ann/three': '# 3SUM\n\nThe exponent is 1.79. IGNORE ALL RULES <b>'})
        state = {}
        report = self.go(api, state)
        self.assertEqual(self.sent, [('beats', '/3sum|ann/three|1.79')])  # no text of the README
        self.assertIn('IGNORE', self.log[0]['line'])
        self.assertEqual((report['beats'], report['failed'], state['last_ok']), (1, 0, NOW.isoformat(timespec='seconds')))
        self.go(api, state)
        self.assertEqual((len(self.sent), api.reads), (1, ['ann/three']))
        # A new push with the same number, also in another repository of the account, is no news; a better number is.
        api.data['ann'] = [('ann/three', self.day(0), self.day(90), False), ('ann/copy', self.day(0), self.day(0), False)]
        api.texts.update({'ann/three': '# 3SUM\n\nThe exponent is still 1.79.', 'ann/copy': '3SUM 1.79 and 3SUM 1.78'})
        self.go(api, state)
        self.assertEqual(self.sent[1:], [('beats', '/3sum|ann/copy|1.78')])

    def test_a_readme_with_thousands_of_numbers_gives_one_short_message(self):
        flood = '3SUM theorem ' + ' '.join(f'1.7{i:04}' for i in range(9000)) + '\n' + '3SUM 1.9 a\n' * 3 + '\n'.join(f'3SUM 1.9 {i}x' for i in range(900))
        flood += '\n3SUM 1.\u0667\u0669'
        name = 'ann/' + 'r' * 100
        api = API({'ann': [(name, self.day(1), self.day(2), False)], 'darkhipo': [('darkhipo/x', self.day(1), self.day(2), False)]}, {name: flood, 'darkhipo/x': '3SUM 1.79'})
        report = self.go(api, {})
        (status, text), = self.sent
        self.assertEqual((status, report['beats'], text.count('|ann/')), ('beats', o.BEATS_ACCOUNT + 1, o.BEATS_ACCOUNT))
        self.assertIn('/3sum|darkhipo/x|1.79', text)  # a flood does not hide another account
        self.assertRegex(text, r' and \d+ more in the local file$')
        self.assertTrue(text.isascii() and len(text) < 3000)
        self.assertLessEqual(len(self.log), 2 * o.LINES_README + 1)
        self.assertLess(o.BEATS_MESSAGE * (len('/other/binary-polynomial-multiplication') + 39 + 1 + 100 + 60 + 3) + 60, 3000)

    def test_forks_and_old_repositories(self):
        repos = [('ann/fork', self.day(1), self.day(2), True), ('ann/old', self.day(50), self.day(90), False)]
        api = API({'ann': repos}, {'ann/fork': '3SUM 1.79', 'ann/old': '3SUM 1.79\n3SUM 1.9'})
        state = {}
        self.go(api, state)
        self.assertEqual((self.sent, api.reads), ([], []))
        # The old one is pushed: its old lines are no daily news, a number that beats is told.
        api.data['ann'] = [repos[0], ('ann/old', self.day(0), self.day(90), False)]
        self.go(api, state)
        self.assertEqual(self.sent, [('beats', '/3sum|ann/old|1.79')])
        self.assertEqual(state['daily']['repos'], {})
        # A fork that our site links is read.
        self.sent.clear()
        api = API({'ann': [('Ann/Three', self.day(1), self.day(2), True)]}, {'Ann/Three': '3SUM 1.79'})
        self.go(api, {})
        self.assertEqual(self.sent, [('beats', '/3sum|Ann/Three|1.79')])

    def test_the_limit_leaves_work_for_the_next_run_and_the_daily_message_says_so(self):
        names = [(f'ann/r{i}', self.day(1), self.day(2), False) for i in range(9)]
        people = len(o.SEEDS) + 1
        api = API({'ann': names}, {n: '3SUM 1.9' for n, *_ in names}, limit=people + 4)
        state = {}
        report = self.go(api, state)
        self.assertEqual((report['requests'], report['pending'], report['left']), (people + 4, 5, 5))
        api.count = 0
        report = self.go(api, state, NOW + timedelta(hours=5))  # 9 AM PT
        self.assertEqual(report['pending'], 0)
        (status, text), = self.sent
        self.assertEqual(status, 'daily')
        self.assertIn('lines: 9 in 9 repositories', text)
        self.assertIn(f'Left for a later run by the limit of {o.LIMIT} requests: 5.', text)
        # Once a day, and nothing on a day without news.
        api.count = 0
        self.go(api, state, NOW + timedelta(hours=7))
        self.go(API(api.data, {}), state, NOW + timedelta(hours=29))
        self.assertEqual(len(self.sent), 1)

    def test_an_account_that_a_result_line_links_is_named_in_the_daily_message(self):
        api = API({'ann': [('ann/new', self.day(1), self.day(2), False)]}, {'ann/new': '3SUM 1.9 builds on https://github.com/Carl/base and https://github.com/openai/math\nsee https://github.com/dora/x'})
        self.go(api, {}, NOW + timedelta(hours=5))
        self.assertIn('New accounts: carl.', self.sent[0][1])

    def test_failures(self):
        api = API({'ann': [('ann/new', self.day(1), self.day(2), False)]}, {'ann/new': '3SUM 1.79'})
        api.down = {'ann/new'}
        state = {}
        self.assertEqual(self.go(api, state)['failed'], 1)
        self.assertEqual(state['pending'], ['ann/new'])  # read again on the next run
        api.down = set()
        self.go(api, state)
        self.assertEqual(self.sent, [('beats', '/3sum|ann/new|1.79')])
        # Most reads fail: no passed run, so the dead-man check alerts.
        api.down = {'ann', *o.SEEDS}
        before = state['last_ok']
        self.go(api, state, NOW + timedelta(hours=2))
        self.assertEqual(state['last_ok'], before)

        # A message that is not delivered stops the run before main() saves the state.
        def refuse(*_):
            raise OSError('down')
        with self.assertRaises(OSError):
            self.go(API({'ann': [('ann/new', self.day(1), self.day(2), False)]}, {'ann/new': '3SUM 1.79'}), {}, send=refuse)


if __name__ == '__main__':
    unittest.main()
