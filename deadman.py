#!/usr/bin/env python3
"""Dead-man check for Big O Speedrun automation (Nil ruling 2026-10-14: no silent failures).

Runs hourly from the systemd user timer bigospeedrun-deadman.timer, outside the
watch cron and Isomux cronjobs, so it does not depend on what it checks.
Items:
  watch-cycle          last cycle with all steps passed < 4 h (.git/cycle-last-ok.json)
  candidate-review     the oldest file in .git/watch-candidates-pending/ (candidates the review session has
                       not yet moved to .git/watch-candidates-reviewed/) is under 6 h old; the alert counts the
                       files. The session may be down on a usage limit while the timer cycle still runs
                       (BOS Reviewer, 2026-10-24)
  discord-intake       last passed < 4 h (#submit-a-result intake)
  problem-selection    last passed < 4 h (#problem-selection digest)
  site-refresh         bigospeedrun/site refresh-data.yml: latest completed run
                       succeeded and newest success < 2 h (GitHub GET only)
  direct-import        the soft step "Refresh direct submission issues and PRs" of the site refresh
                       (continue-on-error: a failure keeps the previous direct bundle, the run stays
                       green) failed in the 2 newest completed runs, or has not passed for 3 h. A
                       failure: conclusion failure, the site's "Report a failed direct step" ran (not
                       skipped), or the step ran 13.5 min or more (its 14-min timeout). Also when
                       none of the 6 newest completed runs lists the step (renamed). The
                       alert quotes the step's "previous bundle retained" line (for a known submission
                       that GitHub no longer lists, the key to retire). Lead, 2026-10-22, after an empty
                       issue list dropped 13 rows
  post-plan            the site's "Report a failed record post plan" ran in the newest refresh run that reached the plans: the
                       plan of the Discord or X record posts crashed (continue-on-error, the run stays green), so no
                       record post goes out there until it is fixed. The next good plan sends the current records (2026-12-30)
  record-posts         a record post that did not go out: in data/discord-unsent.json or data/x-posts.json on site main an entry is
                       failed (refused) or unknown (it can be out, or the send stopped before it) for 30 min, or a post that
                       Discord accepted has no X entry after 6 h. Nothing sends it again, so the lead sends it by hand. Each
                       post alerts once, with the channel, the board and the row. Entries from before POSTS_SINCE do not count.
                       A failed GitHub read keeps the state: site-refresh and review-wait report it (Lead, 2026-12-30)
  post-note            a record post waits 2 h or more for the credit note of its submission (data/discord-records.json `deferred`,
                       `credit.since`). Goes to BOS Ops, who writes the notes; each row alerts once (Lead, 2027-01-01). The
                       lead hears through record-posts when the post went out at the 6 h limit without the note, and when
                       its X post has waited 24 h
  verifier-resource    a receipt of a verifier check run (submissions.yml, verify.yml) of the last 3 days has a
                       resource_report warning: a build attempt, kernel, chain segment, audit or export at 80% or
                       more of its memory cap or of the job deadline (verifier receipt field, task c46608b8). Alerts
                       once per new warning, one recovery line when none is left in the window. Reads the receipt
                       artifact of each run of 10 min or more once (.git/verifier-resource.json)
  verifier-trust       each verifier revision that submissions.yml ran on main in the last 3 days has files that the site trusts
                       (data/direct-trust.json on site main: controller_blobs or previous_controller_blobs; the rule of
                       Importer.trusted in the site's data/direct_refresh.py). Without that, the hourly import refuses each receipt of
                       the revision, with a log line only. Alerts once per revision, 30 min after its first run. A failed GitHub read
                       keeps the state (task e44482fc: on 2026-11-04 the row of verifier #147 was missing for a day)
  verifier-submissions bigospeedrun-submissions.service last run ok and its
                       timer triggered < 75 min ago (systemctl --user show)
  verifier-chain-scan  the same rule for bigospeedrun-chain-scan.timer (minutes 2 and 32), the scan that starts check chains: GitHub
                       fires its own schedule only every few hours; checked once that timer unit is installed (Lead, 2027-01-02)
  submission-flood       one author has more than FLOOD_LIMIT open submission issues for one problem in the verifier. Nothing closes by
                         itself: the lead decides (Lead, 2027-01-02; verifier #283 to #310).
  agent-submission       an open submission issue of the verifier starts with the agent line and has no label test: a maintainer test
                         without its label gets a Claimed row on the site. Alerts once per issue.
  unanswered-submissions every verifier submission issue and PR (no draft) open 45 min or more has a
                       github-actions reply; alerts once per item (issue #35 had none for 10 h,
                       2026-10-21; a maintainer test issue with the label test needs none). A draft PR gets no
                       reply before it is ready for review (verifier bf55f7b9). stale-issues also reads PRs, drafts too.
  watch-errors         no error in pivot-watch.json names a watchlist repo (other-bounds and
                       pivot watchlists). Alerts once per new error string, never again
                       for the same string in one failing episode, and sends one recovery
                       line when none is left (Lead, 2026-10-21: a "missing diff patch"
                       was only a log). Errors of repos found by search stay a log: 27 to
                       230 a cycle on 2026-10-20/21, almost all unreadable READMEs
  watch-sources        every other-bounds watchlist repo was checked within the
                       last 2 cycles (pivot-watch.json); a repo that errors every
                       cycle stalled silently before 2026-10-16 (slitsey Catalan)
  prove2me-digest      #prove2me reader (bigospeedrun-prove2me.timer, every 15 minutes) last ran ok
                       < 2 h; checked once that timer unit is installed
  comment-watch        comment_watch.py (bigospeedrun-comment-watch.timer, every 10 min) last passed
                       ok < 30 min; checked once that timer unit is installed
  comment-reply        every human comment on an issue or PR of bigospeedrun/site, verifier, board
                       and watch, open or closed, and every new issue or PR a human opens there (not a Lean
                       submission issue of the verifier), has a reply of the maintainer account within 2 h
                       (comment-watch.local.json); an item that already has 10 agent replies (REPLY_CAP) waits
                       for Nil and is skipped; from 6 the Lead decides, and the item still alerts; alerts
                       once per comment (Nil, 2026-10-23: a credit
                       dispute on merged verifier PR #46 sat unseen for hours)
  discord-ack          #submit-a-result acknowledger (bigospeedrun-discord-ack.timer, every minute,
                       discord_ack.py) last ran ok < 15 min, and no message has waited 15 min for
                       its eyes reaction (discord-ack.local.json); checked once that timer unit is
                       installed (Nil, 2026-10-21: acknowledge messages quickly)
  discord-signals      discord_signals.py (bigospeedrun-discord-signals.timer, every 2 min) last passed
                       ok < 15 min (discord-signals.local.json); checked once that timer unit is installed
                       (the Lead heard nothing of a member's request to Nil in #general on 2026-10-23)
  pwn-watch            pwn.watch security incident poll (bigospeedrun-pwn-watch.timer, every 30 min,
                       pwn_watch.py) last passed < 3 h (pwn-watch.local.json); checked once that timer
                       unit is installed (Lead, 2026-10-22)
  tmp-prune            daily prune of finished BOS work trees in /tmp (bigospeedrun-tmp-prune.timer, tmp_prune.py)
                       last passed < 50 h (tmp-prune.local.json); checked once that timer unit is
                       installed (task a0fb60bf, 2026-12-26)
  prove2me-import      no board in data/prove2me.json on main is held (the alert names each
                       reason), and the prove2.me import step of the newest completed site
                       refresh run did not fail. Since 2026-10-20 a hold does not fail the
                       run, so the alert comes from that file, not from the run. A run that
                       failed only in the prove2.me steps counts as a success for
                       site-refresh. Arms itself on the first run with the import step; from
                       then on a run without the step alerts. A run listed with no steps at
                       all (a GitHub read lag) is no verdict; the third such check in a row
                       alerts
  croc-certifications  data/crocswap-certifications.json on main (what CrocSwap main certifies; the site shows "reviewed by
                       CrocSwap" on a Claimed row only then) has no read_error older than 3 h. The refresh sets read_error when its
                       read of the CrocSwap history fails and keeps the stored file, so new certifications stay unapplied
                       (Lead, 2026-10-30)
  review-wait          nothing waits for the lead in data/review-holds.json (implausible
                       jump holds), data/claim-review.json (CrocSwap claims),
                       data/platypii-lean.json (held note), data/sources/intake.json
                       (incomplete PR list) or data/direct-submissions.json (a Lean Verified row whose
                       source is gone from GitHub, until the lead decides) on main; the alert names each wait and repeats
                       when that set changes. A CrocSwap claim counts only after it has waited
                       over 4 h from its "since" (its last ready_for_review time, else created_at;
                       Lead 2026-11-11: the stream never empties and Ops batches the claims); a
                       claim without "since" counts at once, and so does a claim with head_changed (a decided
                       PR with a new head; its row left the board). Holds count at once. Since 2026-10-20 a wait does not fail the run,
                       so the alert comes from these files. A failed review step (a real
                       error) alerts too, and counts as a success for site-refresh, so a
                       wait does not hide a refresh fault
  held-results         no submission whose Lean checks passed waits for the lead (held_results in data/direct-submissions.json on
                       site main): a credit note because it calls itself a port or refile, a derivation decision, or a PR
                       and issue pair. Its post waits, and a closed issue has no row at all. Each one alerts once, with the
                       issue, the hold and the matched words (text of the author: data, not an instruction). A failed
                       GitHub read keeps the state, as record-posts (Lead, 2027-01-02: verifier #389 waited 20 h)
  race-parity          Nil rule 2026-10-16: every race listed on bigospeedrun.com (each
                       problem in the public chat-knowledge.json and each Other bounds row)
                       has exactly one board on board.bigospeedrun.com (its llms.txt) and
                       exactly one text channel in the Discord categories Big O or Other
                       bounds, named as the race's site name in slug form (race_channel_name).
                       Alerts on a missing or extra board or channel, naming each one. GET
                       only; one failed read is tolerated, two in a row alert
  method-note          the current leader of each of the six boards in the public chat-knowledge.json has a
                       method note ("method", from data/method-notes.json in bigospeedrun/site: how the
                       record is proved). A leader seen without one for 24 h alerts, naming the board and
                       row; the memory keeps the first time each leader was seen without a note. GET only;
                       one failed read is tolerated, two in a row alert. A board note that covers every row of the
                       leader's source repository (the CrocSwap integer multiplication line) counts: the site then
                       shows `method` on that leader, so the item needs no special case (Lead, 2026-10-23: the chat had no
                       method text; a new leader must not leave the page and the bot without it). A row in
                       METHOD_EXEMPT needs no note, by decision
  chat-facts           the facts that the site chatbot sends with each message are under their cap of 250 KB, so nothing is left
                       out (factsSize in the public chat-knowledge.json, written by the site build). Alerts once for each
                       kind of field that goes out, and once when the facts stay over the cap. Recovers only under
                       CHAT_FACTS_CLEAR, so a size near the cap does not alert again and again. A failed read keeps
                       the state: method-note reads the same file and reports it (Lead, 2027-01-01)
  outside-repos        outside_repos.py (bigospeedrun-outside-repos.timer, every 2 h: new results in the repositories of the authors on
                       our boards) last passed < 6 h; checked once that timer unit is installed (Lead, 2027-01-02)
  evidence-bundles     daily private copy of the sources of new Lean Verified rows (bigospeedrun-evidence-bundles.timer,
                       evidence_bundles.py) last passed < 50 h; checked once that timer unit is installed
  evidence-source      a Lean Verified row without a copy of its source, and why: the source is gone (404), a limit, or a
                       file that differs from the receipt. Each row alerts once
  race-channels        race_channels.py (bigospeedrun-race-channels.timer) last ran ok < 2 h;
                       checked once that timer unit is installed
  race-leader          race_leader.py (bigospeedrun-race-leader.timer, the Discord role "Race leader") last ran ok < 2 h, and that
                       run had no problem (too many changes, a changed name); checked once that timer unit is installed
  stale-issues         Nil rule: no GitHub issue stays open in bigospeedrun/site, board,
                       verifier or watch. Alerts on each issue open for 24 h or more (repo,
                       number, title, age, link), and again when that set of issues changes
                       (a new age alone does not alert). A snoozed item (SNOOZED) still alerts
                       on each new comment from anyone except our own accounts and bots, or on a
                       PR head change. GET only; one failed read is tolerated, two in a row alert
  chatbot-gap-review   Isomux cronjob "BOS chatbot gap review" completed a run
                       without error < 26 h ago (~/.isomux/cronjobs, read-only)
  vps-deploy           self-hosted site on the VPS (a created, restarting or starting container is read again every
                       30 s, at most 4 times, and the last read counts), read through the forced-command
                       login boshealth (status.json + the site and egress containers):
                       last tick < 45 min, no failed/failed_target/rolled_back/rollback_failed/stopped/refused
                       result, not held or waiting for over 1 day, ticks not erring for 1 h, units ok, containers running
                       and healthy. One failed read is tolerated; two in a row alert.
  vps-board            the race board on the VPS, the same rules on the "board" section of
                       the same boshealth read (one ssh per run; its own status.json and its
                       db/api/auth/egress containers), plus a wait for an off-box backup
                       before a migration (phase backup) over 1 h. Off until BOARD_DEPLOY_CHECK
                       is True (set after the deploy rehearsals, plan E2); then a missing
                       board section alerts
  board-https          GET the board feed through Cloudflare: not 200 on 2 runs in a row
  board-cert           TLS handshake to the VPS with SNI board.bigospeedrun.com: the
                       origin certificate expires in under 21 days, or 2 failed handshakes.
                       The origin address is an IPv4 literal. A failed run names the phase
                       (connect or handshake) and checks the box itself: a TCP connect to
                       board.bigospeedrun.com:443 over v4 and over v6, each alone, so a box
                       v6 or v4 outage reads as such and not as an origin fault
  board-backup         vpsbackup.py fresh bigospeedrun-board exits non-zero (no fresh copy
                       on auntie, or the desktop copy failed; an unreachable desktop only 26 h
                       after its last good read), or the newest ACK line in its
                       pull log (store/bigospeedrun-board.log) is ACK FAIL: the VPS did not
                       confirm its pull marker. No log yet = no ACK information.
                       The three board-* items arm themselves on their first success (the
                       board goes live in steps), and from then on a failure alerts.

A failing item messages BOS Lead Dev once (item, problem, last good time in PT,
log or run link), then once more when it recovers. Messages go through a signed
Isomux webhook (config .git/deadman.json; the secret stays in its file). When
that fails or is not set up, the alert goes to .git/deadman-alerts.log and the
item stays unsent, so the next hourly run retries. When the problem is gone
before the alert was delivered, one late message still tells the lead what
failed and when, and it is retried until it is delivered. Output holds no secrets.
"""
import argparse
import hashlib
import hmac
import io
import ipaddress
import json
import re
import socket
import ssl
import subprocess
import time
import urllib.error
import urllib.request
import zipfile
import github_read
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parent
STATE='.git/deadman-state.json'
ALERTS='.git/deadman-alerts.log'
CONFIG='.git/deadman.json'
OPS_CONFIG='.git/deadman-ops.json'  # the webhook of BOS Ops, the same fields as CONFIG
# Items for BOS Ops. When the Ops webhook fails, the lead gets the message.
OPS_ITEMS={'post-note'}
LAST_OK='.git/cycle-last-ok.json'
CRONJOBS=Path.home()/'.isomux/cronjobs'
GAP_REVIEW_JOB='3f73daae'
# The boshealth key and pinned host key stay outside the repo; the host comes from
# the pinned known_hosts entry, so no address is written here.
VPS_SECRETS=Path.home()/'nil/bigospeedrun-notes/secrets'
VPS_MEMORY='.git/vps-health.json'
# failed_target: the newest green commit failed and stays unretried; every tick shows it until a
# newer commit. A past attempt alone (last_attempt) is not a problem once a tick is up_to_date.
VPS_BAD_RESULTS={'failed','failed_target','rolled_back','rollback_failed','stopped','refused','manual_deploy_needed'}
VPS_LINK='ssh boshealth (VPS /opt/bigospeedrun/auto-deploy/status.json); runbook ~/nil/bigospeedrun-notes/phase-c-staging-plan.md'
# vps-board is checked only after the board's deploy rehearsals (phase E plan, E2): they
# leave rolled_back and manual_deploy_needed results on purpose. Set True in that commit.
BOARD_DEPLOY_CHECK=True
BOARD_MEMORY='.git/board-health.json'
PROVE2ME_MEMORY='.git/prove2me-import.json'
PARITY_MEMORY='.git/race-parity.json'
METHOD_MEMORY='.git/method-note.json'
CERT_MEMORY='.git/croc-certifications.json'
METHOD_LIMIT=timedelta(hours=24)
# {row id: reason}: leaders that stay without our method note on purpose. Exact row ids only, so any other leader still alerts.
_DECIDED='the row stays without our note (Nil, 2026-12-26)'
_CREDIT_ONLY='the row has a credit note only (Lead, 2026-12-28)'
_FORMULA_ONLY="the row note has only the author's formula (Lead, 2026-12-30)"
_NO_METHOD_TEXT="the author's files do not describe the method (Lead, 2026-12-31)"
_REFILE='a refile with only a tighter constant (Lead, 2026-12-29)'
METHOD_EXEMPT={'direct-issue-435':_DECIDED,'direct-issue-436':_DECIDED,'direct-pr-450':_CREDIT_ONLY,
               'direct-issue-451':_REFILE,'direct-pr-453':_FORMULA_ONLY,
               'direct-issue-468':_NO_METHOD_TEXT}
