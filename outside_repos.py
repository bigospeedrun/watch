#!/usr/bin/env python3
"""Watch the public GitHub repositories of the accounts behind our boards for new results (Lead, 2027-01-02).

On 2026-12-11 we found by chance that yoits9090/mathing had led three boards for 9 days. Runs every 2 hours from the systemd
user timer bigospeedrun-outside-repos.timer.

Accounts: each GitHub account that the public race summary of the site (chat-knowledge.json) links, without SKIP, plus SEEDS.
An account stays on the list. One GET for each account lists its repositories, newest push first (a stored ETag makes an
unchanged list free). Each repository with a new push, no fork unless our site links it, costs one GET of its README.
A README line counts when it is new, names one of our races (in the line, else in the nearest heading, else in the title or the
repository name) and has a number. It "beats" when a number is better than our listed best and not absurdly far from it.

Messages go through a signed Isomux webhook to BOS Ops & Records:
  beats  at once: race, repository and number, once for each account, race and number; at most BEATS_RUN a run and
         BEATS_ACCOUNT for each account, and the last message says how many more there are
  daily  one message after DAILY_HOUR (PT), when there is something: how many other result lines in which repositories, new
         accounts that these lines link, work left over by LIMIT, accounts that failed
README text is untrusted data. A message holds only our race names, repository names and numbers; the lines themselves go to
.git/outside-repos-lines.jsonl (one line of ASCII each, capped). GET only: no clone, and no link of a README is opened.
A run stops at LIMIT requests; the next run goes on with the rest, the accounts with the oldest check first.
The dead-man item outside-repos (deadman.py) alerts when no run has passed for 6 h.

  outside_repos.py            one run
  outside_repos.py --quiet    the same, but it sends nothing (the first read: what it finds counts as told)
"""
import argparse
import hashlib
import hmac
import json
import re
import subprocess
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from fractions import Fraction
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
STATE = 'outside-repos.local.json'
LINES = '.git/outside-repos-lines.jsonl'
HOOK = '.git/outside-repos-hook.json'  # the answer of POST /api/webhooks (id, secret)
RACES = 'https://bigospeedrun.com/chat-knowledge.json'
PT = ZoneInfo('America/Los_Angeles')
DAILY_HOUR = 8
LIMIT = 200
WORKERS = 6
RECENT = timedelta(days=30)  # a repository without a push for longer is read only after its next push
README_CAP = 300_000
LINE_CAP = 300
# A README can hold thousands of numbers that beat. These caps keep the messages and the local file small (Reviewer, 2027-01-02).
LINES_README = 200  # numbers that beat, and ordinary lines, of one README copy
BEATS_ACCOUNT = 5  # numbers of one account in the messages of a run
BEATS_RUN = 40
BEATS_MESSAGE = 10  # fits in the 3,000 characters of a message with the longest names
# The repositories of the task that started this watch; their owners need no row on our boards.
SEEDS = ('yoits9090', 'jv1000', 'a-kapila', 'shea256', 'canghaimeng', 'darkhipo', 'bottlebrushes',
         # from the first daily message (2027-01-02): each has a repository on one of our races
         'clrs17', 'htbest', 'long-mathematics', 'luce442', 'nlebedev', 'yuand17')
# Our own accounts, organizations with their own watch or with too many pushes, and GitHub paths that are no account.
SKIP = {'bigospeedrun', 'nmamano', 'crocswap', 'openai', 'anthropics', 'google-deepmind', 'leanprover', 'leanprover-community',
        'user-attachments', 'sponsors', 'orgs', 'apps', 'marketplace', 'settings', 'features', 'topics', 'search', 'login', 'about'}
