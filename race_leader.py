#!/usr/bin/env python3
"""Give the Discord role "Race leader" to the players who lead a race on bigospeedrun.com (Nil, 2027-01-02, task 95b40dd2).

Each hour, after the refresh, the systemd user timer bigospeedrun-race-leader.timer runs this script. It reads the site's
public leader data (records-feed.json) and the reviewed list of players with a known Discord account. A listed player gets
the role when one of their names is an author of a leading row (on the directed shortest paths board: of a frontier row), and
loses it when none is. It sends no message and never touches another role.

The list is ~/nil/bigospeedrun-notes/race-leader-accounts.json. It stays out of this public repository, because it links people
to accounts. Only a person adds an entry, after the check in WATCH_RUNBOOK.md (Race leader role):
  {"role": "<role id>", "accounts": [{"discord": "<user id>", "names": ["<name on the site>"], "proof": "<link>"}]}

Limits: at most MAX_CHANGES changes in one run; more means a data problem, so it changes nothing. It also changes nothing when the
site data looks incomplete, or when the role has a permission (its own or in a channel), another name, or stands above the role
of the bot. A name that no row of the site has is a changed name: that player keeps the present state. Each of these cases is the `problem` of the run, and
the dead-man item race-leader (deadman.py) tells the lead.

The bot token is read from the file named in .git/watch-office.json and never printed. .git/race-leader.json keeps the ids that got
the role from this script, so a player who leaves the list loses it.
"""
import argparse
import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import deadman as d

ROOT = Path(__file__).resolve().parent
STATE = '.git/race-leader.json'
ACCOUNTS = Path.home() / 'nil/bigospeedrun-notes/race-leader-accounts.json'
FEED = 'https://bigospeedrun.com/records-feed.json'
ROLE_NAME = 'Race leader'
MAX_CHANGES = 5
MIN_RACES = 25  # the site had 35 boards on 2027-01-02
MAX_FEED = 5_000_000
ID = re.compile(r'\d{15,20}')


class Discord:
    def __init__(self, root):
        config = json.loads((root / d.WATCH_OFFICE).read_text())
        self.guild = config['discord_guild']
        self.token_file = Path(config['discord_token_file'])

    def call(self, path, method='GET'):
        headers = {'Authorization': 'Bot ' + self.token_file.read_text().strip(),
                   'User-Agent': 'DiscordBot (https://bigospeedrun.com, 1)', 'X-Audit-Log-Reason': 'Race leader: site leader data'}
        request = urllib.request.Request('https://discord.com/api/v10/' + path, method=method, headers=headers,
                                         data=b'' if method == 'PUT' else None)
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = response.read()
        time.sleep(0.3)
        return json.loads(raw) if raw.strip() else None

    def roles(self):
        return self.call(f'guilds/{self.guild}/roles')

    def bot_roles(self):
        return self.call(f"guilds/{self.guild}/members/{self.call('users/@me')['id']}")['roles']

    def channel_allows(self):
        """The ids of the roles and members that some channel gives a permission."""
        return {o['id'] for c in self.call(f'guilds/{self.guild}/channels')
                for o in c.get('permission_overwrites', []) if str(o['allow']) != '0'}

    def member_roles(self, user):
        """The role ids of a member, or None when the account is not on the server."""
        try:
            return self.call(f'guilds/{self.guild}/members/{user}')['roles']
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None
            raise

    def give(self, user, role):
        self.call(f'guilds/{self.guild}/members/{user}/roles/{role}', 'PUT')

    def take(self, user, role):
        self.call(f'guilds/{self.guild}/members/{user}/roles/{role}', 'DELETE')


def fetch_feed():
    request = urllib.request.Request(FEED, headers={'User-Agent': 'BigOSpeedrunWatch/1.0'})
    with urllib.request.urlopen(request, timeout=30) as response:
        raw = response.read(MAX_FEED + 1)
    if len(raw) > MAX_FEED:
        raise ValueError('the leader data is too large')
    return json.loads(raw)


def name_key(name):
    return unicodedata.normalize('NFC', name).strip()


