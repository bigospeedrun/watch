import json, tempfile, unittest
from datetime import datetime, timezone
from pathlib import Path
import race_leader as rl

NOW = datetime(2027, 1, 2, 9, 55, tzinfo=timezone.utc)
ROLE, BOT, ANN, BEN, CAT = ('1' * 17 + str(n) for n in range(5))


class FakeDiscord:
    def __init__(self, members, **role):
        self.members = {u: list(r) for u, r in members.items()}; self.calls = []; self.fail = None
        self.role = dict(dict(id=ROLE, name='Race leader', permissions='0', managed=False, position=1), **role)
    def roles(self): return [dict(id=BOT, name='bot', permissions='8', managed=True, position=2), self.role]
    def bot_roles(self): return [BOT]
    allows = ()
    def channel_allows(self): return self.allows
    def member_roles(self, user): return self.members.get(user)
    def give(self, user, role):
        if self.fail: raise self.fail
        self.calls.append(('give', user)); self.members[user].append(role)
    def take(self, user, role): self.calls.append(('take', user)); self.members[user].remove(role)


def board(slug, leader, **rows):
    return dict(slug=slug, leader=leader, records=[dict(id=i, authors=a) for i, a in rows.items()])


class RaceLeaderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.root = Path(self.tmp.name); (self.root / '.git').mkdir()
        self.feed = dict(boards=[board(f'race-{n}', 'a', a=['Nobody']) for n in range(rl.MIN_RACES)])
        self.main = board('apsp', 'x', x=['Ann', 'Ben'], y=['Cat'])
        self.feed['boards'].append(self.main)
        self.listed = [dict(discord=u, names=[n], proof='https://x') for u, n in ((ANN, 'Ann'), (BEN, 'Ben'), (CAT, 'Cat'))]
        self.discord = FakeDiscord({ANN: [], BEN: ['77'], CAT: []})
    def tearDown(self): self.tmp.cleanup()
    def go(self, **options): return rl.run(self.root, self.discord, self.feed, (ROLE, self.listed), NOW, **options)
    def state(self): return json.loads((self.root / rl.STATE).read_text())

    def test_every_author_of_the_leading_row_gets_it_once_and_a_new_leader_takes_it_over(self):
        self.assertIsNone(self.go()['problem']); self.go()
        self.assertEqual(self.discord.calls, [('give', ANN), ('give', BEN)])
        self.assertEqual(self.discord.members[BEN], ['77', ROLE], 'another role stays')
        self.main['leader'] = 'y'; self.discord.calls.clear(); self.go()
        self.assertEqual(self.discord.calls, [('take', ANN), ('take', BEN), ('give', CAT)])
        self.assertEqual((self.state()['given'], self.state()['last_ok']), ([CAT], NOW.isoformat(timespec='seconds')))

    def test_a_frontier_row_leads_and_a_second_race_keeps_the_role(self):
        self.main.update(leader=None, frontier=['x', 'y']); self.go()
        self.assertEqual(len(self.discord.calls), 3)
        self.main.update(frontier=['x']); self.feed['boards'].append(board('3sum', 'z', z=['Cat'])); self.discord.calls.clear(); self.go()
        self.assertEqual(self.discord.calls, [])

    def test_a_dry_run_writes_nothing(self):
        report = self.go(dry_run=True)
        self.assertEqual([c['do'] for c in report['changes']], ['give', 'give'])
        self.assertEqual((self.discord.calls, (self.root / rl.STATE).exists()), ([], False))

    def test_more_changes_than_the_limit_change_nothing(self):
        self.listed = [dict(discord=f'{n:017}', names=['Ann'], proof='https://x') for n in range(rl.MAX_CHANGES + 1)]
        self.discord.members = {a['discord']: [] for a in self.listed}
        self.assertIn('6 role changes', self.go()['problem']); self.assertEqual(self.discord.calls, []); self.assertIn('6 role', self.state()['problem'])
        self.assertEqual(len(self.go(dry_run=True)['changes']), 6, 'a person sees them')
        self.listed.pop(); self.assertIsNone(self.go()['problem']); self.assertEqual(len(self.discord.calls), rl.MAX_CHANGES)
        for roles in self.discord.members.values(): roles.clear()
        self.listed.append(dict(discord='9' * 17, names=['Ann'], proof='https://x')); self.discord.members['9' * 17] = []; self.discord.calls.clear()
        self.assertIsNone(self.go(limit=6)['problem']); self.assertEqual(len(self.discord.calls), 6)

    def test_incomplete_site_data_changes_nothing(self):
        self.go(); self.discord.calls.clear(); whole = self.feed['boards']
        for boards in (whole[:3], whole[:-1] + [dict(self.main, leader=None)], whole[:-1] + [dict(self.main, leader='gone')]):
            self.feed = dict(boards=boards)
            with self.assertRaises(ValueError): self.go()
        self.assertEqual(self.discord.calls, [])

    def test_a_changed_name_keeps_the_role_and_is_a_problem(self):
        self.go(); self.discord.calls.clear(); self.main['records'][0]['authors'] = ['Annabel', 'Ben']
        self.assertIn(ANN, self.go()['problem']); self.assertEqual(self.discord.calls, []); self.assertIn(ANN, self.state()['given'])

    def test_a_player_who_leaves_the_list_loses_it_and_one_who_left_the_server_is_skipped(self):
        self.go(); self.discord.calls.clear(); self.listed = self.listed[1:]; del self.discord.members[BEN]; self.go()
        self.assertEqual((self.discord.calls, self.state()['given']), ([('take', ANN)], []))

    def test_a_player_who_has_the_role_already_also_loses_it_when_they_leave_the_list(self):
        self.discord.members[ANN] = [ROLE]; self.go(); self.assertIn(ANN, self.state()['given'])
        self.discord.calls.clear(); self.listed = self.listed[1:]; self.go()
        self.assertEqual(self.discord.calls, [('take', ANN)])

    def test_a_channel_permission_of_the_role_changes_nothing(self):
        self.discord.allows = {ROLE}
        with self.assertRaises(ValueError): self.go()
        self.assertEqual(self.discord.calls, [])

    def test_a_run_that_stops_at_a_change_still_remembers_it(self):
        self.discord.fail = OSError('x')
        with self.assertRaises(OSError): self.go()
        self.assertEqual(self.state()['given'], [ANN])

    def test_a_wrong_role_changes_nothing(self):
        for bad in (dict(permissions='8'), dict(name='Maintainer'), dict(managed=True), dict(position=3), dict(id='5' * 18)):
            self.discord = FakeDiscord({ANN: []}, **bad)
            with self.subTest(bad), self.assertRaises(ValueError): self.go()
            self.assertEqual(self.discord.calls, [])
        # Equal positions: the lower id ranks first, as on our server for the bot role.
        roles = [dict(id='10', name='bot', permissions='8', position=1), dict(id='11', name=rl.ROLE_NAME, permissions='0', position=1)]
        rl.check_role(roles, ['10'], '11')

    def test_the_account_list_needs_ids_names_and_proof(self):
        path = self.root / 'a.json'; good = dict(role=ROLE, accounts=self.listed)
        path.write_text(json.dumps(good)); self.assertEqual(rl.read_accounts(path)[0], ROLE)
        for change in (dict(role='x'), dict(accounts=self.listed * 2), dict(accounts=[dict(self.listed[0], names=[])]), dict(accounts=[dict(self.listed[0], proof='told us')])):
            path.write_text(json.dumps(dict(good, **change)))
            with self.subTest(change), self.assertRaises(ValueError): rl.read_accounts(path)


if __name__ == '__main__':
    unittest.main()