# Words for a race beside its name and its aliases in the summary (path of the race -> regular expression).
WORDS = {
    '/integer-multiplication': r'integer[- ]mult|multiply(?:ing)? integers|multiplication kappa',
    '/matrix-multiplication': r'matrix[- ]mult|\bomega\b',
    '/exact-dft': r'\bdft\b|\bfft\b|fourier transform',
    '/3sum': r'\b3-?sum\b|three-?sum',
    '/apsp': r'\bapsp\b|all[- ]pairs[- ]shortest',
    '/subset-sum': r'subset[- ]sum',
    '/3sat': r'\b3-?sat\b|\bk-?sat\b',
    '/integer-factoring': r'integer factor|factoring integers',
    '/directed-sssp': r'\bsssp\b|single[- ]source shortest|directed shortest',
    '/other/quasi-riemann': r'quasi-?riemann|zero-free half',
    '/other/catalan': r"catalan'?s? constant|\bmu\(G\)|irrationality (?:measure|exponent)",
    '/other/primitive-roots': r"primitive[- ]roots?|artin'?s",
    '/other/matroid-prophet': r'matroid prophet|prophet inequalit',
    '/other/contingency-tables': r'contingency[- ]tables?',
    '/other/average-sensitivity': r'average[- ]sensitivity',
    '/other/block-sensitivity': r'block[- ]sensitivity',
    '/other/van-der-waerden': r'van der waerden',
    '/other/unit-distance-grid': r'unit[- ]distance',
    '/other/snaky': r'\bsnaky\b',
    '/other/ordered-matrix-removal': r'matrix removal',
    '/other/heilbronn-triangle': r'heilbronn',
    '/other/haldane-gap': r'haldane',
    '/other/binary-polynomial-multiplication': r'polynomial mult',
    '/other/explicit-circuit-lower-bound': r'circuit lower bound',
    '/other/prime-gaps': r'(?:bounded|prime) gaps?|\bH_?1\b',
    '/other/critical-line-zeros': r'critical[- ]line|simple zeros',
    '/other/busy-beaver-zfc': r'busy beaver',
    '/other/sparse-squares': r'sparse squares?',
    '/other/union-closed': r'union[- ]closed|frankl',
    '/other/polynomial-factoring': r'polynomial factor|factor(?:ing|ization) (?:of )?polynomials?',
    '/other/walsh-hadamard-depth-two': r'walsh|hadamard',
    '/other/metric-tsp': r'metric tsp|\btsp\b',
    '/other/z-diophantine-in-q': r'diophantine',
}
# A number beats only in a line that can state a result: a heading, a line that names the race, or one of these words or signs.
# The other numbers of a proof (budgets, parameters) count as ordinary lines.
CLAIM = re.compile(r'\b(?:bounds?|exponent|theorem|proves?|proved|record|improv\w+|result|constant|rate|ratio|proportion|moves)\b|\bO\s*[*^]*\(|\\(?:le|ge)q?\b|[\u2264\u2265]', re.I)
REPO = re.compile(r'https?://github\.com/([A-Za-z0-9][A-Za-z0-9-]{0,38})/([A-Za-z0-9_.-]{1,100})')
FULL = re.compile(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}')


class Stop(Exception):
    """The request limit of this run, or a rate limit of GitHub."""


class GitHub:
    """GET requests through gh, at most `limit` of them."""
    def __init__(self, limit=LIMIT):
        self.limit = limit
        self.count = 0

    def get(self, path, *headers):
        """(status, etag, body). Any status other than 200, 304 and 404 raises."""
        if self.count >= self.limit:
            raise Stop('request limit')
        self.count += 1
        args = ['gh', 'api', '-i', '-X', 'GET', path]
        for header in headers:
            args += ['-H', header]
        out = subprocess.run(args, capture_output=True, timeout=60)
        head, _, body = out.stdout.decode('utf-8', 'replace').replace('\r\n', '\n').partition('\n\n')
        status = re.match(r'HTTP/\S+ (\d{3})', head)
        status = int(status[1]) if status else 0
        if status in (403, 429) and re.search(r'^x-ratelimit-remaining: 0$', head, re.I | re.M):
            raise Stop('rate limit')
        if status not in (200, 304, 404):
            raise RuntimeError(f'GitHub GET failed (HTTP {status})')
        etag = re.search(r'^etag: (.+)$', head, re.I | re.M)
        return status, etag[1].strip() if etag else '', body

    def repos(self, login, etag):
        """(etag, [repository...]), or None when the list did not change or the account is gone."""
        status, new, body = self.get(f'users/{login}/repos?sort=pushed&per_page=100', *(['If-None-Match: ' + etag] if etag else []))
        return (new, json.loads(body)) if status == 200 else None

    def readme(self, repo):
        status, _, body = self.get(f'repos/{repo}/readme', 'Accept: application/vnd.github.raw+json')
        return body[:README_CAP] if status == 200 else ''


# ---- the numbers of a line ----

SUPER = str.maketrans('\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207b', '0123456789-')


def fraction(text):
    try:
        return Fraction(text)
    except (ValueError, ZeroDivisionError):
        return None