def leaders(feed):
    """({name: [race slugs it leads]}, all names on the site). Raises when the data looks incomplete."""
    leading, known, led = {}, set(), 0
    for board in feed['boards']:
        rows = {row['id']: row for row in board['records']}
        known.update(name_key(name) for row in rows.values() for name in row['authors'])
        top = board.get('frontier') or ([board['leader']] if board.get('leader') else [])
        if (rows and not top) or any(i not in rows for i in top):
            raise ValueError('no leader row for ' + str(board.get('slug')))
        led += bool(top)
        for name in {name_key(name) for i in top for name in rows[i]['authors']}:
            leading.setdefault(name, []).append(board['slug'])
    if led < MIN_RACES:
        raise ValueError(f'only {led} races with a leader in the site data')
    return leading, known


def read_accounts(path):
    data = json.loads(path.read_text())
    users = [a['discord'] for a in data['accounts']]
    if not ID.fullmatch(data['role']) or any(not ID.fullmatch(u) for u in users) or len(set(users)) != len(users):
        raise ValueError('a wrong or repeated id in the account list')
    if any(not a['names'] or not str(a['proof']).startswith('https://') for a in data['accounts']):
        raise ValueError('an account without a name or a proof link')
    return data['role'], data['accounts']


def check_role(roles, bot_roles, role_id, channel_allows=()):
    role = next((r for r in roles if r['id'] == role_id), None)
    if role is None or role['name'] != ROLE_NAME or role.get('managed'):
        raise ValueError('the role is not there or has another name')
    if str(role['permissions']) != '0' or role_id in channel_allows:
        raise ValueError('the role has a permission')
    # Discord: a higher position ranks first; for equal positions, the lower id.
    rank = lambda r: (r['position'], -int(r['id']))
    if max((rank(r) for r in roles if r['id'] in bot_roles), default=(-1, 0)) <= rank(role):
        raise ValueError('the role stands above the role of the bot')


def save(path, state):
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(state, indent=2) + '\n')
    tmp.replace(path)


def run(root, discord, feed, accounts, now=None, dry_run=False, limit=MAX_CHANGES):
    now = now or datetime.now(timezone.utc)
    path = root / STATE
    state = json.loads(path.read_text()) if path.exists() else {}
    role, listed = accounts
    leading, known = leaders(feed)
    check_role(discord.roles(), discord.bot_roles(), role, discord.channel_allows())
    given = set(state.get('given', []))
    changes, problem = [], None
    unknown = [a['discord'] for a in listed if not any(name_key(n) in known for n in a['names'])]
    for user in [a['discord'] for a in listed] + sorted(given - {a['discord'] for a in listed}):
        if user in unknown:
            continue
        races = sorted({slug for a in listed if a['discord'] == user for n in a['names'] for slug in leading.get(name_key(n), [])})
        have = discord.member_roles(user)
        if have is None:
            given.discard(user)
        elif bool(races) != (role in have):
            changes.append(('give' if races else 'take', user, races))
        elif races:
            given.add(user)  # also after a lost state file, or when a person gave the role: off the list, off the role
        else:
            given.discard(user)
    if unknown:
        problem = 'no row of the site has the name of the Discord account ' + ', '.join(unknown)
    report = dict(leading=len(leading), listed=len(listed), changes=[dict(do=do, user=user, races=races) for do, user, races in changes])
    if len(changes) > limit:
        problem, changes = f'{len(changes)} role changes in one run, more than {limit}; nothing changed, a person checks', []
    if dry_run:
        return dict(report, problem=problem, dry_run=True)
    for do, user, _ in changes:
        if do == 'give':
            # Saved first: when this run stops here, the next one still knows that the role can come from this script.
            save(path, dict(state, given=sorted(given | {user})))
            discord.give(user, role)
            given.add(user)
        else:
            discord.take(user, role)
            given.discard(user)
    save(path, dict(given=sorted(given), last_ok=now.isoformat(timespec='seconds'), problem=problem, last_report=report))
    return dict(report, problem=problem)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--dry-run', action='store_true', help='read only: print the changes that a run would make')
    parser.add_argument('--max-changes', type=int, default=MAX_CHANGES, help='for one run by hand, after a person checked the dry run')
    args = parser.parse_args()
    try:
        report = run(ROOT, Discord(ROOT), fetch_feed(), read_accounts(ACCOUNTS), dry_run=args.dry_run, limit=args.max_changes)
    except Exception as error:
        # No traceback: it could quote fetched text. The dead-man item alerts when runs stop passing.
        print('race leader: failed: ' + d.safe_text(type(error).__name__ + ': ' + str(error), 300))
        sys.exit(1)
    print('race leader: ' + d.safe_text(json.dumps(report), 1500))


if __name__ == '__main__':
    main()