CERT_LIMIT=timedelta(hours=3)
CERT_LINK='~/nil/bigospeedrun-site/data/crocswap_cert.py; https://github.com/bigospeedrun/site/actions/workflows/refresh-data.yml'
METHOD_LINK='~/nil/bigospeedrun-site/data/method-notes.json (add the leader by board and row id); bigospeedrun.com/chat-knowledge.json'
SITE_RACES='https://bigospeedrun.com/chat-knowledge.json'
CHAT_FACTS_CLEAR=240_000
CHAT_FACTS_LINK='~/nil/bigospeedrun-site/src/lib/chat-facts.ts (cap and order); bigospeedrun.com/chat-knowledge.json (factsSize)'
BOARD_LIST=f'https://board.bigospeedrun.com/llms.txt'
WATCH_OFFICE='.git/watch-office.json'
# Discord race categories (guild in .git/watch-office.json): problems, then Other bounds rows.
RACE_CATEGORIES={'1558629622558756944':'Big O','1558688026207584347':'Other bounds'}
PARITY_LINK='~/nil/bigospeedrun-site/README.md (Adding a race); board.bigospeedrun.com/llms.txt; Discord categories Big O and Other bounds'
# Step names in bigospeedrun/site .github/workflows/refresh-data.yml.
PROVE2ME_STEP='Import reviewed prove2.me results'
# Since 2026-10-20 a wait or hold does not fail the run (Nil gets an email for each red
# run): the steps were renamed and fail only on a real error. Old names stay for older runs.
PROVE2ME_FAIL_STEP='Fail the run when the prove2.me import failed'
PROVE2ME_FAIL_STEPS={PROVE2ME_FAIL_STEP,'Fail the run when the prove2.me import is held'}
PROVE2ME_STEPS={PROVE2ME_STEP}|PROVE2ME_FAIL_STEPS
PROVE2ME_EMPTY_READS=3
REVIEW_FAIL_STEP='Fail the run while a result waits for lead review'
REVIEW_STEPS={REVIEW_FAIL_STEP,'List results that wait for lead review'}
# continue-on-error steps of refresh-data.yml: they never fail a run on their own.
DIRECT_STEP='Refresh direct submission issues and PRs'
DIRECT_LINK='https://github.com/bigospeedrun/site/actions/workflows/refresh-data.yml (step: '+DIRECT_STEP+')'
SOFT_STEPS={DIRECT_STEP,'Refresh public author profiles','Plan Discord record notifications',
            'Post Discord record notifications','Plan X record notifications','Commit X reservations before sending','Post X record notifications'}
# Items whose problem is a set of strings joined by SET_SEP: an alert lists only strings not
# alerted yet in this failing period, and a repeated string never alerts again.
SET_ITEMS={'submission-flood','agent-submission','verifier-trust','post-note','record-posts','watch-errors','unanswered-submissions','comment-reply','verifier-resource','evidence-source','held-results','chat-facts'}
SET_SEP='\n'
WATCH_ERRORS_LINK='~/nil/bigospeedrun-data/pivot-watch.json (errors)'
RESOURCE_MEMORY='.git/verifier-resource.json'
RESOURCE_DAYS=3
RESOURCE_PAGES=10
RESOURCE_TRIES=3
RESOURCE_ARTIFACT_PAGES=10
RESOURCE_MIN_SECONDS=600
RESOURCE_WORKFLOWS=('submissions.yml','verify.yml')
RESOURCE_RECEIPT=re.compile(r'verifier-receipt-and-logs-[0-9]+-[0-9]+(-[0-9]+)?(-lean)?')
RESOURCE_ZIP_MAX=64*1024*1024
RESOURCE_LINK='https://github.com/bigospeedrun/verifier/actions (the receipt, resource_report; verifier task c46608b8)'
TRUST_DAYS=3
TRUST_WAIT=timedelta(minutes=30)  # the trust commit of the site can come a few minutes after the verifier push
TRUST_LINK='~/nil/bigospeedrun-site/data/trust_entry.py (writes the trust entry of a verifier revision); data/direct-trust.json (site main)'
# Items whose alert repeats when the problem text changes during one failing period.
REALERT_ON_CHANGE={'prove2me-import','race-parity','stale-issues','review-wait','method-note'}
ISSUE_REPOS=('bigospeedrun/site','bigospeedrun/board','bigospeedrun/verifier','bigospeedrun/watch')
ISSUE_MEMORY='.git/stale-issues.json'
ISSUE_LINK='GitHub issues and PRs of bigospeedrun/site, board, verifier and watch'
# A submission issue or PR in the verifier must get a bot reply: the selector replies at its next
# scan (every 30 min, or at once on an issue open or edit). Issue #35 had none for 10 h (2026-10-21).
SUBMISSION_REPO='bigospeedrun/verifier'
SUBMISSION_TITLE='[Lean submission]'
REPLY_LIMIT=timedelta(minutes=45)
FLOOD_LIMIT=3
FORM_FIELDS=('Problem','Repository URL','Commit SHA','Bound')

def form_problem(body):
    """The problem of a body with the four headings of the verifier's issue form, else None. Such an issue is a submission under any title."""
    text=re.sub(r'(?m)^[ \t]+$','',(body or '').replace('\r\n','\n'))
    if not set(FORM_FIELDS)<=set(re.findall(r'(?m)^### (.*)$',text)):return None
    found=re.search(r'(?m)^### Problem\n+([a-z0-9-]{1,60})$',text)
    return found[1] if found else 'unknown'
FLOOD_LINK='https://github.com/bigospeedrun/verifier/issues'
REPLY_LINK='https://github.com/bigospeedrun/verifier/issues (open items without a github-actions reply)'

# Lead SRE, 2026-10-24 (VPS hardening B): the boshealth read goes over the tailnet (the VPS node vmi3632214). The host key stays
# pinned under the public address of known_hosts through HostKeyAlias. The public address is still used for HTTPS (vps_host).
VPS_TAILNET='100.115.7.104'
def boshealth_command(known,host,address):
    return ['ssh','-F','/dev/null','-T','-i',str(VPS_SECRETS/'boshealth.key'),'-o','IdentitiesOnly=yes',
            '-o','IdentityAgent=none','-o','PreferredAuthentications=publickey','-o','BatchMode=yes',
            '-o','StrictHostKeyChecking=yes','-o','UserKnownHostsFile='+str(known),'-o','GlobalKnownHostsFile=/dev/null',
            '-o','HostKeyAlias='+host,'-o','ConnectTimeout=20','boshealth@'+address]

def alert_key(item,problem):
    # The text that decides a repeat alert: for stale-issues, the issue set without the ages.
    if item=='stale-issues' and problem:return re.sub(r' open [0-9]+ d [0-9]+ h','',problem)
    return problem
BOARD_HOST='board.bigospeedrun.com'
BOARD_FEED=f'https://{BOARD_HOST}/api/posts?board=3sum&limit=1'   # the board is at the root of its host (board 21648c1)
BOARD_LINK='ssh boshealth (VPS /opt/bigospeedrun-board/auto-deploy/status.json); runbook ~/nil/bigospeedrun-notes/phase-e-board-deploy-plan.md'
VPS_BACKUP=Path.home()/'nil/vps-ops/vps-backup'
PT=ZoneInfo('America/Los_Angeles')
H=timedelta(hours=1)
ACK_LIMIT=timedelta(minutes=15)
COMMENT_PASS=timedelta(minutes=30)
COMMENT_REPLY=timedelta(hours=2)
COMMENT_LINK='journalctl --user -u bigospeedrun-comment-watch.service; ~/nil/bigospeedrun-data/comment-watch.local.json'

def pt(when):
    if not when:return 'never recorded'
    t=when.astimezone(PT)
    return t.strftime('%a %b ')+str(t.day)+', '+t.strftime('%I:%M %p').lstrip('0')+' PT'

def parse(stamp):
    return datetime.fromisoformat(stamp.replace('Z','+00:00')).astimezone(timezone.utc) if stamp else None

class ProbeFailed(Exception):
    """The origin TLS probe failed in one phase; the family follows from the address (the origin is a literal)."""
    def __init__(self,phase,error,host):
        try:family='v%d'%ipaddress.ip_address(host).version
        except ValueError:family='by name'
        super().__init__(f'{family} {phase} {type(error).__name__}')
        self.error=error

def cert_failure_text(why,controls,error=None):
    """One line: the failed phase, the control from the box to Cloudflare per family, and what that says."""
    c4=controls.get('v4','unchecked');c6=controls.get('v6','unchecked')
    error=getattr(error,'error',error)
    if isinstance(error,ssl.SSLCertVerificationError):
        verdict='the origin certificate did not verify (expired, wrong name or chain): renew or check it'
    elif isinstance(error,ssl.SSLError) and not isinstance(error,ssl.SSLEOFError):
        verdict='the origin answered with a TLS error: check its certificate and Caddy'
    elif c4=='ok':verdict='the box reaches Cloudflare over v4, so the fault is at the origin or on the path to it'
    elif c4=='unchecked':verdict='the box controls did not run'
    else:verdict='the box v4 egress is down'
    v6=', and the box v6 egress is down (this probe does not use v6)' if c6 not in ('ok','no address','unchecked') else ''
    return f"{why}; control to {BOARD_HOST}: v4 {c4}, v6 {c6}: {verdict}{v6}"