SCI = re.compile(r'(?<![\w.])(\d{1,40}(?:\.\d{1,60})?)(?:\s*(?:\\cdot|\\times|\u00d7|\u00b7|\*)\s*10\s*\^\s*\{?\s*(-?\d{1,3})\s*\}?|[eE](-?\d{1,3})(?![\w.]))')
TEX = re.compile(r'\\[dt]?frac\s*\{\s*(\d{1,400})\s*\}\s*\{\s*(\d{1,400})\s*\}')
SLASH = re.compile(r'(?<![\w./-])(\d{1,400})\s*/\s*(\d{1,400})(?![\w/.-]*\w)')
DECIMAL = re.compile(r'(?<![\w.])(?<!v)(\d{1,40}\.\d{1,400})(?!\.?\d|[A-Za-z]{2}|\s?\\?%)')
WHOLE = re.compile(r'(?<![\w.,/#-])(\d{1,12})(?![\w,/%-]|\.\w)')


def numbers(line):
    """[(value, size of the last written digit, as written)] of a README line. A version such as 4.34.1 is no number."""
    line = re.sub('[\u2070\u00b9\u00b2\u00b3\u2074-\u2079\u207b]+', lambda m: '^{' + m[0].translate(SUPER) + '}', line)
    line = re.sub(r'(?<=\d)(?:\{,\}|,)(?=\d{3}(?!\d))', '', line)
    line = re.sub(r'\b(?:lean|mathlib|python|version|v)\s*v?\d+(?:\.\d+)+\S*', ' ', line, flags=re.I)
    found = []

    def take(pattern, read):
        nonlocal line
        for match in pattern.finditer(line):
            item = read(match)
            if item and item[0] is not None:
                found.append(item)
        line = pattern.sub(' ', line)

    def digits(text):
        return Fraction(1, 10 ** len(text.partition('.')[2]))

    def sci(m):
        scale = Fraction(10) ** int(m[2] or m[3])
        return fraction(m[1]) * scale, digits(m[1]) * scale, f'{m[1]}e{int(m[2] or m[3])}'
    take(SCI, sci)
    take(TEX, lambda m: (fraction(f'{m[1]}/{m[2]}'), Fraction(0), f'{m[1]}/{m[2]}'))
    take(SLASH, lambda m: (fraction(f'{m[1]}/{m[2]}'), Fraction(0), f'{m[1]}/{m[2]}'))
    take(DECIMAL, lambda m: (fraction(m[1]), digits(m[1]), m[1]))
    take(WHOLE, lambda m: (fraction(m[1]), Fraction(1), m[1]))
    return found


# ---- the races ----

def races(summary):
    """[{path, words, best, lower}] from the public race summary. best is None for a race whose results are no single number:
    its lines go to the daily message."""
    out = []

    def add(path, names, score, lower):
        words = [re.escape(n).replace(r'\ ', r'[- ]') for n in names if n]
        if path in WORDS:
            words.append(WORDS[path])
        out.append(dict(path=path, words=re.compile('|'.join(words), re.I), best=fraction(score or ''), lower=lower))
    for p in summary['problems']:
        # The exponent boards. The score of any other Big O board is a key, not the number that a README states.
        plain = p['path'] in ('/3sum', '/apsp', '/subset-sum', '/matrix-multiplication') and p.get('current')
        if p['path'] not in ('/apsp/randomized-word-ram', '/integer-factoring-randomized'):  # the same words as their first board
            add(p['path'], [p['name'], p['title']], p['current'][0].get('exactScore') if plain else None, True)
    for r in summary['otherBounds']['rows']:
        better = r.get('better') or ''
        score = (r.get('current') or {}).get('exactValue') if better.startswith(('A lower value', 'A higher value')) else None
        add(r['path'], [r['title'], *(r.get('aliases') or [])], score, not better.startswith('A higher'))
    return out


def better(race, value, size, written):
    best = race['best']
    if best is None or value <= 0:
        return False
    if best.denominator != 1 and '/' not in written and 'e' not in written and len(written.replace('.', '').strip('0')) < 3:
        return False  # "1.5" beside an exponent of 1.8145 is a remark, not a record
    if best.denominator != 1 and size >= 1:
        return False
    off = Fraction(0) if best.denominator == 1 else size  # our best, rounded in the README, is not better than itself
    if race['lower']:
        return best * Fraction(7, 10) <= value and value + off <= best and value < best
    return best + off <= value <= best * (50 if best < Fraction(1, 20) else Fraction(3, 2)) and value > best