class Sources:
    """Read-only views of the checked systems. Tests replace these methods."""
    def __init__(self,root,persist=True):self.root=root;self.persist=persist
    def last_ok(self):
        path=self.root/LAST_OK
        return json.loads(path.read_text()) if path.exists() else {}
    def log_ok_time(self,name):
        # Before the first marker: a log whose JSON status is ok counts at its mtime.
        path=self.root/'.git'/name
        try:
            line=path.read_text().strip().splitlines()[-1]
            if json.loads(line).get('status')=='ok':return datetime.fromtimestamp(path.stat().st_mtime,timezone.utc)
        except (OSError,ValueError,IndexError,AttributeError):pass
        return None
    def refresh_runs(self):
        out=subprocess.run(['gh','api','-X','GET','repos/bigospeedrun/site/actions/workflows/refresh-data.yml/runs','-f','per_page=20'],
                           capture_output=True,text=True,timeout=60)
        if out.returncode:raise RuntimeError('GitHub runs request failed')
        return json.loads(out.stdout)['workflow_runs']
    def run_steps(self,run):
        # 2026-11-11: GitHub answered "Server Error" (500) to the jobs request of 5 of the 7 newest runs, again and
        # again for 20 min, while a request for the same run sometimes passed. Try 3 times before an error.
        for wait in (2,5,None):
            out=subprocess.run(['gh','api','-X','GET',f"repos/bigospeedrun/site/actions/runs/{int(run['id'])}/jobs"],
                               capture_output=True,text=True,timeout=60)
            if not out.returncode or wait is None:break
            time.sleep(wait)
        if out.returncode:raise RuntimeError('GitHub jobs request failed')
        return [dict(name=s.get('name'),conclusion=s.get('conclusion'),seconds=step_seconds(s)) for job in json.loads(out.stdout)['jobs']
                for s in job.get('steps',[])]
    def direct_reason(self,run):
        """The "previous bundle retained" line of the direct step in this run's job log, or None."""
        jobs=subprocess.run(['gh','api','-X','GET',f"repos/bigospeedrun/site/actions/runs/{int(run['id'])}/jobs"],
                            capture_output=True,text=True,timeout=60)
        if jobs.returncode:raise RuntimeError('GitHub jobs request failed')
        for job in json.loads(jobs.stdout)['jobs']:
            log=subprocess.run(['gh','api','--allow-escape-sequences','-X','GET',f"repos/bigospeedrun/site/actions/jobs/{int(job['id'])}/logs"],
                               capture_output=True,text=True,timeout=120)
            if log.returncode:raise RuntimeError('GitHub job log request failed')
            for line in log.stdout.splitlines():
                if 'Direct import failed; previous bundle retained:' in line:
                    return line.split('Direct import failed; previous bundle retained:',1)[1]
        return None
    def resource_warnings(self,now):
        """The resource_report warnings of the receipts of verifier check runs created in the last RESOURCE_DAYS days, as
        strings that name the run (and the issue when a run checks several). A run under RESOURCE_MIN_SECONDS has no check.
        Each receipt is read once; an older receipt without the field has no warning. A receipt that cannot be read in
        RESOURCE_TRIES reads counts as one string for its own run and issue, so one bad artifact hides no other run and no
        other issue of its run (the tries and the answers are kept per run, attempt and issue). The list of runs: a failed read
        keeps the last answer once and fails the second time in a row, and an empty list is a failed read (submissions.yml runs
        twice an hour). A run that was read counts from the memory, with its newest attempt read, until it is RESOURCE_DAYS old:
        on 2026-12-30 GitHub's list came back without three known runs, so the item recovered and alerted them again."""
        path=self.root/RESOURCE_MEMORY
        state=json.loads(path.read_text()) if path.exists() else {}
        memory=state.setdefault('runs',{})
        def save():
            if self.persist:
                tmp=path.with_name(path.name+'.tmp');tmp.write_text(json.dumps(state,indent=1)+'\n');tmp.replace(path)
        since=(now-timedelta(days=RESOURCE_DAYS)).strftime('%Y-%m-%dT%H:%M:%SZ')
        try:
            runs=[]
            for workflow in RESOURCE_WORKFLOWS:
                for page in range(1,RESOURCE_PAGES+1):
                    got=github_read.api(f'repos/bigospeedrun/verifier/actions/workflows/{workflow}/runs',
                                        {'created':'>='+since,'per_page':100,'page':page})['workflow_runs']
                    runs+=got
                    if len(got)<100:break
                else:raise RuntimeError('too many verifier runs to read')
            if not runs:raise RuntimeError('no verifier run listed')
        except Exception:
            state['read_failures']=state.get('read_failures',0)+1;save()
            if state['read_failures']>=2:raise
            return list(state.get('last_found',[]))
        for run in runs:
            if run.get('status')!='completed':continue
            started=parse(run.get('run_started_at') or run.get('created_at'));ended=parse(run.get('updated_at'))
            if not started or not ended or (ended-started).total_seconds()<RESOURCE_MIN_SECONDS:continue
            attempt=int(run.get('run_attempt') or 1);key=f"{int(run['id'])}.{attempt}"
            entry=memory.setdefault(key,{'at':run['created_at'],'warnings':None,'tries':0})
            if entry['warnings'] is None:self.resource_run(entry,int(run['id']),attempt)
        for key in [k for k,v in memory.items() if (parse(v.get('at')) or now)<now-timedelta(days=RESOURCE_DAYS)]:del memory[key]
        newest={}
        for run_id,attempt in sorted(tuple(map(int,key.split('.'))) for key in memory):
            entry=memory[f'{run_id}.{attempt}']
            if entry['warnings'] is not None or run_id not in newest:newest[run_id]=entry
        # A run with a group that is still to be read shows the warnings of its other groups (task 720237f9).
        found=[w for entry in newest.values() for w in (entry['warnings'] if entry['warnings'] is not None else self.answered_warnings(entry))]
        state['read_failures']=0;state['last_found']=found;save()
        return found
    def resource_run(self,entry,run_id,attempt):
        """Read the receipts of one run attempt into its memory entry. The list of artifacts has RESOURCE_TRIES tries for the
        whole run; when they fail, entry['warnings'] is the warnings of the groups that were answered, then one string for
        the run. Each issue has its own tries and answer in entry['groups'] (the group's key is its issue number, or ''); a
        group that fails RESOURCE_TRIES times answers with one string that names its run and issue. entry['warnings'] is set
        when every group has an answer, and the groups are dropped."""
        if entry['tries']>=RESOURCE_TRIES:return
        try:groups=self.receipt_groups(run_id,attempt)
        except Exception as error:
            entry['tries']+=1
            if entry['tries']>=RESOURCE_TRIES:
                # The groups that were answered keep their warnings; the run-level string comes after them (task 908c318e).
                entry['warnings']=self.answered_warnings(entry)+[f"run {run_id}: receipt unreadable ({type(error).__name__})"];entry.pop('groups',None)
            return
        slots=entry.setdefault('groups',{})
        for issue,artifact in groups:
            slot=slots.setdefault(issue,{'warnings':None,'tries':0})
            if slot['warnings'] is None:
                try:slot['warnings']=self.group_warnings(run_id,issue,artifact)
                except Exception as error:
                    slot['tries']+=1
                    if slot['tries']>=RESOURCE_TRIES:slot['warnings']=[f"{self.group_label(run_id,issue)}: receipt unreadable ({type(error).__name__})"]
        if all(slots[issue]['warnings'] is not None for issue,_ in groups):
            entry['warnings']=[w for issue,_ in groups for w in slots[issue]['warnings']];entry.pop('groups',None)
    @staticmethod
    def answered_warnings(entry):
        """The warnings of the groups of a run entry that have an answer, in issue order."""
        return [w for issue in sorted(entry.get('groups',{}),key=lambda k:int(k or 0)) for w in entry['groups'][issue]['warnings'] or []]
    @staticmethod
    def group_label(run_id,issue):
        return f'run {run_id} #{int(issue)}' if issue else f'run {run_id}'
    def receipt_groups(self,run_id,attempt=1):
        """The receipts of this run attempt, one per checked issue, as (issue key, artifact) pairs in issue order: the final
        receipt verifier-receipt-and-logs-RUN-ATTEMPT-ISSUE, else its Lean-stage one (-lean). The issue key is '' for the
        maintainer workflow, which has no issue."""
        names=[]
        for page in range(1,RESOURCE_ARTIFACT_PAGES+1):
            got=github_read.api(f'repos/bigospeedrun/verifier/actions/runs/{run_id}/artifacts',{'per_page':100,'page':page})['artifacts']
            names+=got
            if len(got)<100:break
        else:raise RuntimeError('too many artifacts to read')
        pattern=re.compile(f'verifier-receipt-and-logs-{run_id}-{attempt}(?:-([0-9]+))?(-lean)?')
        groups={}
        for artifact in names:
            match=pattern.fullmatch(artifact.get('name')) if isinstance(artifact.get('name'),str) else None
            if match and not artifact.get('expired'):
                # The final receipt wins over the -lean one of the same issue.
                key=match.group(1) or ''
                if key not in groups or (groups[key][1] and not match.group(2)):
                    groups[key]=(artifact,bool(match.group(2)))
        return [(issue,groups[issue][0]) for issue in sorted(groups,key=lambda k:int(k or 0))]
    def group_warnings(self,run_id,issue,artifact):
        """The resource_report warnings of one receipt, as strings that name the run and the issue."""
        if int(artifact.get('size_in_bytes') or 0)>RESOURCE_ZIP_MAX:raise RuntimeError('receipt artifact too large')
        out=subprocess.run(['gh','api','-X','GET',f"repos/bigospeedrun/verifier/actions/artifacts/{int(artifact['id'])}/zip"],
                           capture_output=True,timeout=180)
        if out.returncode or len(out.stdout)>RESOURCE_ZIP_MAX:raise RuntimeError('GitHub artifact request failed')
        with zipfile.ZipFile(io.BytesIO(out.stdout)) as archive:
            info=archive.getinfo('receipt.json')
            if info.file_size>16*1024*1024:raise RuntimeError('receipt too large')
            data=json.loads(archive.read(info))
        report=data.get('resource_report') if isinstance(data,dict) else None
        listed=report.get('warnings') if isinstance(report,dict) else None
        label=self.group_label(run_id,issue)
        return [f'{label}: '+safe_text(w,160) for w in listed[:20] if isinstance(w,str)] if isinstance(listed,list) else []
    def receipt_warnings(self,run_id,attempt=1):
        """The warnings of each receipt of this run attempt (the groups of receipt_groups); a group that cannot be read raises."""
        return [w for issue,artifact in self.receipt_groups(run_id,attempt) for w in self.group_warnings(run_id,issue,artifact)]
    def prove2me_state(self):
        out=subprocess.run(['gh','api','-X','GET','repos/bigospeedrun/site/contents/data/prove2me.json','-H','Accept: application/vnd.github.raw'],
                           capture_output=True,text=True,timeout=60)
        if out.returncode:raise RuntimeError('GitHub contents request failed')
        return json.loads(out.stdout)
    def review_state(self):
        def raw(path):
            out=subprocess.run(['gh','api','-X','GET',f'repos/bigospeedrun/site/contents/{path}','-H','Accept: application/vnd.github.raw'],
                               capture_output=True,text=True,timeout=60)
            if out.returncode:raise RuntimeError('GitHub contents request failed')
            return json.loads(out.stdout)
        try:platypii=raw('data/platypii-lean.json')
        except RuntimeError:platypii={}  # Sites before the platypii check have no such file.
        try:intake=raw('data/sources/intake.json')
        except RuntimeError:intake={}
        # A Lean Verified row whose source is gone (site data/direct_refresh.py, Lead 2026-12-27) says source_gone 'waits' until
        # the lead decides. The file is always there, so a failed read is an error, not an empty list.
        gone=[(key,e.get('submission') or {}) for key,e in sorted(raw('data/direct-submissions.json').get('entries',{}).items()) if e.get('source_gone')=='waits']
        return raw('data/review-holds.json').get('holds',[]),raw('data/claim-review.json').get('queue',[]),platypii,intake,gone
    def held_results(self):
        out=subprocess.run(['gh','api','-X','GET','repos/bigospeedrun/site/contents/data/direct-submissions.json','-H','Accept: application/vnd.github.raw'],
                           capture_output=True,text=True,timeout=60)
        if out.returncode:raise RuntimeError('GitHub contents request failed')
        return json.loads(out.stdout).get('held_results',[])
    def verifier_revisions(self,now):
        """{revision: time of its first run} of submissions.yml on main in the last TRUST_DAYS days."""
        since=(now-timedelta(days=TRUST_DAYS)).strftime('%Y-%m-%dT%H:%M:%SZ');first={};page=1
        while True:
            got=github_read.api('repos/bigospeedrun/verifier/actions/workflows/submissions.yml/runs',
                                {'branch':'main','created':'>='+since,'per_page':100,'page':page})['workflow_runs']
            for run in got:first[run['head_sha']]=min(parse(run['created_at']),first.get(run['head_sha'],now))
            if len(got)<100:return first
            page+=1
    def verifier_files(self,revision):
        tree=github_read.api(f'repos/bigospeedrun/verifier/git/trees/{revision}',{'recursive':1})
        if tree.get('truncated'):raise ValueError('truncated tree')
        return tree['tree']
    def trusted_blobs(self):
        out=subprocess.run(['gh','api','-X','GET','repos/bigospeedrun/site/contents/data/direct-trust.json','-H','Accept: application/vnd.github.raw'],
                           capture_output=True,text=True,timeout=60)
        if out.returncode:raise LookupError('direct-trust.json') if 'HTTP 404' in out.stderr else RuntimeError('GitHub contents request failed')
        trust=json.loads(out.stdout)
        return [trust['controller_blobs'],*trust.get('previous_controller_blobs',{}).values()]
    def post_logs(self):
        """data/discord-unsent.json, records-posts.json and x-posts.json of site main. A missing file is a LookupError."""
        def raw(name):
            out=subprocess.run(['gh','api','-X','GET',f'repos/bigospeedrun/site/contents/data/{name}','-H','Accept: application/vnd.github.raw'],
                               capture_output=True,text=True,timeout=60)
            if out.returncode:raise LookupError(name) if 'HTTP 404' in out.stderr else RuntimeError('GitHub contents request failed')
            return json.loads(out.stdout)
        return raw('discord-unsent.json'),raw('records-posts.json'),raw('x-posts.json')
    def deferred_posts(self):
        out=subprocess.run(['gh','api','-X','GET','repos/bigospeedrun/site/contents/data/discord-records.json','-H','Accept: application/vnd.github.raw'],
                           capture_output=True,text=True,timeout=60)
        if out.returncode:raise RuntimeError('GitHub contents request failed')
        return json.loads(out.stdout).get('deferred',[])
    def croc_cert_state(self):
        out=subprocess.run(['gh','api','-X','GET','repos/bigospeedrun/site/contents/data/crocswap-certifications.json','-H','Accept: application/vnd.github.raw'],
                           capture_output=True,text=True,timeout=60)
        if out.returncode:
            if 'HTTP 404' in out.stderr:return {}  # Sites before 2026-10-30 have no such file.
            raise RuntimeError('GitHub contents request failed')
        return json.loads(out.stdout)
    def site_races(self):
        request=urllib.request.Request(SITE_RACES,headers={'User-Agent':'bos-deadman/1','Accept':'application/json'})
        with urllib.request.urlopen(request,timeout=30) as response:return races_from(json.loads(response.read(5*1024*1024)))
    def site_leaders(self):
        request=urllib.request.Request(SITE_RACES,headers={'User-Agent':'bos-deadman/1','Accept':'application/json'})
        with urllib.request.urlopen(request,timeout=30) as response:return leaders_from(json.loads(response.read(5*1024*1024)))
    def chat_facts_size(self):
        request=urllib.request.Request(SITE_RACES,headers={'User-Agent':'bos-deadman/1','Accept':'application/json'})
        with urllib.request.urlopen(request,timeout=30) as response:return json.loads(response.read(5*1024*1024)).get('factsSize')
    def board_slugs(self):
        request=urllib.request.Request(BOARD_LIST,headers={'User-Agent':'bos-deadman/1'})
        with urllib.request.urlopen(request,timeout=30) as response:return boards_from(response.read(5*1024*1024).decode())
    def discord_channels(self):
        config=json.loads((self.root/WATCH_OFFICE).read_text())
        token=Path(config['discord_token_file']).read_text().strip()
        request=urllib.request.Request(f"https://discord.com/api/v10/guilds/{config['discord_guild']}/channels",
                                       headers={'Authorization':'Bot '+token,'User-Agent':'DiscordBot (https://bigospeedrun.com, 1)'})
        with urllib.request.urlopen(request,timeout=30) as response:
            return [dict(id=c.get('id'),name=c.get('name'),type=c.get('type'),parent_id=c.get('parent_id')) for c in json.loads(response.read())]
    def open_issues(self,repo):
        out=subprocess.run(['gh','api','-X','GET',f'repos/{repo}/issues','-f','state=open','-f','per_page=100','--paginate'],
                           capture_output=True,text=True,timeout=60)
        if out.returncode:raise RuntimeError('GitHub issues request failed')
        # --paginate prints one JSON array per page.
        items=[];decoder=json.JSONDecoder();text=out.stdout.strip();index=0
        while index<len(text):
            page,index=decoder.raw_decode(text,index)
            items+=page
            while index<len(text) and text[index].isspace():index+=1
        # Pull requests count too: "nothing in bigospeedrun/* stays open indefinitely" (Nil), and
        # verifier PRs from 2026-10-15 stayed open unseen when only issues were read (2026-10-21).
        return [dict(number=i.get('number'),title=i.get('title'),html_url=i.get('html_url'),created_at=i.get('created_at'),
                     login=(i.get('user') or {}).get('login'),form=form_problem(i.get('body')),agent=(i.get('body') or '').startswith('This is an agent for Nil'),
                     pr='pull_request' in i,draft=i.get('draft') is True,body_sha256=hashlib.sha256((i.get('body') or '').encode('utf-8')).hexdigest(),
                     labels=[l.get('name') for l in i.get('labels') or [] if isinstance(l,dict)]) for i in items]
    def bot_comments(self,repo,number):
        """[(created_at, body)] of the github-actions bot comments on the first comment page."""
        out=subprocess.run(['gh','api','-X','GET',f'repos/{repo}/issues/{int(number)}/comments','-f','per_page=100'],
                           capture_output=True,text=True,timeout=60)
        if out.returncode:raise RuntimeError('GitHub comments request failed')
        return [(c.get('created_at') or '',c.get('body') or '') for c in json.loads(out.stdout)
                if c.get('user',{}).get('login')=='github-actions[bot]' and c.get('user',{}).get('type')=='Bot']
    def outside_comments(self,repo,number):
        """[(created_at, login)] of the comments from anyone except bots and our own accounts."""
        out=subprocess.run(['gh','api','-X','GET',f'repos/{repo}/issues/{int(number)}/comments','-f','per_page=100','--paginate','--slurp'],
                           capture_output=True,text=True,timeout=60)
        if out.returncode:raise RuntimeError('GitHub comments request failed')
        return [(c.get('created_at') or '',(c.get('user') or {}).get('login') or '') for page in json.loads(out.stdout) for c in page
                if (c.get('user') or {}).get('type')!='Bot' and (c.get('user') or {}).get('login') not in OWN_ACCOUNTS]
    def pr_head(self,repo,number):
        out=subprocess.run(['gh','api','-X','GET',f'repos/{repo}/pulls/{int(number)}'],capture_output=True,text=True,timeout=60)
        if out.returncode:raise RuntimeError('GitHub pull request read failed')
        return json.loads(out.stdout)['head']['sha']
    def bot_replied(self,repo,number):
        out=subprocess.run(['gh','api','-X','GET',f'repos/{repo}/issues/{int(number)}/comments','-f','per_page=100'],
                           capture_output=True,text=True,timeout=60)
        if out.returncode:raise RuntimeError('GitHub comments request failed')
        return any(c.get('user',{}).get('login')=='github-actions[bot]' and c.get('user',{}).get('type')=='Bot'
                   for c in json.loads(out.stdout))
    def issue_memory(self):
        path=self.root/ISSUE_MEMORY
        return json.loads(path.read_text()) if path.exists() else {}
    def remember_issues(self,memory):
        if not self.persist:return
        path=self.root/ISSUE_MEMORY;tmp=path.with_name(path.name+'.tmp')
        tmp.write_text(json.dumps(memory,indent=2)+'\n');tmp.replace(path)
    def race_channels_last_ok(self):
        path=self.root/'.git/race-channels.json'
        return parse(json.loads(path.read_text()).get('last_ok')) if path.exists() else None
    def race_leader_state(self):
        path=self.root/'.git/race-leader.json'
        return json.loads(path.read_text()) if path.exists() else {}
    def evidence_problems(self):
        path=self.root/'evidence-bundles.local.json'
        return json.loads(path.read_text()).get('problems',[]) if path.exists() else []
    def method_memory(self):
        path=self.root/METHOD_MEMORY
        return json.loads(path.read_text()) if path.exists() else {}
    def cert_memory(self):
        path=self.root/CERT_MEMORY
        return json.loads(path.read_text()) if path.exists() else {}
    def remember_cert(self,memory):
        if not self.persist:return
        path=self.root/CERT_MEMORY;tmp=path.with_name(path.name+'.tmp')
        tmp.write_text(json.dumps(memory));tmp.replace(path)
    def remember_method(self,memory):
        if not self.persist:return
        path=self.root/METHOD_MEMORY;tmp=path.with_name(path.name+'.tmp')
        tmp.write_text(json.dumps(memory,indent=2)+'\n');tmp.replace(path)
    def parity_memory(self):
        path=self.root/PARITY_MEMORY
        return json.loads(path.read_text()) if path.exists() else {}
    def remember_parity(self,memory):
        if not self.persist:return
        path=self.root/PARITY_MEMORY;tmp=path.with_name(path.name+'.tmp')
        tmp.write_text(json.dumps(memory,indent=2)+'\n');tmp.replace(path)
    def prove2me_memory(self):
        path=self.root/PROVE2ME_MEMORY
        return json.loads(path.read_text()) if path.exists() else {}
    def remember_prove2me(self,memory):
        if not self.persist:return
        path=self.root/PROVE2ME_MEMORY;tmp=path.with_name(path.name+'.tmp')
        tmp.write_text(json.dumps(memory,indent=2)+'\n');tmp.replace(path)
    def systemd(self,unit,*props):
        out=subprocess.run(['systemctl','--user','show',unit,'--no-pager']+[f'-p{p}' for p in props],
                           capture_output=True,text=True,timeout=30)
        if out.returncode:raise RuntimeError('systemctl show failed for '+unit)
        return dict(line.split('=',1) for line in out.stdout.splitlines() if '=' in line)
    def watch_errors(self):
        """The errors in pivot-watch.json that name a watchlist repo ('owner/repo: ...' or
        'owner/repo PR #n: ...')."""
        report=json.loads((self.root/'pivot-watch.json').read_text())
        repos={c['repo'] for c in json.loads((self.root/'other-bounds-watchlist.json').read_text())['families']}
        repos|={r['repo'] for r in json.loads((self.root/'pivot-watchlist.json').read_text())['repositories']}
        return [e for e in report.get('errors',[]) if isinstance(e,str) and e.split(':',1)[0].split(' PR #',1)[0] in repos]
    def stalled_sources(self):
        report=json.loads((self.root/'pivot-watch.json').read_text())
        cycle=report['other_bounds_checkpoint']['cycle'];states=report.get('other_bound_states',{})
        repos=dict.fromkeys(c['repo'] for c in json.loads((self.root/'other-bounds-watchlist.json').read_text())['families'])
        return [r for r in repos if (states.get(r,{}).get('checked_cycle') or 0)<cycle-2]
    def digest_last_ok(self,name):
        path=self.root/f'{name}.local.json'
        return parse(json.loads(path.read_text()).get('last_ok')) if path.exists() else None
    def pending_candidates(self):
        """Modification times of the candidate files the review session has not yet reviewed."""
        folder=self.root/'.git/watch-candidates-pending'
        return [datetime.fromtimestamp(p.stat().st_mtime,timezone.utc) for p in folder.glob('*.json')] if folder.exists() else []
    def unit_installed(self,unit):return (Path.home()/'.config/systemd/user'/unit).exists()
    def comment_tracked(self):
        path=self.root/'comment-watch.local.json'
        return json.loads(path.read_text()).get('tracked',{}) if path.exists() else {}
    def ack_pending(self):
        path=self.root/'discord-ack.local.json'
        return json.loads(path.read_text()).get('pending',{}) if path.exists() else {}
    def cron_runs(self,job):
        path=CRONJOBS/job/'runs.json'
        return json.loads(path.read_text()) if path.exists() else []
    def vps_host(self):
        host=(VPS_SECRETS/'boshealth.known_hosts').read_text().split()[0]
        if host.startswith('|'):raise RuntimeError('hashed known_hosts entry')
        return host
    def vps_health(self):
        known=VPS_SECRETS/'boshealth.known_hosts'
        host=self.vps_host()
        # The forced command takes no command; stderr is dropped so nothing about the key is printed.
        out=subprocess.run(boshealth_command(known,host,VPS_TAILNET),
                           stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=60)
        if out.returncode:raise RuntimeError(f'boshealth read exited {out.returncode}')
        return json.loads(out.stdout)
    def pause(self,seconds):time.sleep(seconds)
    def vps_memory(self):
        path=self.root/VPS_MEMORY
        return json.loads(path.read_text()) if path.exists() else {}
    def remember_vps(self,memory):
        if not self.persist:return
        path=self.root/VPS_MEMORY;tmp=path.with_name(path.name+'.tmp')
        tmp.write_text(json.dumps(memory,indent=2)+'\n');tmp.replace(path)
    def board_https(self):
        request=urllib.request.Request(BOARD_FEED,headers={'User-Agent':'bos-deadman/1','Accept':'application/json'})
        try:
            with urllib.request.urlopen(request,timeout=30) as response:return response.status
        except urllib.error.HTTPError as error:return error.code
    def board_cert_days(self):
        # Only the TLS handshake: the origin's cloudflare_only gate aborts after it, and no
        # HTTP request is sent. The default context checks the chain and the name.
        host=self.vps_host()
        try:raw=socket.create_connection((host,443),timeout=20)
        except Exception as error:raise ProbeFailed('connect',error,host) from error
        try:
            with raw:
                with ssl.create_default_context().wrap_socket(raw,server_hostname=BOARD_HOST) as tls:
                    cert=tls.getpeercert()
        except Exception as error:raise ProbeFailed('handshake',error,host) from error
        return (ssl.cert_time_to_seconds(cert['notAfter'])-time.time())/86400
    def board_egress_controls(self):
        """The box's own path to Cloudflare, one address family at a time: {'v4': 'ok'|error name, 'v6': ...}."""
        out={}
        for name,family in (('v4',socket.AF_INET),('v6',socket.AF_INET6)):
            try:address=socket.getaddrinfo(BOARD_HOST,443,family,socket.SOCK_STREAM)[0][4][:2]
            except OSError:out[name]='no address';continue
            try:socket.create_connection(address,timeout=10).close();out[name]='ok'
            except Exception as error:out[name]=type(error).__name__
        return out
    def board_backup(self):
        """(exit code, stdout) of vpsbackup.py fresh, or None before the first pull. stdout has two lines: the auntie copy
        (FRESH OK|FAIL ...), then the desktop copy (DESKTOP OK|FAIL ...)."""
        if not (VPS_BACKUP/'store'/'bigospeedrun-board').is_dir():return None
        out=subprocess.run(['python3','-I',str(VPS_BACKUP/'vpsbackup.py'),'fresh','bigospeedrun-board'],
                           capture_output=True,text=True,timeout=300)
        return out.returncode,out.stdout[:1000]
    def board_ack_log(self):
        """The board's pull log that vpsbackup.py appends to (ACK OK / ACK FAIL lines), or None if it is missing."""
        path=VPS_BACKUP/'store'/'bigospeedrun-board.log'
        return path.read_text(errors='replace') if path.exists() else None
    def board_memory(self):
        path=self.root/BOARD_MEMORY
        return json.loads(path.read_text()) if path.exists() else {}
    def remember_board(self,memory):
        if not self.persist:return
        path=self.root/BOARD_MEMORY;tmp=path.with_name(path.name+'.tmp')
        tmp.write_text(json.dumps(memory,indent=2)+'\n');tmp.replace(path)

# The desktop (Nil's 4090) sleeps or is off at times; vpsbackup.py fresh then cannot reach it over ssh. Its copy was
# fresh when last confirmed, and it holds a copy for vpsbackup's own limit (max_age_hours 26 in conf/bigospeedrun-board.json),
# so an unreachable desktop alerts only 26 h after the last DESKTOP OK (Lead, 2026-11-12: board-backup alerted at
# 11:37Z, "the desktop copy failed", while ssh to the desktop timed out). A desktop that answers with a missing,
# stale or wrong copy alerts at once.
DESKTOP_GRACE=26*H
UNREACHABLE=('ssh: connect to host','Connection timed out','Connection refused','No route to host',
             'Could not resolve hostname','desktop step timed out','Network is unreachable')

def backup_problem(code,text,board,now):
    """The board-backup problem for a non-zero vpsbackup.py fresh, or None (an unreachable desktop inside its grace).
    Remembers desktop_ok_at (the last DESKTOP OK) and desktop_unreachable_since in the board memory."""
    lines=[l.strip() for l in (text or '').splitlines() if l.strip()]
    auntie=next((l for l in lines if l.startswith('FRESH ')),lines[0] if lines else '')[:200]
    desk=next((l for l in lines if l.startswith('DESKTOP ')),'')
    if desk.startswith('DESKTOP OK'):board['desktop_ok_at']=now.isoformat();board.pop('desktop_unreachable_since',None)
    if code!=2:return 'no fresh backup: '+auntie
    reason=desk.split(' reason=',1)[1] if ' reason=' in desk else (desk or 'no DESKTOP line')
    if not any(mark in reason for mark in UNREACHABLE):
        board.pop('desktop_unreachable_since',None)
        return 'the desktop copy failed (the desktop answered): '+reason[:200]
    since=board.setdefault('desktop_unreachable_since',now.isoformat())
    last=board.get('desktop_ok_at')
    start=parse(last) if last else parse(since)
    if now-start<DESKTOP_GRACE:return None
    return (f'the desktop is unreachable since {pt(parse(since))} ({reason[:120]}); its copy was last confirmed '
            + (pt(parse(last)) if last else 'never by this check') + ', over 26 h ago')

def newest_ack(log):
    """('OK'|'FAIL', time or None) of the newest ACK line vpsbackup.py wrote, or None."""
    for line in reversed((log or '').splitlines()):
        words=line.split()
        if len(words)>=4 and words[1]=='bigospeedrun-board' and words[2]=='ACK' and words[3] in ('OK','FAIL'):
            try:when=parse(words[0])
            except ValueError:when=None
            return words[3],when
    return None

def systemd_time(value):
    # systemctl prints e.g. "Thu 2026-10-15 02:47:34 CEST"; "n/a" when never run.
    if not value or value=='n/a':return None
    out=subprocess.run(['date','-u','-d',value,'+%Y-%m-%dT%H:%M:%SZ'],capture_output=True,text=True,timeout=10)
    return parse(out.stdout.strip()) if out.returncode==0 else None

VPS_SETTLE_SECONDS=30
VPS_SETTLE_READS=4

def vps_settling(data):
    """True when a container of the site or the board is created, restarting or still starting its health check."""
    sections=[data]+([data['board']] if isinstance(data.get('board'),dict) else [])
    return any(c.get('present') and (c.get('status') in ('created','restarting') or c.get('health')=='starting')
               for section in sections for c in (section.get('containers') or {}).values())

def vps_deploy(data,now,memory):
    """(ok, problem) for the VPS deploy status; updates memory (held_since)."""
    problems=[];status=data.get('auto_deploy') or {}
    if status.get('missing') or status.get('malformed') or not status:
        problems.append('status.json '+('missing' if status.get('missing') else 'unreadable'))
    else:
        tick=parse(status.get('tick_at'))
        if not tick or now-tick>=45*timedelta(minutes=1):problems.append(f'last deploy tick {pt(tick)}')
        bad=[status['result']] if status.get('result') in VPS_BAD_RESULTS else []
        if status.get('stopped'):bad.append('stopped')
        if bad:problems.append('deploy '+'/'.join(dict.fromkeys(bad)))
        if status.get('held'):
            since=parse(memory.setdefault('held_since',now.isoformat(timespec='seconds')))
            if now-since>=24*H:problems.append(f'held since {pt(since)}')
        else:memory.pop('held_since',None)
        waiting=parse(status.get('waiting_since'))
        if status.get('waiting') and waiting and now-waiting>=24*H:problems.append(f'green commit waiting since {pt(waiting)}')
        elif status.get('waiting') and status.get('phase')=='backup' and waiting and now-waiting>=H:
            problems.append(f'waiting for an off-box backup before a migration since {pt(waiting)}')
        # tick_error_since can outlive the error in a held/locked/stopped status; only a tick_error result counts.
        erring=parse(status.get('tick_error_since')) if status.get('result')=='tick_error' else None
        if erring and now-erring>=H:problems.append(f'ticks failing since {pt(erring)}')
        # A tick that found the lock taken ends before the unit check, so its units stay 'unchecked'.
        if status.get('units')!='ok' and not (status.get('result')=='locked' and status.get('units')=='unchecked'):
            problems.append(f"units {status.get('units')}")
    for name,c in sorted((data.get('containers') or {}).items()):
        if not c.get('present') or c.get('error') or c.get('status')!='running' or c.get('health') not in (None,'healthy'):
            problems.append(f"{name} {'missing' if not c.get('present') else str(c.get('status'))+'/'+str(c.get('health'))}")
    if not data.get('containers'):problems.append('no container states')
    return not problems,('; '.join(problems)[:300] or None)