def plain(line):
    return re.sub(r'[^ -~]', '?', ' '.join(line.split()))[:LINE_CAP]


def line_hash(line):
    return hashlib.sha256(' '.join(line.split()).encode()).hexdigest()[:12]


def findings(repo, text, known, table):
    """(hashes of all lines, [(race path, number that beats or '', line)]) of a README; known: the hashes of its last copy."""
    heading = re.search(r'^#\s+(.+)$', text, re.M)
    title = repo.split('/')[1].replace('-', ' ').replace('_', ' ') + ' ' + (heading[1] if heading else '')
    about = [r for r in table if r['words'].search(title)]
    section, hashes, found = [], set(), []
    for line in text.splitlines():
        if not line.strip():
            continue
        here = [r for r in table if r['words'].search(line)]
        if re.match(r'#{1,6}\s', line):
            section = here
        h = line_hash(line)
        hashes.add(h)
        if h in known:
            continue
        values = numbers(line)
        claim = here or line.startswith('#') or CLAIM.search(line)
        for race in (here or section or about) if values else []:
            best = [w for v, size, w in values if better(race, v, size, w)] if claim else []
            found += [(race['path'], w, line) for w in dict.fromkeys(best)] or [(race['path'], '', line)]
    return hashes, found


# ---- a run ----

def accounts(summary_text):
    return {m[1].lower() for m in REPO.finditer(summary_text)} - SKIP


def linked(summary_text):
    return {f'{m[1]}/{m[2]}'.lower().removesuffix('.git').rstrip('.') for m in REPO.finditer(summary_text)}