def race_channel_name(title):
    # Discord channel name of a race: its site name in slug form ("Catalan’s constant" -> catalans-constant).
    text=title.lower().replace('\u2019','').replace("'",'')
    return re.sub(r'[^a-z0-9]+','-',text).strip('-')

def races_from(knowledge):
    """[(board slug, channel name, category)] of the races listed on the site, in site order."""
    races=[]
    for p in knowledge.get('problems',[]):
        m=re.fullmatch(r'/([a-z0-9][a-z0-9-]*)',p.get('path',''))
        if m:races.append((m[1],race_channel_name(p.get('name') or p['title']),'Big O'))
    for r in knowledge.get('otherBounds',{}).get('rows',[]):
        m=re.fullmatch(r'/other/([a-z0-9][a-z0-9-]*)',r.get('path',''))
        if m:races.append(('other-'+m[1],race_channel_name(r['title']),'Other bounds'))
    if not races:raise ValueError('no races in the site data')
    return races

def boards_from(llms):
    return re.findall(r'(?m)^- \[[^\]]*\]\(https://board\.bigospeedrun\.com/([a-z0-9][a-z0-9-]*)\)',llms)

def parity_problems(races,boards,channels):
    problems=[]
    want={slug for slug,_,_ in races}
    for slug in sorted(want-set(boards)):problems.append('no board for '+slug)
    for slug in sorted({b for b in boards if boards.count(b)>1}):problems.append('two boards named '+slug)
    for slug in sorted(set(boards)-want):problems.append('extra board '+slug)
    have={}
    for c in channels:
        if c.get('type')==0 and c.get('parent_id') in RACE_CATEGORIES:have.setdefault((RACE_CATEGORIES[c['parent_id']],c.get('name')),[]).append(c)
    expected={(category,name):slug for slug,name,category in races}
    for (category,name),slug in expected.items():
        count=len(have.get((category,name),[]))
        if count==0:problems.append(f'no Discord channel #{name} in {category} for {slug}')
        elif count>1:problems.append(f'{count} Discord channels #{name} in {category}')
    for key in sorted(set(have)-set(expected)):problems.append(f'extra Discord channel #{key[1]} in {key[0]}')
    return problems

def parity_check(src,now,results):
    memory=src.parity_memory()
    try:
        problems=parity_problems(src.site_races(),src.board_slugs(),src.discord_channels())
    except Exception as error:
        memory['read_failures']=memory.get('read_failures',0)+1
        if memory['read_failures']>=2:results['race-parity']=(False,f"cannot read the race lists ({memory['read_failures']} runs in a row): "+type(error).__name__,None,PARITY_LINK)
        else:results['race-parity']=(memory.get('last_ok',True),memory.get('last_problem'),None,PARITY_LINK)
        src.remember_parity(memory);return
    memory['read_failures']=0
    problem=safe_text('; '.join(problems),500) if problems else None
    memory['last_ok']=not problems;memory['last_problem']=problem;src.remember_parity(memory)
    results['race-parity']=(not problems,problem,None if problems else now,PARITY_LINK)

# `current` in chat-knowledge.json lists every row of rank 1 in rank order (boardLeaders in the site's sssp-board.ts): a tie
# row with an equal bound shares rank 1 but ranks after the leader (Nil rule 2026-11-04: higher level, then the earlier
# row). Only current[0] leads its board (Lead, 2026-12-15: the Max tie row on /integer-multiplication was flagged as a
# leader). /directed-sssp lists its frontier there, and every frontier row leads.
FRONTIER_BOARDS={'/directed-sssp'}

def leaders_from(knowledge):
    """[(board path, row id, has a method note)] of the current leaders of the boards listed on the site."""
    leaders=[]
    for p in knowledge.get('problems',[]):
        rows=p.get('current',[])
        if p['path'] not in FRONTIER_BOARDS:rows=rows[:1]
        for r in rows:leaders.append((p['path'],r['id'],bool(str(r.get('method') or '').strip())))
    if not leaders:raise ValueError('no leaders in the site data')
    return leaders

def method_check(src,now,results):
    memory=src.method_memory()
    try:leaders=src.site_leaders()
    except Exception as error:
        memory['read_failures']=memory.get('read_failures',0)+1
        if memory['read_failures']>=2:results['method-note']=(False,f"cannot read the site leaders ({memory['read_failures']} runs in a row): "+type(error).__name__,None,METHOD_LINK)
        else:results['method-note']=(memory.get('last_ok',True),memory.get('last_problem'),None,METHOD_LINK)
        src.remember_method(memory);return
    memory['read_failures']=0
    seen=memory.get('missing',{});missing={}
    problems=[]
    for path,row_id,has_note in leaders:
        if has_note or row_id in METHOD_EXEMPT:continue
        key=path+' '+row_id;since=parse(seen.get(key)) or now;missing[key]=since.isoformat()
        if now-since>=METHOD_LIMIT:problems.append(f'no method note for the leader {row_id} of {path} since {pt(since)}')
    problem=safe_text('; '.join(problems),500) if problems else None
    memory['missing']=missing;memory['last_ok']=not problems;memory['last_problem']=problem;src.remember_method(memory)
    results['method-note']=(not problems,problem,None if problems else now,METHOD_LINK)

def chat_facts_check(src,now,results):
    try:size=src.chat_facts_size()
    except Exception:return
    # A report of another form is a fault of this item only: it must not stop the other checks.
    if not (isinstance(size,dict) and type(size.get('bytes')) is int and isinstance(size.get('cut'),list)):
        results['chat-facts']=(False,'the site build reports no size of the chat facts (factsSize)',None,CHAT_FACTS_LINK);return
    problems=[f'the chatbot no longer gets {safe_text(name)}: its facts reached the cap of 250 KB' for name in size['cut']]
    if size.get('overCap'):problems.append('the chatbot facts stay over the cap of 250 KB, and no field is left to take out')
    if problems:results['chat-facts']=(False,SET_SEP.join(problems),None,CHAT_FACTS_LINK)
    elif size['bytes']<=CHAT_FACTS_CLEAR:results['chat-facts']=(True,None,now,CHAT_FACTS_LINK)

def cert_check(src,now,results):
    # One failed read of the file is a blip (like method_check); two in a row alert.
    memory=src.cert_memory()
    try:error=(src.croc_cert_state() or {}).get('read_error')
    except Exception as error_read:
        memory['read_failures']=memory.get('read_failures',0)+1;src.remember_cert(memory)
        if memory['read_failures']>=2:results['croc-certifications']=(False,f"cannot read data/crocswap-certifications.json ({memory['read_failures']} runs in a row): "+type(error_read).__name__,None,CERT_LINK)
        else:results['croc-certifications']=(True,None,None,CERT_LINK)
        return
    if memory.get('read_failures'):memory['read_failures']=0;src.remember_cert(memory)
    since=parse((error or {}).get('since'))
    if error and since and now-since>=CERT_LIMIT:
        results['croc-certifications']=(False,safe_text(f"the CrocSwap certification read has failed since {pt(since)}: {error.get('message')}; new certifications stay unapplied",500),None,CERT_LINK)
    else:results['croc-certifications']=(True,None,now,CERT_LINK)

# A verifier item whose current version got the bot's claimed-only result is not stale (Lead, 2026-10-23;
# the verifier closes such items since dbf084a, so this matters for older open items). SNOOZED holds
# (repo, number): (from, until, head). The item is skipped until `until`; after that it alerts again. `from` is the
# snooze start: only comments after it count as new. `head` is the PR head sha at the snooze (None for an issue).
# Verifier statement PRs #12 and #21 (Lead, 2026-10-24): on 2026-10-28 Reviewer closes them with "reopen
# when ready" if their authors do not answer; they alert again only if that close does not happen.
SNOOZED={('bigospeedrun/verifier',12):('2026-10-24T00:34:00+00:00','2026-10-29T00:00:00+00:00','4cfb6db4d58932e3bbf22f3abd5f97831d981e94'),
         ('bigospeedrun/verifier',21):('2026-10-24T00:34:00+00:00','2026-10-29T00:00:00+00:00','f44a54607356a8a4a2fcfd65e39433d9f102fa1f'),
         # Route requests that wait by decision (Lead, 2026-12-09, 2026-12-10): #264 (critical-line zeros) stays open until
         # its route opens; #321 (contingency tables) and then #327 (deterministic factoring) are assessed after that.
         # Each had our reply; quiet until 2026-12-16 00:00 PT. #321 renewed 2026-12-11 00:40Z (Lead) after Max's
         # 12-10 10:27Z bound update (20400*d^17) and our reply 2/3; the snooze starts after both.
         ('bigospeedrun/verifier',264):('2026-12-09T23:50:00+00:00','2026-12-16T08:00:00+00:00',None),
         ('bigospeedrun/verifier',321):('2026-12-11T00:40:00+00:00','2026-12-16T08:00:00+00:00',None),
         # #327 renewed 2026-12-14 10:20Z (Lead) after Max's 10:02:53Z comment: waiting on licence answers
         # (gldanoob/int-fac#1, CocoSgt/riemann-hypothesis-lean#7) + the GRH measuring run; our replies 3/3 reserved.
         ('bigospeedrun/verifier',327):('2026-12-14T10:03:00+00:00','2026-12-16T08:00:00+00:00',None),
         # #334 (Max, critical-line zeros): its first run lost the runner (no final receipt); verifier requeue fix f72cfbbf,
         # rerun after the current queue run (Lead, 2026-12-12). Our holding reply 1/3 at 13:38Z; quiet until about 12 h
         # after the rerun's expected end (a 5-6.5 h run, possibly after #341/#342).
         ('bigospeedrun/verifier',334):('2026-12-12T13:38:30+00:00','2026-12-13T14:00:00+00:00',None),
         # #360 (Max, critical-line zeros): requeue run 49225767824 ran out of time in the BUILD (our time wall, not the
         # proof). Build split, requeue (Lead, 2026-12-14 17:50Z): DP splits the build over more jobs, then we requeue.
         # Our reply 2/3 says so. Run 49546539366 (12-15 13:04Z) failed in setup (apt-get update on the runner); DP's
         # apt retry e3e3cb33, requeue 49552909402; run 49554798198 builds since 13:47Z. Cap: 3 build jobs x 350 min +
         # verify 350 min = ~12-16 13:10Z; + 12 h = until 12-17 01:30Z.
         ('bigospeedrun/verifier',360):('2026-12-14T17:50:00+00:00','2026-12-17T01:30:00+00:00',None),
         # #371 (ct: the verifier fixed p = 17): the p switch is LIVE (verifier fd5d2272, site 52a966d0). The 4 ct smokes run
         # one at a time (main passed, control matched, M1 since 14:52Z, then M2). After they match: 2/3 and close (Lead,
         # 2026-12-15). Smokes end ~16:30Z; + 6 h = until 12-15 22:30Z.
         ('bigospeedrun/verifier',371):('2026-12-15T15:00:00+00:00','2026-12-15T22:30:00+00:00',None),
         # #363 (Max, integer multiplication rerun): branch run 49277928392 passed (tie row with Reviewer/Lead).
         ('bigospeedrun/verifier',363):('2026-12-14T14:25:00+00:00','2026-12-15T00:00:00+00:00',None)}
# A snoozed item still alerts on outside activity (Lead, 2026-10-26: a comment by an outside author on #21 stayed hidden
# for the snooze): a comment after its `from` from anyone except OWN_ACCOUNTS and bots, or a PR head that differs from
# its `head`. Each new comment or head changes the alert text, so it alerts once per change. A failed read goes up to
# issue_check (two in a row alert).
assert all(isinstance(v,tuple) and len(v)==3 for v in SNOOZED.values()),'SNOOZED values are (from, until, head)'
OWN_ACCOUNTS={'nmamano'}

def snooze_activity(src,repo,item,now):
    """Text that names the outside activity on a snoozed item, or None when it is quiet or not snoozed."""
    entry=SNOOZED.get((repo,item.get('number')))
    if not entry or now>=parse(entry[1]):return None
    since,_,seen=entry;n=int(item['number']);notes=[]
    new=[(at,who) for at,who in src.outside_comments(repo,n) if parse(at) and parse(at)>parse(since)]
    if new:notes.append(f"{len(new)} new outside comment(s), last by {safe_text(new[-1][1],40)} at {safe_text(new[-1][0],20)}")
    if item.get('pr') and seen:
        head=src.pr_head(repo,n)
        if head!=seen:notes.append(f'new head {head[:7]}')
    return '; '.join(notes) or None

def claimed_only(src,repo,item,now):
    """The verifier marked this item's current version Claimed-only (no proof run), or it is snoozed."""
    entry=SNOOZED.get((repo,item.get('number')))
    if entry and now<parse(entry[1]):return True
    if repo!='bigospeedrun/verifier':return False
    n=int(item['number'])
    try:
        comments=src.bot_comments(repo,n)
        if item.get('pr'):
            head=src.pr_head(repo,n)
            return any(body.startswith(f'<!-- bos-pr-v2 {n} {head} -->') and '**claimed_only**' in body for _,body in comments)
        # An issue version is its body: the acknowledgement names the body hash; claimed-only comes after it.
        acked=[at for at,body in comments if body.startswith(f"<!-- bos-ack-v1 {n} {item.get('body_sha256')} -->")]
        return bool(acked) and any(body.startswith(f'<!-- bos-claimed-v1 {n} ') and at>=min(acked) for at,body in comments)
    except Exception:
        return False  # An unreadable item stays stale: alert rather than hide it.

def scan_timer_check(src,now,results,to_time,name,unit):
    """A timer of ours that dispatches a scan of submissions.yml: its last run was ok, and it fired in the last 75 min."""
    try:
        service=src.systemd(unit+'.service','Result','ExecMainStatus','ExecMainExitTimestamp')
        timer=src.systemd(unit+'.timer','LastTriggerUSec','ActiveState')
        fired=to_time(timer.get('LastTriggerUSec'));ended=to_time(service.get('ExecMainExitTimestamp'))
        link=f'journalctl --user -u {unit}.service'
        if timer.get('ActiveState')!='active':results[name]=(False,'timer not active',ended,link)
        elif service.get('Result')!='success' or service.get('ExecMainStatus')!='0':
            results[name]=(False,f"last run {service.get('Result')} (exit {service.get('ExecMainStatus')})",None,link)
        elif not fired or now-fired>=75*timedelta(minutes=1):results[name]=(False,'timer has not fired in 75 min',ended,link)
        else:results[name]=(True,None,ended,link)
    except Exception as error:
        results[name]=(False,'cannot read systemd state: '+type(error).__name__,None,f'systemctl --user status {unit}.timer')

def issue_check(src,now,results):
    memory=src.issue_memory()
    try:
        stale=[]
        for repo in ISSUE_REPOS:
            for issue in src.open_issues(repo):
                opened=parse(issue['created_at'])
                if not opened or now-opened<24*H:continue
                note=snooze_activity(src,repo,issue,now)
                if note or not claimed_only(src,repo,issue,now):stale.append((opened,repo,issue,note))
    except Exception as error:
        memory['read_failures']=memory.get('read_failures',0)+1
        if memory['read_failures']>=2:results['stale-issues']=(False,f"cannot read the issues ({memory['read_failures']} runs in a row): "+type(error).__name__,None,ISSUE_LINK)
        else:results['stale-issues']=(memory.get('last_ok',True),memory.get('last_problem'),None,ISSUE_LINK)
        src.remember_issues(memory);return
    memory['read_failures']=0
    parts=[]
    for opened,repo,issue,note in sorted(stale,key=lambda s:(s[1],s[2]['number'] or 0))[:10]:
        hours=int((now-opened)/H)
        parts.append(f"{repo.split('/')[1]}#{int(issue['number'])}{' (PR)' if issue.get('pr') else ''} \"{safe_text(issue.get('title'),60)}\" open {hours//24} d {hours%24} h {safe_text(issue.get('html_url'),100)}"
                     +(f' (snoozed, but: {note})' if note else ''))
    if len(stale)>10:parts.append(f'and {len(stale)-10} more')
    problem=(f'{len(stale)} issue(s) or PR(s) open for 24 h or more: '+'; '.join(parts)) if stale else None
    memory['last_ok']=not stale;memory['last_problem']=problem;src.remember_issues(memory)
    results['stale-issues']=(not stale,problem,None if stale else now,ISSUE_LINK)

def reply_check(src,now,results):
    """Each verifier submission issue and each verifier PR that is no draft, older than REPLY_LIMIT, has a bot reply.
    One string per item (no age in it), so the set item alerts once per item."""
    try:
        found=[]
        for issue in src.open_issues(SUBMISSION_REPO):
            opened=parse(issue['created_at'])
            if not opened or now-opened<REPLY_LIMIT:continue
            if not (issue.get('pr') or issue.get('form') or str(issue.get('title') or '').startswith(SUBMISSION_TITLE)):continue
            # A maintainer test issue (label test, Lead 2026-11-06): the silent smokes post nothing by design.
            if 'test' in (issue.get('labels') or []):continue
            # A draft PR gets no reply by design (verifier bf55f7b9). One that is ready late can alert once before the next scan.
            if issue.get('draft'):continue
            if src.bot_replied(SUBMISSION_REPO,issue['number']):continue
            found.append(f"verifier#{int(issue['number'])}{' (PR)' if issue.get('pr') else ''} \"{safe_text(issue.get('title'),60)}\" "
                         f"has no bot reply {safe_text(issue.get('html_url'),100)}")
        results['unanswered-submissions']=(not found,SET_SEP.join(sorted(found)) or None,None if found else now,REPLY_LINK)
    except Exception as error:
        results['unanswered-submissions']=(False,'cannot read the verifier issues and replies: '+type(error).__name__,None,REPLY_LINK)

def flood_check(src,now,results):
    """More than FLOOD_LIMIT open submission issues of one author for one problem. One string per author and problem, with no number in it,
    so a flood alerts once."""
    try:
        count={}
        for issue in src.open_issues(SUBMISSION_REPO):
            if issue.get('pr') or not issue.get('form') or 'test' in (issue.get('labels') or []):continue
            key=(str(issue.get('login')),issue['form']);count[key]=count.get(key,0)+1
        found=[f'{safe_text(login,40)} has more than {FLOOD_LIMIT} open submissions for {problem} in the verifier; nothing closes by itself: decide which ones run'
               for (login,problem),n in sorted(count.items()) if n>FLOOD_LIMIT]
        results['submission-flood']=(not found,SET_SEP.join(found) or None,None if found else now,FLOOD_LINK)
    except Exception as error:
        results['submission-flood']=(False,'cannot read the verifier issues: '+type(error).__name__,None,FLOOD_LINK)

def agent_check(src,now,results):
    """The verifier and the site read a submission with the agent line as a real one (2027-01-02). Only the label test keeps a maintainer
    test off the board, and the post of a new claim comes a day later, so this alert is in time."""
    try:
        found=[f"verifier#{issue['number']} has the agent line and no label test: add the label if it is a maintainer test, its Claimed row then leaves the site"
               for issue in src.open_issues(SUBMISSION_REPO)
               if issue.get('agent') and issue.get('form') and not issue.get('pr') and 'test' not in (issue.get('labels') or [])]
        results['agent-submission']=(not found,SET_SEP.join(found) or None,None if found else now,FLOOD_LINK)
    except Exception as error:
        results['agent-submission']=(False,'cannot read the verifier issues: '+type(error).__name__,None,FLOOD_LINK)

def safe_text(value,cap=200):
    # data/prove2me.json reasons quote prove2.me page text: ASCII escapes, one line, capped.
    text=ascii(str(value))[1:-1]
    text=' '.join(text.replace('\\n',' ').replace('\\r',' ').replace('\\t',' ').split())
    return text if len(text)<=cap else text[:cap-3]+'...'

def step_seconds(step):
    """The wall time of a jobs-API step, or None."""
    try:return (parse(step['completed_at'])-parse(step['started_at'])).total_seconds()
    except (KeyError,TypeError,ValueError):return None

# The direct step runs under continue-on-error, so the jobs API gives it the conclusion 'success' even when it failed or
# hit its 14-min timeout (2026-11-12: exit 124 on every hourly run from 06:18Z; this check stayed OK for 5 h and #187's
# import waited). The site workflow's next step, DIRECT_MARKER, runs only when the direct step did not succeed. Runs
# from before that step: a direct step that ran for DIRECT_TIMEOUT or longer was stopped by `timeout 14m`.
DIRECT_MARKER='Report a failed direct step'
DIRECT_TIMEOUT=13.5*60

def direct_failed(steps):
    """'timeout', 'failure' or None for one run's steps (name -> step dict)."""
    step=steps[DIRECT_STEP];seconds=step.get('seconds')
    if seconds is not None and seconds>=DIRECT_TIMEOUT:return 'timeout'
    if step.get('conclusion')=='failure' or steps.get(DIRECT_MARKER,{}).get('conclusion') not in (None,'skipped'):return 'failure'
    return None

def direct_check(src,now,done,run_steps,results):
    """direct-import: the soft direct step failed in the 2 newest completed runs, or has not passed for 3 h, or no run
    shows it at all."""
    streak=0;good=None;read=0;error=None;timeouts=0;listed=0;missing=0
    for run in done[:6]:
        # A run whose steps GitHub does not give (after the retries) is no verdict: skip it. Only a check that can
        # read none of the 6 newest completed runs alerts (2026-11-11: 5 jobs reads failed, no direct step failed).
        try:steps={s['name']:s for s in run_steps(run)}
        except Exception as e:
            error=e;continue
        read+=1
        # GitHub can list a run with no steps for a while (prove2me_check). A run with no direct step is no verdict
        # either; before, it counted as a good run and could end a failure streak (Reviewer, 2026-11-11).
        # So is a run that skipped the step: an earlier step failed, and site-refresh reports that.
        if DIRECT_STEP not in steps:
            missing+=bool(steps);continue
        listed+=1
        if steps[DIRECT_STEP].get('conclusion')=='skipped':continue
        failed=direct_failed(steps)
        if failed:
            if good is None:streak+=1;timeouts+=failed=='timeout'
        elif good is None:
            good=parse(run['created_at'])
    if not read and error is not None:raise error
    if streak>=2 or (streak and (not good or now-good>=3*H)):
        try:reason=src.direct_reason(done[0])
        except Exception as error:reason='cannot read the step log: '+type(error).__name__
        problem=(f'the direct step kept the previous bundle in the {streak} newest run(s)'
                 +(f' ({timeouts} stopped by its 14-min timeout)' if timeouts else '')+(f': {safe_text(reason,300)}' if reason else ''))
        results['direct-import']=(False,problem,good,done[0].get('html_url') or DIRECT_LINK)
    elif missing>=2 and not listed:
        # The site workflow renamed or dropped the step: this check would stay OK for ever (Reviewer, 2026-11-11). Two runs, so
        # that one run with a part of its steps does not alert.
        results['direct-import']=(False,'direct step not found: no readable refresh run lists "'+DIRECT_STEP+'" (renamed in the site workflow? then change DIRECT_STEP in deadman.py)',
                                  None,done[0].get('html_url') or DIRECT_LINK)
    else:
        results['direct-import']=(True,None,good,DIRECT_LINK)

POST_MARKER='Report a failed record post plan'
POST_PLANS=('Plan Discord record notifications','Plan X record notifications')
POST_LINK='~/nil/bigospeedrun-notes/record-post-plan-crash.md; https://github.com/bigospeedrun/site/actions/workflows/refresh-data.yml'

def post_plan_check(done,run_steps,results):
    """post-plan: the newest completed refresh run with a verdict. The marker step ran: the plan crashed. Both plan steps ran and the
    marker did not: good. Any other run (steps not readable, stopped before a plan) says nothing, so the older run counts. With no
    verdict in 6 runs the item is left out, which keeps its state: never a false "recovered"."""
    for run in done[:6]:
        try:steps={s['name']:s.get('conclusion') for s in run_steps(run)}
        except Exception:continue
        ran=lambda name:steps.get(name) not in (None,'skipped','cancelled')
        if not ran(POST_MARKER) and not all(map(ran,POST_PLANS)):continue
        crashed=ran(POST_MARKER)
        results['post-plan']=(not crashed,'the plan of the record posts crashed in the newest refresh run that reached it: no record post goes out until it is fixed (the step log says if it is Discord or X)' if crashed else None,
                              None if crashed else parse(run['created_at']),run['html_url']+' ; '+POST_LINK if crashed and run.get('html_url') else POST_LINK)
        return

POSTS_SINCE=datetime(2026,12,31,tzinfo=timezone.utc)
POSTS_WAIT=timedelta(minutes=30)  # a refresh writes the entry before it sends, so a younger one can still be on its way
X_WAIT=timedelta(hours=6)
NOTE_WAIT=timedelta(hours=2)
X_NOTE_WAIT=timedelta(hours=24)  # an X post that waits for the note of its submission (`unconfirmed`)
NOTE_LINK='~/nil/bigospeedrun-site/data/direct-notes.json (a credit note for the row; rules: scripts/discord-records.md, last part)'
POSTS_LINK='how to send it by hand: ~/nil/bigospeedrun-site/scripts/discord-records.md and x-records.md; data/discord-unsent.json, data/x-posts.json (site main)'

def lost_posts(unsent,posts,x,now):
    """One string per record post that did not go out, with no text that changes later (record-posts is a set item)."""
    def row(key):
        try:board,record=json.loads(key[:key.rindex(':')])[:2]
        except Exception:return 'key '+safe_text(key,120)
        return f'{safe_text(board,40)}, row {safe_text(record,80)}'
    def due(at,wait):
        try:at=parse(at)
        except Exception:at=None
        return at is None or at>=POSTS_SINCE and now-at>=wait
    def when(at):
        try:return pt(parse(at))
        except Exception:return 'unknown time'
    def state(entry):
        if entry.get('status')=='failed':return 'refused'+(f" (HTTP {int(entry['code'])})" if entry.get('code') else f" ({safe_text(entry.get('reason'),60)})")
        if str(entry.get('reason')).startswith('reserved before'):return 'no result saved (the send step stopped, or its log was not saved), it can be out: look first'
        return f"outcome unknown ({safe_text(entry.get('reason'),60)}), it can be out: look first"
    accepted={p['key'] for p in posts}
    found=[f"Discord: {row(k)}: {state(e)}, {when(e.get('at'))}; X did not get it either" for k,e in unsent.items() if k not in accepted and due(e.get('at'),POSTS_WAIT)]
    found+=[f"X: {row(k)}: {state(e)}, {when(e.get('at'))}" for k,e in x.items() if e.get('status') in ('failed','unknown') and due(e.get('at'),POSTS_WAIT)]
    found+=[f"X: {row(p['key'])}: on Discord since {when(p.get('posted_at'))}, still not on X; each refresh tries it (credits, rate limit or X error, see the step log)"
            for p in posts if p['key'] not in x and not p.get('deleted_at') and not p.get('unconfirmed') and due(p.get('posted_at'),X_WAIT)]
    held=[p for p in posts if p.get('unconfirmed') and p['key'] not in x and not p.get('deleted_at')]
    found+=[f"Discord: {row(p['key'])}: posted {when(p.get('posted_at'))} at the limit, without a credit note; X waits for the note" for p in held]
    found+=[f"X: {row(p['key'])}: waits for the credit note for more than 24 h (on Discord since {when(p.get('posted_at'))})" for p in held if due(p.get('posted_at'),X_NOTE_WAIT)]
    return sorted(set(found))

def record_posts_check(src,now,results):
    try:found=lost_posts(*src.post_logs(),now)
    except (RuntimeError,subprocess.TimeoutExpired):return
    except Exception as error:
        results['record-posts']=(False,'cannot read the record post logs of the site: '+type(error).__name__,None,POSTS_LINK);return
    results['record-posts']=(not found,SET_SEP.join(found) or None,None if found else now,POSTS_LINK)

HOLDS={'port':'it calls itself a port or refile; add its note in data/direct-notes.json',
       'derivation':'the derivation report needs a decision (data/review-decisions.json derivations)',
       'pair':'the result of its PR and issue pair needs a look (verifier labels and comments)'}
HELD_LINK='site main data/direct-submissions.json (held_results); a result that stays off the board: data/review-decisions.json holds'

def held_check(src,now,results):
    try:
        found=[]
        for h in src.held_results():
            number=re.fullmatch(r'direct-(?:issue|pr)-([1-9][0-9]*)',h['id'])[1]
            found.append(f"{safe_text(h['problem'],40)} https://github.com/bigospeedrun/verifier/issues/{number} passed the Lean checks and is held: "
                         +HOLDS.get(h['hold'],'hold '+safe_text(h['hold'],40))+(f'. Words of the author: "{safe_text(h["matched"],200)}"' if h.get('matched') else ''))
    except (RuntimeError,subprocess.TimeoutExpired):return
    except Exception as error:
        results['held-results']=(False,'cannot read held_results of the site: '+type(error).__name__,None,HELD_LINK);return
    results['held-results']=(not found,SET_SEP.join(sorted(found)) or None,None if found else now,HELD_LINK)

def trust_check(src,now,results):
    def controller(path):  # untrusted_path of the site's direct_refresh.py: these files have no effect on a check
        return not path.startswith(('submissions/','auto-research/')) and path!='auto-research.md'
    try:
        found=[];trusted=src.trusted_blobs()
        revisions=[revision for revision,first in src.verifier_revisions(now).items() if now-first>=TRUST_WAIT]
        with ThreadPoolExecutor(4) as pool:trees=list(pool.map(src.verifier_files,revisions))  # up to 11 trees of 2 s each
        for revision,tree in zip(revisions,trees):
            files={e['path']:dict(sha=e['sha'],mode=e['mode']) for e in tree if e['type']!='tree' and controller(e['path'])}
            if files not in trusted:
                found.append(f'the verifier runs at https://github.com/bigospeedrun/verifier/commit/{revision} use files that the site does not trust: '
                             'the import refuses their results, and no row changes, until the trust entry is on site main')
    except (RuntimeError,subprocess.TimeoutExpired):return
    except Exception as error:
        results['verifier-trust']=(False,'cannot compare the verifier revisions with the trust file of the site: '+type(error).__name__,None,TRUST_LINK);return
    results['verifier-trust']=(not found,SET_SEP.join(sorted(found)) or None,None if found else now,TRUST_LINK)