def run(github, summary_text, state, send, now, log):
    """One run. Changes `state`; the caller saves it when this returns (also when a part is left for the next run)."""
    stamp = now.isoformat(timespec='seconds')
    table = races(json.loads(summary_text))
    links = linked(summary_text)
    people = state.setdefault('accounts', {})
    repos = state.setdefault('repos', {})
    pending = state.setdefault('pending', [])
    told = state.setdefault('told', [])
    daily = state.setdefault('daily', {'repos': {}, 'accounts': [], 'left': 0})
    for login in sorted(accounts(summary_text) | set(SEEDS)):
        people.setdefault(login, {})
    failed, beats, left, more = [], [], set(), 0

    def each(work, items):
        """Run work on the items in parallel. Returns [(item, result)] and counts the items that the limit left over."""
        def one(item):
            try:
                return item, work(item), None
            except (Stop, RuntimeError, subprocess.TimeoutExpired, ValueError) as error:
                return item, None, error
        with ThreadPoolExecutor(WORKERS) as pool:
            done = list(pool.map(one, items))
        left.update(i for i, _, e in done if isinstance(e, Stop))
        failed.extend(i for i, _, e in done if e is not None and not isinstance(e, Stop))
        return [(i, r) for i, r, e in done if e is None]

    def readmes(names):
        nonlocal more
        left.difference_update(names)
        for name, text in each(github.readme, sorted(names, key=lambda n: repos.get(n, {}).get('pushed', ''), reverse=True)):
            old = repos.get(name, {})
            hashes, found = findings(name, text, set(old.get('lines', [])), table)
            # A first copy of an old repository: only a line that beats is news.
            fresh = 'lines' in old or old.get('created', '') >= (now - RECENT).isoformat()
            old['lines'] = sorted(hashes)
            repos[name] = old
            pending.remove(name)
            owner = name.split('/')[0].lower()
            news = [f for f in found if f[1] and f'{owner}|{f[0]}|{f[1]}' not in told]
            plain_lines = [f for f in found if not f[1]]
            more += max(0, len(news) - LINES_README)
            for path, written, line in news[:LINES_README] + plain_lines[:LINES_README]:
                key = f'{owner}|{path}|{written}'
                if written and key not in told:
                    told.append(key)
                    if len(beats) < BEATS_RUN and sum(n.split('/')[0].lower() == owner for _, n, _ in beats) < BEATS_ACCOUNT:
                        beats.append((path, name, written))
                    else:
                        more += 1
                elif written or not fresh:
                    continue
                else:
                    daily['repos'][name] = daily['repos'].get(name, 0) + 1
                    new = {m[1].lower() for m in REPO.finditer(line)} - SKIP - set(people)
                    daily['accounts'] = sorted(set(daily['accounts']) | new)
                log(dict(at=stamp, race=path, repo=name, beats=written, line=plain(line)))

    readmes(list(pending))  # the rest of the last run first
    order = sorted(people, key=lambda login: people[login].get('checked', ''))
    for login, answer in each(lambda login: github.repos(login, people[login].get('etag', '')), order):
        people[login]['checked'] = stamp
        if answer is None:
            continue
        people[login]['etag'] = answer[0]
        for meta in answer[1]:
            name, pushed = meta.get('full_name') or '', meta.get('pushed_at') or ''
            if not FULL.fullmatch(name) or (meta.get('fork') and name.lower() not in links) or meta.get('private'):
                continue
            old = repos.setdefault(name, {})
            if old.get('pushed') == pushed:
                continue
            first = 'pushed' not in old
            old.update(pushed=pushed, created=meta.get('created_at') or '')
            if name not in pending and (not first or pushed >= (now - RECENT).isoformat()):
                pending.append(name)
    readmes(list(pending))
    if beats:
        for start in range(0, len(beats), BEATS_MESSAGE):
            rest = f' and {more} more in the local file' if more and start + BEATS_MESSAGE >= len(beats) else ''
            send('beats', ' '.join(f'{p}|{n}|{plain(w)[:60]}' for p, n, w in beats[start:start + BEATS_MESSAGE]) + rest)
    daily['left'] = max(daily['left'], len(left))
    daily['failed'] = len(failed)
    today = now.astimezone(PT)
    if today.hour >= DAILY_HOUR and state.get('daily_sent') != today.date().isoformat():
        if daily['repos'] or daily['accounts'] or daily['left'] or daily['failed']:
            most = sorted(daily['repos'].items(), key=lambda kv: -kv[1])
            send('daily', f"lines: {sum(daily['repos'].values())} in {len(most)} repositories: " + ' '.join(f'{n}({c})' for n, c in most[:25])
                 + f". New accounts: {' '.join(daily['accounts'][:25]) or 'none'}. Left for a later run by the limit of {LIMIT} requests: {daily['left']}. Failed reads in the last run: {daily['failed']}.")
        state['daily'] = {'repos': {}, 'accounts': [], 'left': 0}
        state['daily_sent'] = today.date().isoformat()
    # Many failures are no passed run: the dead-man check sees an old last_ok.
    if len(failed) <= max(3, len(people) // 10):
        state['last_ok'] = stamp
    return dict(requests=github.count, accounts=len(people), repositories=len(repos), beats=len(beats), pending=len(pending), left=len(left), failed=len(failed))


def webhook(root):
    def send(status, text):
        hook = json.loads((root / HOOK).read_text())
        body = json.dumps({'kind': 'outside-repos', 'status': status, 'text': text[:3000]}).encode()
        signature = 'sha256=' + hmac.new(hook['secret'].encode(), body, hashlib.sha256).hexdigest()
        request = urllib.request.Request(f"http://localhost:4000/hooks/{hook['id']}", data=body, method='POST', headers={
            'Content-Type': 'application/json', 'X-Event': 'outside-repos', 'X-Delivery': str(uuid.uuid4()), 'X-Signature-256': signature})
        with urllib.request.urlopen(request, timeout=30) as response:
            if response.status >= 300:
                raise RuntimeError(f'webhook HTTP {response.status}')
    return send


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--quiet', action='store_true', help='send nothing')
    args = parser.parse_args()
    request = urllib.request.Request(RACES, headers={'User-Agent': 'bos-outside-repos/1', 'Accept': 'application/json'})
    with urllib.request.urlopen(request, timeout=30) as response:
        summary = response.read(10 * 1024 * 1024).decode()
    path = ROOT / STATE
    state = json.loads(path.read_text()) if path.exists() else {}
    lines = []
    report = run(GitHub(), summary, state, (lambda *_: None) if args.quiet else webhook(ROOT), datetime.now(timezone.utc), lines.append)
    # After the messages: a message that was not delivered fails the run, and the next run finds the same lines again.
    with (ROOT / LINES).open('a') as out:
        out.writelines(json.dumps(x) + '\n' for x in lines)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(state) + '\n')
    tmp.replace(path)
    print(json.dumps(report))


if __name__ == '__main__':
    main()