def post_note_check(src,now,results):
    found=[]
    try:
        for entry in src.deferred_posts():
            if not entry.get('credit'):continue
            since=parse(entry['credit']['since'])
            if now-since<NOTE_WAIT:continue
            board,record=json.loads(entry['key'][:entry['key'].rindex(':')])[:2]
            found.append(f'the post of {safe_text(board,40)}, row {safe_text(record,80)}, waits for its credit note since {pt(since)}; without it, Discord gets the post after 6 h')
    except (RuntimeError,subprocess.TimeoutExpired):return
    except Exception as error:  # a file that we cannot read must not stop the other items
        results['post-note']=(False,'cannot read the waiting record posts of the site: '+type(error).__name__,None,NOTE_LINK);return
    results['post-note']=(not found,SET_SEP.join(sorted(found)) or None,None if found else now,NOTE_LINK)

def prove2me_check(src,latest,results):
    memory=src.prove2me_memory();link=(latest or {}).get('html_url') or 'https://github.com/bigospeedrun/site/actions/workflows/refresh-data.yml'
    try:
        if latest is None:raise RuntimeError('no completed refresh run')
        steps=src.run_steps(latest)
        names={s['name']:s.get('conclusion') for s in steps}
    except Exception as error:
        if memory.get('armed'):results['prove2me-import']=(False,'cannot read the refresh run steps: '+type(error).__name__,None,link)
        return
    # GitHub can list a completed run with no steps at all for a while (run 40115413828, 2026-10-24: the
    # check at 17:37Z probably saw none, and a later read lists all 26). That is no verdict: the item keeps its
    # last state, and the next check reads the run again. A run with other steps but no import step still alerts.
    # The wait is bounded (Reviewer, 2026-10-24): the third empty read in a row alerts. The text has no count: a
    # changed text alerts again (REALERT_ON_CHANGE), and the alert is sent once.
    empty=0 if steps else int(memory.get('empty_reads',0))+1
    if memory.get('empty_reads',0)!=empty:memory['empty_reads']=empty;src.remember_prove2me(memory)
    if not steps:
        if memory.get('armed') and empty>=PROVE2ME_EMPTY_READS:
            results['prove2me-import']=(False,f'the newest refresh run was listed with no steps in {PROVE2ME_EMPTY_READS} or more checks in a row',None,link)
        return
    if PROVE2ME_STEP not in names:
        if memory.get('armed'):results['prove2me-import']=(False,'the newest refresh run has no prove2.me import step',None,link)
        return
    memory['armed']=True;src.remember_prove2me(memory)
    failed='failure' in [names.get(step) for step in (PROVE2ME_STEP,*sorted(PROVE2ME_FAIL_STEPS))]
    try:
        boards=src.prove2me_state().get('boards',{})
        held=[f"{safe_text(slug,40)}: {safe_text(b.get('reason'))}" for slug,b in sorted(boards.items())[:10] if isinstance(b,dict) and b.get('status')=='held']
        problem='import held for '+'; '.join(held) if held else 'import step failed without a held board (parse or crash; read the run log)' if failed else None
    except Exception as error:
        problem='cannot read data/prove2me.json: '+type(error).__name__
    if not problem:
        results['prove2me-import']=(True,None,parse(latest.get('created_at')),link)
        return
    results['prove2me-import']=(False,safe_text(problem,500)+' (review data/prove2me-trust.json)',None,link)

CLAIM_WAIT=4*H  # a CrocSwap claim waits for an Ops batch up to this long (Lead, 2026-11-11)

def late_claims(queue,now):
    """The claims of data/claim-review.json that have waited over CLAIM_WAIT from their "since" (written by the site
    refresh). A claim without a readable "since" (a site before 2026-11-11) counts as late. A claim with head_changed (a
    decided PR with a new head: its row has left the board; Lead, 2026-11-11, #7155) counts at once."""
    def late(q):
        if q.get('head_changed') is True:return True
        try:return now-parse(q['since'])>CLAIM_WAIT
        except Exception:return True
    return [q for q in queue if late(q)]

def review_check(src,latest,results,now):
    link=(latest or {}).get('html_url') or 'https://github.com/bigospeedrun/site/actions/workflows/refresh-data.yml'
    try:
        names={s['name']:s.get('conclusion') for s in src.run_steps(latest)} if latest else {}
    except Exception as error:
        results['review-wait']=(False,'cannot read the refresh run steps: '+type(error).__name__,None,link);return
    step=next((name for name in REVIEW_STEPS if name in names),None)
    if not step:return  # Runs before 2026-10-17 have no such step.
    try:
        holds,queue,*rest=src.review_state()
        queue=late_claims(queue,now)
        platypii=rest[0] if rest else {}
        intake=rest[1] if len(rest)>1 else {}
        gone=rest[2] if len(rest)>2 else []
        waits=[f"hold {safe_text(h.get('board'),30)} {safe_text(h.get('id'),60)} score {safe_text(h.get('score'),40)}" for h in holds[:10]]
        waits+=[f"CrocSwap #{safe_text(q.get('pr'),10)}: {safe_text(q.get('reason'),160)}" for q in queue[:10]]
        if (platypii or {}).get('status')=='held':waits.append('platypii Lean note held: '+safe_text(platypii.get('reason'),200))
        if (intake or {}).get('pulls_incomplete'):waits.append('CrocSwap PR list incomplete: '+safe_text(intake.get('pulls_incomplete'),200))
        # First, so that a long list of other waits does not cut it off.
        if gone:waits.insert(0,f'{len(gone)} Lean Verified row(s) whose source is gone from GitHub (keep, move or hold): '+', '.join(
            f"{safe_text(key,30)} ({safe_text(sub.get('problem'),30)}, {safe_text(str(sub.get('repo_url')).removeprefix('https://github.com/'),80)})" for key,sub in gone[:5]))
        problem=((f'{len(holds)} hold(s), {len(queue)} claim(s) wait (over 4 h, or a new head after a decision): '+'; '.join(waits)) if waits else
                 'review step failed with no wait listed (read the run log)' if names[step]=='failure' else None)
    except Exception as error:
        problem='cannot read data/review-holds.json, data/claim-review.json or data/direct-submissions.json: '+type(error).__name__
    if not problem:
        results['review-wait']=(True,None,parse(latest.get('created_at')),link);return
    results['review-wait']=(False,safe_text(problem,900)+' (decide in data/review-decisions.json'+('; a new address: data/moved-repos.json' if 'source is gone' in problem else '')+')',None,link)

def check(src,now,to_time=systemd_time):
    """Return {item: (ok, problem, last_good, link)}."""
    results={}
    last=src.last_ok()
    def marker(item,keys,logname,hours,link):
        good=max((parse(last[k]) for k in keys if last.get(k)),default=None) or (src.log_ok_time(logname) if logname else None)
        fresh=bool(good and now-good<hours*H)
        results[item]=(fresh,None if fresh else f'no passed run in the last {hours} h',good,link)
    # 'push' is the last step of the set -e cycle block, so its pass means a full
    # cycle; blocks pasted before 7a77095 record 'push' but not 'cycle'.
    marker('watch-cycle',('cycle','push'),None,4,'~/nil/bigospeedrun-data/.git/cycle-alert.log and .git/*.log')
    marker('discord-intake',('discord-intake',),'discord-watch.log',4,'~/nil/bigospeedrun-data/.git/discord-watch.log')
    marker('problem-selection',('problem-selection',),'problem-selection.log',4,'~/nil/bigospeedrun-data/.git/problem-selection.log')
    waiting=sorted(src.pending_candidates())
    old=bool(waiting) and now-waiting[0]>=6*H
    results['candidate-review']=(not old,f'{len(waiting)} cycle file(s) of candidates wait for the review session; the oldest since {waiting[0].isoformat(timespec="minutes")}' if old else None,
                                 None if old else now,'~/nil/bigospeedrun-data/.git/watch-candidates-pending/ (WATCH_RUNBOOK.md, "Quiet cycle")')
    try:
        runs=src.refresh_runs()
        done=[r for r in runs if r.get('status')=='completed']
        steps={}
        def run_steps(run):
            if id(run) not in steps:steps[id(run)]=src.run_steps(run)
            return steps[id(run)]
        def failed_steps(run):return [s['name'] for s in run_steps(run) if s.get('conclusion')=='failure']
        # A run that failed only in the prove2.me or lead review steps is a refresh success;
        # prove2me-import and review-wait report those.
        def succeeded(run,index):
            if run.get('conclusion')=='success':return True
            failed=set(failed_steps(run)) if run.get('conclusion')=='failure' and index<6 else set()
            return bool(failed&(PROVE2ME_FAIL_STEPS|REVIEW_STEPS)) and failed<=PROVE2ME_STEPS|SOFT_STEPS|REVIEW_STEPS
        wins=[r for i,r in enumerate(done) if succeeded(r,i)]
        good=parse(wins[0]['created_at']) if wins else None
        latest=done[0] if done else None
        if not latest:results['site-refresh']=(False,'no completed refresh run',good,'https://github.com/bigospeedrun/site/actions/workflows/refresh-data.yml')
        elif not succeeded(latest,0):results['site-refresh']=(False,f"latest run {latest.get('conclusion')}",good,latest.get('html_url'))
        elif not good or now-good>=2*H:results['site-refresh']=(False,'no successful run in the last 2 h',good,latest.get('html_url'))
        else:results['site-refresh']=(True,None,good,latest.get('html_url'))
    except Exception as error:
        latest=None;done=None
        results['site-refresh']=(False,'cannot read GitHub runs: '+type(error).__name__,None,'https://github.com/bigospeedrun/site/actions/workflows/refresh-data.yml')
    if done:
        try:direct_check(src,now,done,run_steps,results)
        except Exception as error:
            results['direct-import']=(False,'cannot read the direct step of the refresh runs: '+type(error).__name__,None,DIRECT_LINK)
        post_plan_check(done,run_steps,results)
    record_posts_check(src,now,results)
    held_check(src,now,results)
    post_note_check(src,now,results)
    trust_check(src,now,results)
    prove2me_check(src,latest,results)
    review_check(src,latest,results,now)
    parity_check(src,now,results)
    method_check(src,now,results)
    chat_facts_check(src,now,results)
    cert_check(src,now,results)
    if src.unit_installed('bigospeedrun-race-channels.timer'):
        good=src.race_channels_last_ok();fresh=bool(good and now-good<2*H)
        results['race-channels']=(fresh,None if fresh else 'no passed race channel run in the last 2 h',good,
                                  'journalctl --user -u bigospeedrun-race-channels.service')
    if src.unit_installed('bigospeedrun-race-leader.timer'):
        state=src.race_leader_state();good=parse(state.get('last_ok'));problem=state.get('problem')
        if not good or now-good>=2*H:problem='no passed run of the Discord role Race leader in the last 2 h'
        results['race-leader']=(problem is None,problem and safe_text(problem,300),good,
                                'journalctl --user -u bigospeedrun-race-leader.service; WATCH_RUNBOOK.md (Race leader role)')
    issue_check(src,now,results)
    reply_check(src,now,results)
    flood_check(src,now,results)
    agent_check(src,now,results)
    try:
        found=sorted(set(src.resource_warnings(now)))
        results['verifier-resource']=(not found,SET_SEP.join(found) or None,None if found else now,RESOURCE_LINK)
    except Exception as error:
        results['verifier-resource']=(False,'cannot read verifier receipts: '+type(error).__name__,None,RESOURCE_LINK)
    scan_timer_check(src,now,results,to_time,'verifier-submissions','bigospeedrun-submissions')
    if src.unit_installed('bigospeedrun-chain-scan.timer'):scan_timer_check(src,now,results,to_time,'verifier-chain-scan','bigospeedrun-chain-scan')
    try:
        stalled=src.stalled_sources()
        results['watch-sources']=(not stalled,f"{len(stalled)} watched repo(s) not checked for over 2 cycles: {', '.join(stalled[:5])}" if stalled else None,
                                  None if stalled else now,'~/nil/bigospeedrun-data/pivot-watch.json (errors)')
    except Exception as error:
        results['watch-sources']=(False,'cannot read pivot-watch.json: '+type(error).__name__,None,'~/nil/bigospeedrun-data/pivot-watch.json')
    try:
        found=sorted({safe_text(e,300) for e in src.watch_errors()})
        results['watch-errors']=(not found,SET_SEP.join(found) or None,None if found else now,WATCH_ERRORS_LINK)
    except Exception as error:
        results['watch-errors']=(False,'cannot read pivot-watch.json or the watchlists: '+type(error).__name__,None,WATCH_ERRORS_LINK)
    if src.unit_installed('bigospeedrun-prove2me.timer'):
        good=src.digest_last_ok('prove2me');fresh=bool(good and now-good<2*H)
        results['prove2me-digest']=(fresh,None if fresh else 'no successful #prove2me read in the last 2 h',good,
                                    'journalctl --user -u bigospeedrun-prove2me.service')
    if src.unit_installed('bigospeedrun-comment-watch.timer'):
        good=src.digest_last_ok('comment-watch')
        fresh=bool(good and now-good<COMMENT_PASS)
        results['comment-watch']=(fresh,None if fresh else 'no successful GitHub comment read in the last 30 min',good,COMMENT_LINK)
        try:
            waiting=[f"{t['repo']}#{int(t['number'])} comment by {safe_text(t['author'],40)} has no reply {safe_text(t['url'],110)}"
                     for t in src.comment_tracked().values() if not t.get('replied') and not t.get('capped') and now-parse(t['at'])>=COMMENT_REPLY]
            results['comment-reply']=(not waiting,SET_SEP.join(sorted(waiting)) or None,None if waiting else now,COMMENT_LINK)
        except Exception as error:
            results['comment-reply']=(False,'cannot read comment-watch.local.json: '+type(error).__name__,None,COMMENT_LINK)
    if src.unit_installed('bigospeedrun-discord-ack.timer'):
        good=src.digest_last_ok('discord-ack');waiting=[m for m,first in src.ack_pending().items() if now-parse(first)>=ACK_LIMIT]
        if not good or now-good>=ACK_LIMIT:problem='the #submit-a-result acknowledger has not run ok for 15 min'
        elif waiting:problem=f'{len(waiting)} message(s) in #submit-a-result waited 15 min for the eyes reaction (ids {", ".join(sorted(waiting,key=int)[:5])})'
        else:problem=None
        results['discord-ack']=(problem is None,problem,good,'journalctl --user -u bigospeedrun-discord-ack.service')
    if src.unit_installed('bigospeedrun-discord-signals.timer'):
        good=src.digest_last_ok('discord-signals');fresh=bool(good and now-good<ACK_LIMIT)
        results['discord-signals']=(fresh,None if fresh else 'the Discord signals reader has not passed for 15 min',good,
                                    'journalctl --user -u bigospeedrun-discord-signals.service')
    if src.unit_installed('bigospeedrun-pwn-watch.timer'):
        good=src.digest_last_ok('pwn-watch');fresh=bool(good and now-good<3*H)
        results['pwn-watch']=(fresh,None if fresh else 'no successful pwn.watch poll in the last 3 h',good,
                              'journalctl --user -u bigospeedrun-pwn-watch.service')
    if src.unit_installed('bigospeedrun-tmp-prune.timer'):
        good=src.digest_last_ok('tmp-prune');fresh=bool(good and now-good<50*H)
        results['tmp-prune']=(fresh,None if fresh else 'no successful prune of the BOS trees in /tmp in the last 50 h',good,
                              'journalctl --user -u bigospeedrun-tmp-prune.service')
    if src.unit_installed('bigospeedrun-outside-repos.timer'):
        good=src.digest_last_ok('outside-repos');fresh=bool(good and now-good<6*H)
        results['outside-repos']=(fresh,None if fresh else 'no successful read of the outside proof repositories in the last 6 h',good,
                                  'journalctl --user -u bigospeedrun-outside-repos.service')
    if src.unit_installed('bigospeedrun-evidence-bundles.timer'):
        good=src.digest_last_ok('evidence-bundles');fresh=bool(good and now-good<50*H);link='journalctl --user -u bigospeedrun-evidence-bundles.service'
        results['evidence-bundles']=(fresh,None if fresh else 'no successful copy run of the sources of verified rows in the last 50 h',good,link)
        found=[safe_text(x,300) for x in src.evidence_problems()]
        results['evidence-source']=(not found,SET_SEP.join(found) or None,None if found else now,link)
    try:
        runs=src.cron_runs(GAP_REVIEW_JOB)
        ok=[r for r in runs if r.get('status')=='completed' and not r.get('errorReason')]
        good=max((datetime.fromtimestamp(r['startedAt']/1000,timezone.utc) for r in ok),default=None)
        newest=max(runs,key=lambda r:r.get('startedAt',0),default=None)
        link=f"Isomux Automations > BOS chatbot gap review (cronjob {GAP_REVIEW_JOB})"
        if newest and newest.get('errorReason'):results['chatbot-gap-review']=(False,'latest run failed',good,link)
        elif not good or now-good>=26*H:results['chatbot-gap-review']=(False,'no completed run in the last 26 h',good,link)
        else:results['chatbot-gap-review']=(True,None,good,link)
    except Exception as error:
        results['chatbot-gap-review']=(False,'cannot read cronjob runs: '+type(error).__name__,None,f'~/.isomux/cronjobs/{GAP_REVIEW_JOB}/runs.json')
    memory=src.vps_memory();board=src.board_memory();data=None
    try:
        data=src.vps_health()
        # An auto-deploy leaves a container 'created' or 'starting' for up to 2 minutes (09:37Z 2026-10-24, a false
        # alarm): the site waits for a healthy egress, and each container has a 30 s health interval. Read again every
        # 30 s, at most 4 times (the --wait-timeout of auto-deploy.sh, after which the deploy rolls back), and judge the last read.
        for _ in range(VPS_SETTLE_READS):
            if not vps_settling(data):break
            src.pause(VPS_SETTLE_SECONDS)
            data=src.vps_health()
    except Exception as error:
        # One failed read keeps the last verdict; the second in a row alerts.
        memory['read_failures']=memory.get('read_failures',0)+1
        unread=f"cannot read the VPS status ({memory['read_failures']} reads in a row): "+type(error).__name__
        if memory['read_failures']>=2:results['vps-deploy']=(False,unread,None,VPS_LINK)
        else:results['vps-deploy']=(memory.get('last_ok',True),memory.get('last_problem'),None,VPS_LINK)
        if BOARD_DEPLOY_CHECK:
            if memory['read_failures']>=2:results['vps-board']=(False,unread,None,BOARD_LINK)
            else:results['vps-board']=(board.get('last_ok',True),board.get('last_problem'),None,BOARD_LINK)
    else:
        memory['read_failures']=0
        ok,problem=vps_deploy(data,now,memory)
        memory['last_ok']=ok;memory['last_problem']=problem
        results['vps-deploy']=(ok,problem,now if ok else None,VPS_LINK)
        if BOARD_DEPLOY_CHECK and isinstance(data.get('board'),dict):
            ok,problem=vps_deploy(data['board'],now,board.setdefault('deploy',{}))
            board['last_ok']=ok;board['last_problem']=problem
            results['vps-board']=(ok,problem,now if ok else None,BOARD_LINK)
        elif BOARD_DEPLOY_CHECK:
            results['vps-board']=(False,'the VPS health read has no board section',None,BOARD_LINK)
    src.remember_vps(memory)
    board_checks(src,now,board,results)
    src.remember_board(board)
    return results

def board_checks(src,now,board,results):
    """board-https, board-cert and board-backup: each arms itself on its first success."""
    try:code=src.board_https()
    except Exception as error:code=type(error).__name__
    if code==200:
        board['https_armed']=True;board['https_failures']=0
        results['board-https']=(True,None,now,BOARD_FEED)
    elif board.get('https_armed'):
        board['https_failures']=board.get('https_failures',0)+1
        bad=board['https_failures']>=2
        results['board-https']=(not bad,f"the board feed answered {code} on {board['https_failures']} runs in a row" if bad else None,None,BOARD_FEED)
    link='TLS handshake to the VPS with SNI '+BOARD_HOST+'; journalctl -u wg-caddy on the VPS'
    try:days=src.board_cert_days()
    except Exception as error:days=None;failure=error;why=str(error) if isinstance(error,ProbeFailed) else type(error).__name__
    if days is not None:
        board['cert_armed']=True;board['cert_failures']=0
        results['board-cert']=(days>=21,None if days>=21 else f'the origin certificate expires in {days:.0f} days',now if days>=21 else None,link)
    elif board.get('cert_armed'):
        board['cert_failures']=board.get('cert_failures',0)+1
        bad=board['cert_failures']>=2
        if bad:
            try:controls=src.board_egress_controls()
            except Exception:controls={}
        results['board-cert']=(not bad,f"the origin TLS handshake failed on {board['cert_failures']} runs in a row: {cert_failure_text(why,controls,failure)}" if bad else None,None,link)
    link='python3 -I ~/nil/vps-ops/vps-backup/vpsbackup.py fresh bigospeedrun-board; journalctl --user -u vps-backup@bigospeedrun-board; grep ACK ~/nil/vps-ops/vps-backup/store/bigospeedrun-board.log'
    try:fresh=src.board_backup()
    except Exception as error:fresh=(None,'cannot run vpsbackup.py: '+type(error).__name__)
    if fresh is None:
        if board.get('backup_armed'):results['board-backup']=(False,'no backup store for bigospeedrun-board on auntie',None,link)
    else:
        code,text=fresh
        if code==0:board['backup_armed']=True;board['desktop_ok_at']=now.isoformat();board.pop('desktop_unreachable_since',None)
        if code==0 or board.get('backup_armed'):
            problems=[] if code==0 else [backup_problem(code,text,board,now)]
            problems=[p for p in problems if p]
            try:ack=newest_ack(src.board_ack_log())
            except Exception as error:ack=None;problems.append('cannot read the board pull log: '+type(error).__name__)
            if ack and ack[0]=='FAIL':
                problems.append(f'the newest pull was not acknowledged (ACK FAIL at {pt(ack[1])}): the VPS wrote no pull marker')
            results['board-backup']=(not problems,'; '.join(problems)[:300] or None,None if problems else now,link)

def why(error):
    """An exception type, plus the HTTP status of a refused call ('HTTPError 401'). Never the response text."""
    name=type(error).__name__
    return f'{name} {error.code}' if isinstance(error,urllib.error.HTTPError) else name

def webhook_send(root,event='deadman',config_name=CONFIG):
    # Isomux passes only the rule's args to the agent (payload.text here), in a
    # message capped at 4000 characters; keep payload text well below that.
    config_path=root/config_name
    def send(payload):
        if not config_path.exists():raise RuntimeError('dead-man webhook not configured')
        config=json.loads(config_path.read_text())
        secret=Path(config['secret_file']).read_text().strip().encode()
        body=json.dumps(payload).encode()
        signature='sha256='+hmac.new(secret,body,hashlib.sha256).hexdigest()
        request=urllib.request.Request(config['hook_url'],data=body,method='POST',headers={
            'Content-Type':'application/json',config['signature_header']:signature,config['event_header']:event})
        with urllib.request.urlopen(request,timeout=30) as response:
            if response.status>=300:raise RuntimeError(f'webhook HTTP {response.status}')
    return send

def digest_send(root):
    """The sender of a digest (GitHub comments, Discord signals and intake): to BOS Ops, who passes on to the lead what
    needs a decision (Lead, 2027-01-02). The lead gets what Ops could not get. Our own alerts do not go this way."""
    ops=webhook_send(root,'digest',OPS_CONFIG);lead=webhook_send(root,'digest')
    def send(payload):
        try:return ops(payload)
        except Exception as error:lead(dict(payload,text=payload['text']+f'\n\n(For BOS Ops; their webhook failed: {why(error)}.)'))
    return send

def route(lead,ops):
    """One sender for all items: OPS_ITEMS to BOS Ops, the rest to the lead. The lead also gets what Ops could not get."""
    def send(payload):
        if payload['item'] in OPS_ITEMS:
            try:return ops(payload)
            except Exception as error:payload=dict(payload,text=payload['text']+f' (For BOS Ops; their webhook failed: {why(error)}.)')
        lead(payload)
    return send

def undelivered(entry,item,problem,now):
    """Remember a problem the lead was not told about: the time of the first failed send, and its text."""
    old=entry.get('missed') or {}
    if item in SET_ITEMS and old:
        known=old['problem'].split(SET_SEP);problem=SET_SEP.join(known+[x for x in problem.split(SET_SEP) if x not in known])
    while len(problem)>1500 and SET_SEP in problem:problem=problem.rsplit(SET_SEP,1)[0]  # whole strings only: they are compared later
    entry['missed']=dict(at=old.get('at') or now.isoformat(timespec='seconds'),problem=problem[:1500])

def missed_text(missed,gone=None):
    """What a late message says about an alert that was not delivered. gone: the part that is over (SET_ITEMS)."""
    problem='; '.join(gone) if gone else missed['problem'].replace(SET_SEP,'; ')
    return f"an alert from {pt(parse(missed['at']))} was not delivered then: {problem}"

def run(src,send,root=None,now=None):
    root=root or ROOT;now=now or datetime.now(timezone.utc)
    state_path=root/STATE
    state=json.loads(state_path.read_text()) if state_path.exists() else {}
    report={}
    for item,(ok,problem,good,link) in check(src,now).items():
        entry=state.get(item,{})
        if good:entry['last_good']=good.isoformat(timespec='seconds')
        good_pt=pt(parse(entry.get('last_good')))
        new=[]
        if item in SET_ITEMS and not ok:
            new=[x for x in problem.split(SET_SEP) if x not in entry.get('strings',[])]
        if ok and entry.get('alerted'):
            payload=dict(kind='bos-deadman',event='recovered',item=item,text=f'Dead-man check: {item} recovered (last good {good_pt}).')
        elif item in SET_ITEMS and not ok:
            payload=None if not new else dict(kind='bos-deadman',event='alert',item=item,problem='; '.join(new),last_good=good_pt,link=link,
                         text=f'Dead-man check: {item}: {len(new)} new: '+'; '.join(new[:5])+(f' (and {len(new)-5} more)' if len(new)>5 else '')+f'. See: {link}.')
        elif not ok and (not entry.get('alerted') or (item in REALERT_ON_CHANGE and alert_key(item,entry.get('problem'))!=alert_key(item,problem))):
            payload=dict(kind='bos-deadman',event='alert',item=item,problem=problem,last_good=good_pt,link=link,
                         text=f'Dead-man check: {item} is failing or stale: {problem}. Last good: {good_pt}. See: {link}.')
        else:
            payload=None
        # An alert that was never delivered: say it now, also when its problem is over (2026-12-23).
        missed=entry.get('missed')
        if missed and payload and payload['event']=='alert':
            gone=[x for x in missed['problem'].split(SET_SEP) if x not in problem.split(SET_SEP)] if item in SET_ITEMS else []
            if gone:payload['text']+=' Also, '+missed_text(missed,gone)+'.'
        elif missed and payload:payload['text']+=' Before that, '+missed_text(missed)+'.'
        elif missed:
            payload=dict(kind='bos-deadman',event='late',item=item,
                         text=f"Dead-man check: {item}: {missed_text(missed)}. That problem is no longer reported. See: {link}.")
        elif not payload:entry.pop('local_only',None)  # nothing waits: the next undelivered alert is written to the local file again
        status='ok' if ok else 'failing'
        if payload:
            try:
                send(payload);entry.pop('local_only',None);entry.pop('missed',None)
                if payload['event']!='late':
                    entry['alerted']=not ok
                    if ok:entry.pop('problem',None);entry.pop('strings',None)
                    else:entry['problem']=problem
                if item in SET_ITEMS and not ok:entry['strings']=sorted(set(entry.get('strings',[]))|set(new))
                status+=', '+payload['event']+' sent'
            except Exception as error:
                # Lead unreachable: keep the item unsent and leave a local trace once per episode.
                if payload['event']=='alert':undelivered(entry,item,SET_SEP.join(new) if new else problem,now)
                if entry.get('local_only')!=payload['event']:
                    with (root/ALERTS).open('a') as f:f.write(now.isoformat(timespec='seconds')+' '+payload['text']+'\n')
                    entry['local_only']=payload['event']
                status+=', '+payload['event']+' not delivered ('+type(error).__name__+'), written to '+ALERTS
        state[item]=entry;report[item]=status
    tmp=state_path.with_name(state_path.name+'.tmp');tmp.write_text(json.dumps(state,indent=2)+'\n');tmp.replace(state_path)
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--dry-run',action='store_true',help='check only: print item status, send and write nothing')
    args=parser.parse_args()
    src=Sources(ROOT,persist=not args.dry_run);now=datetime.now(timezone.utc)
    if args.dry_run:
        for item,(ok,problem,good,link) in check(src,now).items():
            print(f"{item}: {'ok' if ok else 'FAILING: '+problem}; last good {pt(good)}")
        return
    try:report=run(src,route(webhook_send(ROOT),webhook_send(ROOT,config_name=OPS_CONFIG)),now=now)
    except Exception as error:
        # The check itself must not fail silently: leave a local trace, fail the unit.
        # The watch cycle also alerts when .git/deadman-state.json goes stale.
        with (ROOT/ALERTS).open('a') as f:f.write(now.isoformat(timespec='seconds')+' Dead-man check crashed: '+type(error).__name__+'\n')
        print('Dead-man check crashed: '+type(error).__name__)
        raise SystemExit(1)
    for item,status in report.items():print(f'{item}: {status}')

if __name__=='__main__':main()
