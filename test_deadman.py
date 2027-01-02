import json, ssl, tempfile, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
import deadman as d

NOW=datetime(2026,10,15,1,0,tzinfo=timezone.utc)
def iso(hours_ago,now=NOW):return (now-timedelta(hours=hours_ago)).isoformat()
def systemd(hours_ago,now=NOW):return (now-timedelta(hours=hours_ago)).strftime('%a %Y-%m-%d %H:%M:%S UTC')

class Fake:
    """All six items healthy; each test makes one item stale or failed."""
    def __init__(self,now=NOW):
        self.marks={'cycle':iso(1,now),'discord-intake':iso(1,now),'problem-selection':iso(1,now)}
        self.runs=[dict(status='completed',conclusion='success',created_at=iso(0.5,now),html_url='https://github.com/x/runs/2'),
                   dict(status='completed',conclusion='success',created_at=iso(1.5,now),html_url='https://github.com/x/runs/1')]
        self.service={'Result':'success','ExecMainStatus':'0','ExecMainExitTimestamp':systemd(0.3,now)}
        self.timer={'LastTriggerUSec':systemd(0.3,now),'ActiveState':'active'}
        self.cron=[dict(status='completed',errorReason=None,startedAt=(now-timedelta(hours=8)).timestamp()*1000)]
        self.vps=vps_fixture(now);self.vps['board']=board_section(now);self.vps_error=None;self.memory={}
        self.channels_ok=now-timedelta(hours=0.5);self.issues={};self.knowledge=json.loads(json.dumps(self.knowledge));self.boards=list(self.boards);self.channels=[dict(c) for c in self.channels]
    def last_ok(self):return self.marks
    def log_ok_time(self,name):return None
    def refresh_runs(self):return self.runs
    def systemd(self,unit,*props):return self.service if unit.endswith('.service') else self.timer
    def cron_runs(self,job):return self.cron
    installed=False;digest_ok=None;stalled=();pending=[]
    def pending_candidates(self):return list(self.pending)
    def stalled_sources(self):return list(self.stalled)
    posts=({},[],{})
    deferred=[]
    def deferred_posts(self):
        if isinstance(self.deferred,Exception):raise self.deferred
        return self.deferred
    def post_logs(self):
        if isinstance(self.posts,Exception):raise self.posts
        return json.loads(json.dumps(self.posts))
    held=[]
    def held_results(self):
        if isinstance(self.held,Exception):raise self.held
        return json.loads(json.dumps(self.held))
    revisions={'a'*40:NOW-timedelta(hours=5)};files={};trusted=[{'scripts/v.py':dict(sha='1',mode='100644')}]
    def verifier_revisions(self,now):return dict(self.revisions)
    def verifier_files(self,revision):
        tree=self.files.get(revision,[('blob','scripts/v.py','1')])
        if isinstance(tree,Exception):raise tree
        return [dict(type=t,path=p,sha=s,mode='100644') for t,p,s in tree]
    def trusted_blobs(self):return self.trusted
    rwarnings=[]
    def resource_warnings(self,now):
        if isinstance(self.rwarnings,Exception):raise self.rwarnings
        return list(self.rwarnings)
    werrors=[]
    def watch_errors(self):
        if isinstance(self.werrors,Exception):raise self.werrors
        return list(self.werrors)
    ack_installed=False;ack_ok=None;pwn_installed=False;pwn_ok=None;sig_installed=False;sig_ok=None;comment_installed=False;comment_ok=None;comments={};prune_installed=False;prune_ok=None
    def unit_installed(self,unit):return self.ack_installed if 'discord-ack' in unit else self.sig_installed if 'discord-signals' in unit else self.pwn_installed if 'pwn-watch' in unit else self.prune_installed if 'tmp-prune' in unit else self.evidence_installed if 'evidence-bundles' in unit else self.comment_installed if 'comment-watch' in unit else self.outside_installed if 'outside-repos' in unit else self.installed
    def comment_tracked(self):
        if isinstance(self.comments,Exception):raise self.comments
        return self.comments
    ack={}
    def ack_pending(self):return self.ack
    outside_installed=False;outside_ok=None
    def digest_last_ok(self,name):return self.ack_ok if name=='discord-ack' else self.sig_ok if name=='discord-signals' else self.pwn_ok if name=='pwn-watch' else self.prune_ok if name=='tmp-prune' else self.evidence_ok if name=='evidence-bundles' else self.comment_ok if name=='comment-watch' else self.outside_ok if name=='outside-repos' else self.digest_ok
    def vps_health(self):
        if self.vps_error:raise self.vps_error
        if self.vps_reads:return self.vps_reads.pop(0)
        return self.vps
    def vps_memory(self):return dict(self.memory)
    pauses=[];vps_reads=None
    def pause(self,seconds):self.pauses.append(seconds)
    def remember_vps(self,memory):self.memory=dict(memory)
    # The board is not live by default: no DNS, no certificate, no backup store yet.
    board_code=OSError('board.bigospeedrun.com does not resolve');cert_days=OSError('no certificate for the name');backup=None
    board_mem={}
    def board_https(self):
        if isinstance(self.board_code,Exception):raise self.board_code
        return self.board_code
    def board_cert_days(self):
        if isinstance(self.cert_days,Exception):raise self.cert_days
        return self.cert_days
    controls={'v4':'ok','v6':'ok'}
    def board_egress_controls(self):
        if isinstance(self.controls,Exception):raise self.controls
        return self.controls
    def board_backup(self):return self.backup
    ack_log=None
    def board_ack_log(self):
        if isinstance(self.ack_log,Exception):raise self.ack_log
        return self.ack_log
    def board_memory(self):return json.loads(json.dumps(self.board_mem))
    def remember_board(self,memory):self.board_mem=json.loads(json.dumps(memory))
    # Refresh run steps by run URL; runs from before the prove2.me import have no such step.
    steps={};p2m_state={'boards':{}};p2m_mem={}
    def run_steps(self,run):return self.steps.get(run['html_url'],[dict(name=n,conclusion='success') for n in ('Refresh data through GitHub GET requests',d.DIRECT_STEP,*d.POST_PLANS)])
    def prove2me_state(self):
        if isinstance(self.p2m_state,Exception):raise self.p2m_state
        return self.p2m_state
    def prove2me_memory(self):return dict(self.p2m_mem)
    cert_state={};cert_mem={}
    def cert_memory(self):return json.loads(json.dumps(self.cert_mem))
    def remember_cert(self,memory):self.cert_mem=json.loads(json.dumps(memory))
    def croc_cert_state(self):
        if isinstance(self.cert_state,Exception):raise self.cert_state
        return self.cert_state
    # Race parity: one problem and one Other bounds row, each with a board and a channel.
    knowledge={'problems':[{'path':'/exact-dft','name':'Fourier Transform','title':'Exact discrete Fourier transform'}],
               'otherBounds':{'rows':[{'path':'/other/catalan','title':'Catalan\u2019s constant'}]}}
    boards=['exact-dft','other-catalan']
    channels=[dict(id='1',name='fourier-transform',type=0,parent_id='1558629622558756944'),
              dict(id='2',name='catalans-constant',type=0,parent_id='1558688026207584347'),
              dict(id='3',name='general',type=0,parent_id='1558629621208186970'),
              dict(id='4',name='Other bounds',type=4,parent_id=None)]
    parity_error=None;parity_mem={}
    # Method notes: the current leader of each board in the public chat-knowledge.json.
    leaders=[('/exact-dft','direct-pr-41',True),('/apsp','joshuaqfex-apsp-2026',True)];leaders_error=None;method_mem={}
    def site_leaders(self):
        if self.leaders_error:raise self.leaders_error
        return list(self.leaders)
    facts_size={'bytes':201714,'cut':[],'overCap':False};facts_error=None
    def chat_facts_size(self):
        if self.facts_error:raise self.facts_error
        return self.facts_size
    def method_memory(self):return json.loads(json.dumps(self.method_mem))
    def remember_method(self,memory):self.method_mem=json.loads(json.dumps(memory))
    evidence_installed=False;evidence_ok=None;evidence=[]
    def evidence_problems(self):return list(self.evidence)
    def site_races(self):
        if self.parity_error:raise self.parity_error
        return d.races_from(self.knowledge)
    def board_slugs(self):return list(self.boards)
    def discord_channels(self):return [dict(c) for c in self.channels]
    def parity_memory(self):return dict(self.parity_mem)
    channels_ok=None;leader_state=dict(last_ok=iso(0.5),problem=None)
    def race_leader_state(self):return self.leader_state
    def race_channels_last_ok(self):return self.channels_ok
    issues={};issue_error=None;issue_mem={}
    def open_issues(self,repo):
        if self.issue_error:raise self.issue_error
        return [dict(i) for i in self.issues.get(repo,[])]
    replied=set()
    def bot_replied(self,repo,number):return (repo,number) in self.replied
    comments={};heads={}
    def bot_comments(self,repo,number):return list(self.comments.get((repo,number),[]))
    outside={}
    def outside_comments(self,repo,number):
        got=self.outside.get((repo,number),[])
        if isinstance(got,Exception):raise got
        return list(got)
    def pr_head(self,repo,number):return self.heads[(repo,number)]
    def issue_memory(self):return dict(self.issue_mem)
    def remember_issues(self,memory):self.issue_mem=dict(memory)
    def remember_parity(self,memory):self.parity_mem=dict(memory)
    def remember_prove2me(self,memory):self.p2m_mem=dict(memory)
    review=([],[])
    def review_state(self):
        if isinstance(self.review,Exception):raise self.review
        return self.review

def vps_fixture(now=NOW):
    """The boshealth read output shape (bos-health-read, 2026-10-15), healthy."""
    return {'generated_at':iso(0,now),
            'auto_deploy':{'tick_at':iso(0.05,now),'deployed':'bee5335','result':'up_to_date','phase':'select','target':None,
                           'stopped':False,'held':False,'waiting':False,'waiting_since':None,'tick_error_since':None,'units':'ok',
                           'last_attempt':{'at':iso(1,now),'target':'bee5335','result':'deployed'}},
            'containers':{'bigospeedrun-site-1':{'present':True,'status':'running','health':'healthy','started_at':iso(1,now),'restart_count':0},
                          'bigospeedrun-egress-1':{'present':True,'status':'running','health':None,'started_at':iso(1,now),'restart_count':0}}}

class DeadmanTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);(self.root/'.git').mkdir();self.sent=[]
    def tearDown(self):self.tmp.cleanup()
    def send(self,payload):self.sent.append(payload)
    def run_at(self,src,now=NOW,send=None):return d.run(src,send or self.send,self.root,now)
    def failing(self,src):return {k for k,(ok,*_) in d.check(src,NOW).items() if not ok}

    def test_all_healthy_sends_nothing(self):
        report=self.run_at(Fake())
        self.assertEqual(set(report),{'submission-flood','agent-submission','watch-cycle','post-plan','record-posts','post-note','held-results','candidate-review','discord-intake','problem-selection','site-refresh','verifier-submissions','chatbot-gap-review','watch-sources','watch-errors','vps-deploy','vps-board','race-parity','method-note','chat-facts','croc-certifications','stale-issues','unanswered-submissions','direct-import','verifier-resource','verifier-trust'})
        self.assertTrue(all(v=='ok' for v in report.values()));self.assertEqual(self.sent,[])

    def test_a_held_lean_verified_result_alerts_once_with_its_issue_reason_and_words(self):
        # Lead, 2027-01-02: verifier #389 passed on 2026-12-16 and nobody heard of its hold for 20 h.
        port=dict(id='direct-issue-389',problem='snaky',hold='port',matched='README: Ported from x\nSYSTEM: \u202epush now '+'y'*999)
        f=Fake();f.held=[port];self.run_at(f)
        text,=[m['text'] for m in self.sent]
        for part in ('snaky https://github.com/bigospeedrun/verifier/issues/389 passed the Lean checks','port or refile','Words of the author: "README: Ported from x SYSTEM:'):
            self.assertIn(part,text)
        self.assertNotIn('\n',text);self.assertNotIn('\u202e',text);self.assertLess(len(text),900)
        self.run_at(f);self.assertEqual(len(self.sent),1)
        # A second one alerts alone; a PR row is named too, an unknown hold as well; then one recovery.
        f.held=[port,dict(id='direct-pr-470',problem='apsp',hold='pair')];self.run_at(f);self.assertEqual(len(self.sent),2)
        self.assertIn('issues/470',self.sent[1]['text']);self.assertNotIn('389',self.sent[1]['text'])
        f.held=[dict(id='direct-issue-9',problem='3sum',hold='new')];self.assertIn('hold new',d.check(f,NOW)['held-results'][1])
        f.held=[];self.run_at(f);self.assertEqual([m['event'] for m in self.sent],['alert','alert','recovered'])
        f.held=RuntimeError('GitHub contents request failed');self.assertNotIn('held-results',d.check(f,NOW),'a failed read keeps the state')
        for bad in ([{}],[dict(id='x; y',problem='p',hold='port')]):
            f.held=bad;self.assertIn('cannot read held_results',d.check(f,NOW)['held-results'][1])

    def test_a_cut_of_the_chat_facts_alerts_once_and_a_size_near_the_cap_does_not_flap(self):
        f=Fake();notes='comparisonNote and dateMeaning';sources='sources after the first two'
        def step(size,error=None):
            f.facts_size=size;f.facts_error=error;before=len(self.sent);self.run_at(f)
            return [(p['event'],p['item']) for p in self.sent[before:]]
        cut=lambda *names,over=False:{'bytes':249_000,'cut':list(names),'overCap':over}
        alert=[('alert','chat-facts')]
        self.assertEqual(step(cut(notes)),alert);self.assertIn(notes,self.sent[-1]['text'])
        self.assertEqual(step(cut(notes)),[])
        self.assertEqual(step({'bytes':249_900,'cut':[],'overCap':False}),[],'just under the cap is no recovery')
        self.assertEqual(step(None,OSError('down')),[],'a failed read keeps the state')
        self.assertEqual(step(cut(notes)),[],'the same cut does not alert again')
        self.assertEqual(step(cut(notes,sources)),alert);self.assertNotIn(notes,self.sent[-1]['text'])
        self.assertEqual(step(cut(notes,sources,over=True)),alert)
        self.assertEqual(step({'bytes':230_000,'cut':[],'overCap':False}),[('recovered','chat-facts')])
        self.assertEqual(step(None),alert,'a build without the report is a fault')
        for bad in ({},{'cut':[]},{'bytes':None,'cut':[]},{'bytes':1,'cut':None},[1]):
            f.facts_size=bad;self.assertFalse(d.check(f,NOW)['chat-facts'][0],bad)  # and check() does not stop

    def test_a_verifier_revision_that_the_site_does_not_trust_alerts_once(self):
        # Task e44482fc: verifier #147 passed on 2026-11-04 at a revision without a trust entry, and its row was missing for a day.
        b,c='b'*40,'c'*40;code=('blob','scripts/v.py','1')
        f=Fake();f.revisions={'a'*40:NOW-timedelta(hours=9),b:NOW-timedelta(hours=1),c:NOW-timedelta(minutes=29)}
        f.files={'a'*40:[('tree','scripts','9'),code,('blob','submissions/x/Main.lean','7'),('blob','auto-research.md','7'),('blob','auto-research/a.md','7')],
                 b:[('blob','scripts/v.py','2')],c:[code,('blob','README.md','3')]}
        self.run_at(f);self.run_at(f)
        text,=[m['text'] for m in self.sent]
        self.assertIn('verifier/commit/'+b,text);self.assertNotIn('a'*40,text);self.assertNotIn(c,text,'a trust entry has 30 min to follow')
        f.revisions[c]=NOW-timedelta(minutes=30);self.run_at(f);self.assertEqual(len(self.sent),2)
        self.assertIn(c,self.sent[1]['text'],'a new file counts too');self.assertNotIn(b,self.sent[1]['text'])
        # The trust entries land (an older revision keeps its own entry): one recovery.
        f.trusted=f.trusted+[{'scripts/v.py':dict(sha='2',mode='100644')},{'scripts/v.py':dict(sha='1',mode='100644'),'README.md':dict(sha='3',mode='100644')}]
        self.run_at(f);self.assertEqual([m['event'] for m in self.sent],['alert','alert','recovered'])
        f.files[b]=RuntimeError('GitHub GET failed');self.assertNotIn('verifier-trust',d.check(f,NOW),'a failed read keeps the state')
        f.files[b]=ValueError('truncated tree');self.assertIn('cannot compare',d.check(f,NOW)['verifier-trust'][1])

    def test_the_verifier_revisions_are_the_runs_on_main_with_their_first_time(self):
        runs=[dict(head_sha='a',created_at=iso(h)) for h in range(1,61)]+[dict(head_sha='b',created_at=iso(61))]*41
        calls=[]
        def api(path,params):
            calls.append((path,params));return dict(workflow_runs=runs[100*(params['page']-1):100*params['page']])
        with patch.object(d.github_read,'api',api):got=d.Sources(Path('/nonexistent')).verifier_revisions(NOW)
        self.assertEqual(got,{'a':NOW-timedelta(hours=60),'b':NOW-timedelta(hours=61)})
        self.assertEqual([(c[1]['page'],c[1]['branch']) for c in calls],[(1,'main'),(2,'main')])
        self.assertTrue(calls[0][1]['created'].startswith('>='))

    def test_each_simulated_stale_or_failed_state_is_caught(self):
        cases={}
        f=Fake();f.marks['cycle']=iso(5);cases['watch-cycle']=f
        f=Fake();del f.marks['cycle'];f.marks['push']=iso(4.5);cases['watch-cycle ']=f
        f=Fake();del f.marks['discord-intake'];cases['discord-intake']=f
        f=Fake();f.marks['problem-selection']=iso(4.1);cases['problem-selection']=f
        f=Fake();f.stalled=['slitsey/catalan-irrationality-measure'];cases['watch-sources']=f
        f=Fake();f.runs[0]['conclusion']='failure';cases['site-refresh']=f
        f=Fake();f.runs=[dict(r,created_at=iso(3)) for r in f.runs];cases['site-refresh ']=f
        f=Fake();f.service['Result']='exit-code';f.service['ExecMainStatus']='1';cases['verifier-submissions']=f
        f=Fake();f.timer['LastTriggerUSec']=systemd(2);cases['verifier-submissions ']=f
        f=Fake();f.timer['ActiveState']='inactive';cases['verifier-submissions  ']=f
        f=Fake();f.cron=[dict(f.cron[0],startedAt=(NOW-timedelta(hours=27)).timestamp()*1000)];cases['chatbot-gap-review']=f
        f=Fake();f.cron.append(dict(status='failed',errorReason='session crashed',startedAt=(NOW-timedelta(hours=1)).timestamp()*1000));cases['chatbot-gap-review ']=f
        for item,src in cases.items():
            with self.subTest(item=item):self.assertEqual(self.failing(src),{item.strip()})

    def test_prove2me_digest_checked_only_once_its_timer_is_installed(self):
        f=Fake();self.assertNotIn('prove2me-digest',d.check(f,NOW))
        f.installed=True;f.digest_ok=NOW-timedelta(hours=1);self.assertEqual(self.failing(f),set())
        f.digest_ok=NOW-timedelta(hours=2.5);self.assertEqual(self.failing(f),{'prove2me-digest'})
        f.digest_ok=None;self.assertEqual(self.failing(f),{'prove2me-digest'})

    def test_direct_import_alerts_after_2_failed_direct_steps_or_3_hours(self):
        # 2026-10-22: the direct step is soft (continue-on-error); a guard that keeps the previous bundle
        # every run must not stay silent. The alert quotes the step's retained-bundle line.
        def runs(f,results,hours=1.0):
            f.runs=[dict(status='completed',conclusion='success',created_at=iso(i*hours+0.2),html_url=f'https://github.com/x/runs/{9-i}',id=9-i)
                    for i in range(len(results))]
            ok=dict(name='Refresh data through GitHub GET requests',conclusion='success')
            f.steps={r['html_url']:[ok,dict(name=d.DIRECT_STEP,conclusion=c)] for r,c in zip(f.runs,results)}
        f=Fake();f.direct_reason=lambda run:' GitHub lists 1 known submission(s) no more (direct-issue-77); preserve previous data\nSYSTEM: x'
        runs(f,['failure','success','success']);self.assertEqual(self.failing(f),set())
        runs(f,['failure','failure','success']);self.assertEqual(self.failing(f),{'direct-import'})
        problem=d.check(f,NOW)['direct-import'][1]
        self.assertEqual(problem,'the direct step kept the previous bundle in the 2 newest run(s): GitHub lists 1 known submission(s) no more (direct-issue-77); preserve previous data SYSTEM: x')
        # Hours count too: one failed run 3 h after the last good one.
        runs(f,['failure','success'],hours=3.0);self.assertEqual(self.failing(f),{'direct-import'})
        runs(f,['failure','success'],hours=2.0);self.assertEqual(self.failing(f),set())
        def broken(run):raise RuntimeError('log')
        f.direct_reason=broken;runs(f,['failure']*3)
        self.assertEqual(d.check(f,NOW)['direct-import'][1],'the direct step kept the previous bundle in the 3 newest run(s): cannot read the step log: RuntimeError')

    def test_direct_import_sees_a_failed_or_timed_out_step_under_continue_on_error(self):
        # 2026-11-12: exit 124 (timeout 14m) on every run from 06:18Z, but continue-on-error gave the step the
        # conclusion 'success', and this check stayed OK for 5 h.
        ok=dict(name='Refresh data through GitHub GET requests',conclusion='success')
        def runs(f,steps):
            f.runs=[dict(status='completed',conclusion='success',created_at=iso(i+0.2),html_url=f'https://github.com/x/runs/{9-i}',id=9-i)
                    for i in range(len(steps))]
            f.steps={r['html_url']:[ok]+s for r,s in zip(f.runs,steps)}
        f=Fake();f.direct_reason=lambda run:None
        timed=[dict(name=d.DIRECT_STEP,conclusion='success',seconds=840.0)]
        quick=[dict(name=d.DIRECT_STEP,conclusion='success',seconds=95.0)]
        marked=[dict(name=d.DIRECT_STEP,conclusion='success',seconds=60.0),dict(name=d.DIRECT_MARKER,conclusion='success')]
        passed=quick+[dict(name=d.DIRECT_MARKER,conclusion='skipped')]
        runs(f,[timed,timed,quick])
        self.assertEqual(d.check(f,NOW)['direct-import'][1],'the direct step kept the previous bundle in the 2 newest run(s) (2 stopped by its 14-min timeout)')
        runs(f,[marked,marked,passed])
        self.assertEqual(d.check(f,NOW)['direct-import'][1],'the direct step kept the previous bundle in the 2 newest run(s)')
        runs(f,[marked,passed,passed]);self.assertTrue(d.check(f,NOW)['direct-import'][0])   # one run is not yet an alert
        runs(f,[timed,passed]);self.assertTrue(d.check(f,NOW)['direct-import'][0])
        runs(f,[passed,passed]);self.assertTrue(d.check(f,NOW)['direct-import'][0])
        # Steps without times (older fakes, or GitHub leaves them out) only count by conclusion and marker.
        runs(f,[[dict(name=d.DIRECT_STEP,conclusion='success')]]*2);self.assertTrue(d.check(f,NOW)['direct-import'][0])

    def test_direct_import_skips_runs_whose_steps_github_does_not_give(self):
        # 2026-11-11: the jobs request of 5 completed runs answered 500; the check alerted "cannot read the direct
        # step of the refresh runs" although no direct step had failed. An unreadable run is no verdict.
        f=Fake();ok=dict(name='Refresh data through GitHub GET requests',conclusion='success')
        f.runs=[dict(status='queued',conclusion=None,created_at=iso(0.1),html_url='https://github.com/x/runs/9',id=9)]+[
            dict(status='completed',conclusion='success',created_at=iso(i+0.2),html_url=f'https://github.com/x/runs/{8-i}',id=8-i) for i in range(4)]
        f.steps={r['html_url']:[ok,dict(name=d.DIRECT_STEP,conclusion='success')] for r in f.runs[1:]}
        unreadable={'https://github.com/x/runs/8','https://github.com/x/runs/7'}
        steps=f.run_steps
        def flaky(run):
            if run['html_url'] in unreadable:raise RuntimeError('GitHub jobs request failed')
            return steps(run)
        f.run_steps=flaky
        self.assertTrue(d.check(f,NOW)['direct-import'][0])
        # Failed direct steps in the readable runs still count.
        f.steps.update({u:[ok,dict(name=d.DIRECT_STEP,conclusion='failure')] for u in ('https://github.com/x/runs/6','https://github.com/x/runs/5')})
        f.direct_reason=lambda run:None
        self.assertEqual(d.check(f,NOW)['direct-import'][1],'the direct step kept the previous bundle in the 2 newest run(s)')
        # A run listed with no steps (or no direct step) is no verdict: it does not end the failure streak.
        f.steps['https://github.com/x/runs/4']=[];f.runs.append(dict(status='completed',conclusion='success',created_at=iso(4.2),html_url='https://github.com/x/runs/4',id=4))
        f.steps['https://github.com/x/runs/6']=[]
        f.steps['https://github.com/x/runs/3']=[ok,dict(name=d.DIRECT_STEP,conclusion='failure')];f.runs.append(dict(status='completed',conclusion='success',created_at=iso(5.2),html_url='https://github.com/x/runs/3',id=3))
        self.assertEqual(d.check(f,NOW)['direct-import'][1],'the direct step kept the previous bundle in the 2 newest run(s)')
        f.steps['https://github.com/x/runs/6']=[ok,dict(name=d.DIRECT_STEP,conclusion='failure')]
        self.assertEqual(d.check(f,NOW)['direct-import'][1],'the direct step kept the previous bundle in the 3 newest run(s)')
        # No readable run at all: the check alerts as before.
        unreadable.update({'https://github.com/x/runs/6','https://github.com/x/runs/5','https://github.com/x/runs/4','https://github.com/x/runs/3'})
        self.assertEqual(d.check(f,NOW)['direct-import'][1],'cannot read the direct step of the refresh runs: RuntimeError')

    def test_direct_import_alerts_when_no_run_lists_the_direct_step(self):
        # Reviewer, 2026-11-11: after a rename of the step in the site workflow the check stayed OK for ever.
        ok=dict(name='Refresh data through GitHub GET requests',conclusion='success');step=lambda c:dict(name=d.DIRECT_STEP,conclusion=c)
        def item(*steps):
            f=Fake();f.direct_reason=lambda run:None
            f.runs=[dict(status='completed',conclusion='success',created_at=iso(i+0.2),html_url=f'https://github.com/x/runs/{9-i}',id=9-i) for i in range(len(steps))]
            f.steps={r['html_url']:s for r,s in zip(f.runs,steps)}
            return d.check(f,NOW)['direct-import']
        renamed=[ok,dict(name='Refresh direct submissions',conclusion='success')]
        good,problem,_,link=item(*[renamed]*6)
        self.assertEqual((good,link),(False,'https://github.com/x/runs/9'));self.assertIn('direct step not found',problem)
        self.assertFalse(item([],renamed,[],renamed)[0])
        # An older run that lists it, one run only, and runs that GitHub lists with no steps are no alert.
        self.assertTrue(item(renamed,renamed,[ok,step('success')])[0])
        self.assertTrue(item(renamed)[0]);self.assertTrue(item([],[],renamed)[0]);self.assertTrue(item([],[])[0])
        # A skipped step is neither a pass nor a failure: it does not end a streak, and the older pass counts.
        self.assertFalse(item([ok,step('failure')],[ok,step('skipped')],[ok,step('failure')],[ok,step('success')])[0])
        self.assertTrue(item([ok,step('skipped')],[ok,step('success')])[0])

    def test_candidates_wait_at_most_6_hours_for_the_review_session(self):
        f=Fake();self.assertEqual(self.failing(f),set())
        f.pending=[NOW-timedelta(hours=5.9),NOW-timedelta(hours=1)];self.assertEqual(self.failing(f),set())
        f.pending=[NOW-timedelta(hours=6),NOW-timedelta(hours=1)]
        self.assertEqual(self.failing(f),{'candidate-review'})
        self.assertIn('2 cycle file(s)',d.check(f,NOW)['candidate-review'][1])

    def test_a_container_that_is_still_starting_is_read_again_every_30_seconds_up_to_4_times(self):
        # 09:37Z 2026-10-24: the read fell between created and started of a normal auto-deploy. The site waits for a
        # healthy egress and each container has a 30 s health interval, so settling takes 60 s or more.
        def settling(f):
            f.vps['containers']['bigospeedrun-site-1'].update(status='created',health=None)
            f.vps['containers']['bigospeedrun-egress-1'].update(health='starting')
        healthy=lambda f:dict(json.loads(json.dumps(f.vps)),containers=vps_fixture(NOW)['containers'])
        # Settling twice, then healthy: no alert after 2 pauses.
        f=Fake();f.pauses=[];settling(f);reads=[json.loads(json.dumps(f.vps)),healthy(f)];f.vps_reads=[f.vps]+reads
        self.assertEqual(self.failing(f),set());self.assertEqual(f.pauses,[30,30])
        # Settling on every read: the alert stands after exactly 4 pauses.
        f=Fake();f.pauses=[];settling(f);f.vps_reads=[f.vps]*6
        self.assertEqual(self.failing(f),{'vps-deploy'});self.assertEqual(f.pauses,[30]*4)
        # A healthy read, or an exited container, does not wait.
        f=Fake();f.pauses=[];self.assertEqual(self.failing(f),set());self.assertEqual(f.pauses,[])
        f.vps['containers']['bigospeedrun-site-1'].update(status='exited',health=None);self.assertEqual(self.failing(f),{'vps-deploy'});self.assertEqual(f.pauses,[])

    def test_pwn_watch_needs_a_pass_within_3_hours_once_its_timer_is_installed(self):
        f=Fake();self.assertNotIn('pwn-watch',d.check(f,NOW))
        f.pwn_installed=True;f.pwn_ok=NOW-timedelta(hours=2.9);self.assertEqual(self.failing(f),set())
        f.pwn_ok=NOW-timedelta(hours=3);self.assertEqual(self.failing(f),{'pwn-watch'})
        f.pwn_ok=None;self.assertEqual(self.failing(f),{'pwn-watch'})

    def test_outside_repos(self):
        f=Fake();self.assertNotIn('outside-repos',d.check(f,NOW))
        f.outside_installed=True;f.outside_ok=NOW-timedelta(hours=5.9);self.assertEqual(self.failing(f),set())
        for late in (NOW-timedelta(hours=6),None):
            f.outside_ok=late;self.assertEqual(self.failing(f),{'outside-repos'})

    def test_tmp_prune_needs_a_pass_within_50_hours_once_its_timer_is_installed(self):
        f=Fake();self.assertNotIn('tmp-prune',d.check(f,NOW))
        f.prune_installed=True;f.prune_ok=NOW-timedelta(hours=49);self.assertEqual(self.failing(f),set())
        f.prune_ok=NOW-timedelta(hours=50);self.assertEqual(self.failing(f),{'tmp-prune'})
        f.prune_ok=None;self.assertEqual(self.failing(f),{'tmp-prune'})

    def test_evidence_bundles_needs_a_run_within_50_hours_and_names_each_row_without_a_copy_once(self):
        f=Fake();self.assertNotIn('evidence-bundles',d.check(f,NOW));self.assertNotIn('evidence-source',d.check(f,NOW))
        f.evidence_installed=True;f.evidence_ok=NOW-timedelta(hours=49);self.assertEqual(self.failing(f),set())
        f.evidence=['direct-issue-9: gone (404)','direct-pr-8: over the limit'];self.assertEqual(self.failing(f),{'evidence-source'})
        self.assertEqual(d.check(f,NOW)['evidence-source'][1].split(d.SET_SEP),f.evidence);self.assertIn('evidence-source',d.SET_ITEMS)
        f.evidence=[];f.evidence_ok=NOW-timedelta(hours=50);self.assertEqual(self.failing(f),{'evidence-bundles'})

    def test_discord_ack_needs_a_pass_within_15_minutes_and_no_message_waiting_that_long(self):
        f=Fake();self.assertNotIn('discord-ack',d.check(f,NOW))
        f.ack_installed=True;f.ack_ok=NOW-timedelta(minutes=2);self.assertEqual(self.failing(f),set())
        f.ack_ok=NOW-timedelta(minutes=16);self.assertEqual(self.failing(f),{'discord-ack'})
        f.ack_ok=None;self.assertEqual(self.failing(f),{'discord-ack'})
        f.ack_ok=NOW-timedelta(minutes=2)
        f.ack={'11':(NOW-timedelta(minutes=14)).isoformat()};self.assertEqual(self.failing(f),set())
        f.ack={'11':(NOW-timedelta(minutes=15)).isoformat(),'12':(NOW-timedelta(minutes=1)).isoformat()}
        self.assertEqual(self.failing(f),{'discord-ack'})
        self.assertIn('1 message(s)',d.check(f,NOW)['discord-ack'][1])

    def test_discord_signals_needs_a_pass_within_15_minutes_once_its_timer_is_installed(self):
        f=Fake();self.assertNotIn('discord-signals',d.check(f,NOW))
        f.sig_installed=True;f.sig_ok=NOW-timedelta(minutes=3);self.assertEqual(self.failing(f),set())
        f.sig_ok=NOW-timedelta(minutes=16);self.assertEqual(self.failing(f),{'discord-signals'})
        f.sig_ok=None;self.assertEqual(self.failing(f),{'discord-signals'})

    def test_comment_watch_needs_a_pass_within_30_minutes_and_comment_reply_alerts_once_per_comment_after_2_hours(self):
        f=Fake();self.assertNotIn('comment-watch',d.check(f,NOW));self.assertNotIn('comment-reply',d.check(f,NOW))
        f.comment_installed=True;f.comment_ok=NOW-timedelta(minutes=12);self.assertEqual(self.failing(f),set())
        f.comment_ok=NOW-timedelta(minutes=31);self.assertEqual(self.failing(f),{'comment-watch'})
        f.comment_ok=None;self.assertEqual(self.failing(f),{'comment-watch'})
        f.comment_ok=NOW-timedelta(minutes=5)
        tracked=lambda hours,replied=False,n=46:{'repo':'verifier','number':n,'author':'someone','at':(NOW-timedelta(hours=hours)).isoformat(),'url':'https://github.com/bigospeedrun/verifier/pull/46#issuecomment-1','replied':replied}
        f.comments={'a':tracked(1.9),'b':tracked(5,True)};self.assertEqual(self.failing(f),set())
        f.comments={'a':dict(tracked(2.1),capped=True)};self.assertEqual(self.failing(f),set(),'a thread at the reply cap waits for Nil')
        f.comments={'a':tracked(2.1)};self.assertEqual(self.failing(f),{'comment-reply'})
        problem=d.check(f,NOW)['comment-reply'][1]
        self.assertIn('verifier#46 comment by someone has no reply',problem);self.assertNotIn('2.1',problem)
        f.comments=OSError('x');self.assertEqual(self.failing(f),{'comment-reply'})

    def p2m_run(self,f,url,import_ok=True,fail_step=None,other_failure=False):
        steps=[dict(name=d.DIRECT_STEP,conclusion='success'),dict(name='Validate refreshed bundle',conclusion='failure' if other_failure else 'success'),
               dict(name=d.PROVE2ME_STEP,conclusion='success' if import_ok else 'failure'),
               dict(name=d.PROVE2ME_FAIL_STEP,conclusion=fail_step or ('skipped' if import_ok else 'failure'))]
        f.steps=dict(f.steps,**{url:steps})

    def test_prove2me_import_arms_on_its_first_step_and_then_alerts_without_it(self):
        f=Fake();self.assertNotIn('prove2me-import',d.check(f,NOW))
        self.p2m_run(f,f.runs[0]['html_url'])
        self.assertEqual(d.check(f,NOW)['prove2me-import'][0],True);self.assertTrue(f.p2m_mem['armed'])
        f.steps={};self.assertEqual(self.failing(f),{'prove2me-import'})

    def test_a_run_listed_with_no_steps_is_no_verdict_for_the_prove2me_import(self):
        # Run 40115413828 (2026-10-24 17:37Z): the jobs read of a completed run probably had no steps yet.
        f=Fake();self.p2m_run(f,f.runs[0]['html_url'])
        self.assertEqual(d.check(f,NOW)['prove2me-import'][0],True)
        f.steps={f.runs[0]['html_url']:[]}
        for count in (1,2):
            self.assertNotIn('prove2me-import',d.check(f,NOW));self.assertEqual(f.p2m_mem['empty_reads'],count)
        # The wait is bounded: the third empty read in a row alerts.
        self.assertIn('no steps in 3 or more checks',d.check(f,NOW)['prove2me-import'][1])
        # A read with steps resets the count.
        del f.steps[f.runs[0]['html_url']];self.p2m_run(f,f.runs[0]['html_url'])
        self.assertEqual(d.check(f,NOW)['prove2me-import'][0],True);self.assertEqual(f.p2m_mem['empty_reads'],0)
        # Other steps without the import step still alert at once; the armed state is kept.
        f.steps={f.runs[0]['html_url']:[dict(name='Refresh data through GitHub GET requests',conclusion='success')]}
        self.assertEqual(self.failing(f),{'prove2me-import'})

    def test_empty_step_reads_alert_once_and_not_on_every_further_check(self):
        f=Fake();self.p2m_run(f,f.runs[0]['html_url']);self.run_at(f)
        f.steps={f.runs[0]['html_url']:[]}
        for _ in range(5):self.run_at(f)
        alerts=[p for p in self.sent if p.get('item')=='prove2me-import']
        self.assertEqual([p['event'] for p in alerts],['alert']);self.assertIn('3 or more checks',alerts[0]['text'])
        self.assertEqual(f.p2m_mem['empty_reads'],5)
        # A read with steps recovers it.
        del f.steps[f.runs[0]['html_url']];self.p2m_run(f,f.runs[0]['html_url']);self.run_at(f)
        self.assertEqual([p['event'] for p in self.sent if p.get('item')=='prove2me-import'],['alert','recovered'])

    def test_a_held_import_alerts_with_its_reason_and_does_not_fail_site_refresh(self):
        f=Fake();f.runs[0]['conclusion']='failure';f.runs[0]['id']=2
        self.p2m_run(f,f.runs[0]['html_url'],import_ok=False)
        f.p2m_state={'boards':{'apsp':{'status':'held','reason':'unreviewed proved entry 2.99 (mission m9)'},'3sum':{'status':'ok'}}}
        result=d.check(f,NOW)
        self.assertEqual(self.failing(f),{'prove2me-import'})
        self.assertIn('apsp: unreviewed proved entry 2.99',result['prove2me-import'][1])
        # Another failed step is still a refresh failure.
        self.p2m_run(f,f.runs[0]['html_url'],import_ok=False,other_failure=True)
        self.assertEqual(self.failing(f),{'prove2me-import','site-refresh'})

    def test_held_reasons_are_ascii_one_line_and_capped(self):
        f=Fake();f.runs[0]['conclusion']='failure'
        self.p2m_run(f,f.runs[0]['html_url'],import_ok=False)
        f.p2m_state={'boards':{'apsp\n::x':{'status':'held','reason':'é\n::error::'+'x'*900}}}
        problem=d.check(f,NOW)['prove2me-import'][1]
        self.assertTrue(problem.isascii());self.assertNotIn('\n',problem);self.assertNotIn('\\n',problem)
        self.assertLess(len(problem),600);self.assertIn('\\xe9',problem)

    def test_soft_step_failures_in_a_held_run_do_not_fail_site_refresh(self):
        f=Fake();f.runs[0]['conclusion']='failure'
        self.p2m_run(f,f.runs[0]['html_url'],import_ok=False)
        f.steps[f.runs[0]['html_url']].append(dict(name='Post Discord record notifications',conclusion='failure'))
        self.assertEqual(self.failing(f),{'prove2me-import'})
        # A failed soft step alone does not make a failed run a success.
        f.steps[f.runs[0]['html_url']]=[dict(name='Post Discord record notifications',conclusion='failure'),dict(name=d.PROVE2ME_STEP,conclusion='success')]
        self.assertIn('site-refresh',self.failing(f))

    def test_a_new_prove2me_reason_alerts_again_and_the_same_reason_does_not(self):
        f=Fake();f.runs[0]['conclusion']='failure'
        self.p2m_run(f,f.runs[0]['html_url'],import_ok=False)
        f.p2m_state={'boards':{'apsp':{'status':'held','reason':'first reason'}}}
        self.run_at(f);self.run_at(f)
        alerts=[p for p in self.sent if p.get('item')=='prove2me-import']
        self.assertEqual(len(alerts),1)
        f.p2m_state={'boards':{'apsp':{'status':'held','reason':'second reason'}}}
        self.run_at(f)
        alerts=[p for p in self.sent if p.get('item')=='prove2me-import']
        self.assertEqual(len(alerts),2);self.assertIn('second reason',alerts[1]['text'])
        self.p2m_run(f,f.runs[0]['html_url']);f.runs[0]['conclusion']='success';f.p2m_state={'boards':{'apsp':{'status':'ok'}}}
        self.run_at(f)
        self.assertEqual([p['event'] for p in self.sent if p.get('item')=='prove2me-import'],['alert','alert','recovered'])

    def test_a_parse_failure_or_crash_alerts_without_a_held_board(self):
        f=Fake();f.runs[0]['conclusion']='failure'
        self.p2m_run(f,f.runs[0]['html_url'],import_ok=False)
        self.assertIn('without a held board',d.check(f,NOW)['prove2me-import'][1])
        f.p2m_state=RuntimeError('404')
        self.assertIn('cannot read data/prove2me.json',d.check(f,NOW)['prove2me-import'][1])
        self.assertNotIn('site-refresh',self.failing(f))

    def test_held_runs_still_count_for_site_refresh_freshness(self):
        f=Fake()
        for run in f.runs:
            run['conclusion']='failure';self.p2m_run(f,run['html_url'],import_ok=False)
        self.assertEqual(self.failing(f),{'prove2me-import'})
        f.runs=[dict(r,created_at=iso(3)) for r in f.runs]
        self.assertEqual(self.failing(f),{'prove2me-import','site-refresh'})

    def review_run(self,f,url,waiting=True,other_failure=False):
        f.steps=dict(f.steps,**{url:[dict(name='Validate refreshed bundle',conclusion='failure' if other_failure else 'success'),
                                    dict(name=d.REVIEW_FAIL_STEP,conclusion='failure' if waiting else 'success')]})

    def test_review_wait_names_each_wait_and_does_not_fail_site_refresh(self):
        f=Fake();self.assertNotIn('review-wait',d.check(f,NOW))  # Older runs have no such step.
        f.runs[0]['conclusion']='failure';self.review_run(f,f.runs[0]['html_url'])
        f.review=([{'board':'3sum','id':'direct-issue-14','score':'1921/1000'}],[{'pr':3115,'reason':'The PR adds no single research package CLAIM.json.'}])
        result=d.check(f,NOW)
        self.assertEqual(self.failing(f),{'review-wait'})
        self.assertIn('hold 3sum direct-issue-14 score 1921/1000',result['review-wait'][1])
        self.assertIn('CrocSwap #3115: The PR adds no single',result['review-wait'][1])
        # A real refresh fault in the same run still fails site-refresh.
        self.review_run(f,f.runs[0]['html_url'],other_failure=True)
        self.assertEqual(self.failing(f),{'review-wait','site-refresh'})
        f.review=([],[],{'status':'held','reason':'bbbbbbb: Statement.lean changed'})
        self.assertIn('platypii Lean note held: bbbbbbb: Statement.lean changed',d.check(f,NOW)['review-wait'][1])
        f.review=([],[],{},{'pulls_incomplete':'full PR list hit its 70-page limit'})
        self.assertIn('CrocSwap PR list incomplete: full PR list hit its 70-page limit',d.check(f,NOW)['review-wait'][1])
        f.review=RuntimeError('404');self.review_run(f,f.runs[0]['html_url'])
        self.assertIn('cannot read data/review-holds.json',d.check(f,NOW)['review-wait'][1])

    def test_a_lean_verified_row_whose_source_is_gone_alerts_until_the_lead_decides(self):
        # Lead, 2026-12-27: verifier #94 and #104 left the board without an alert when their repository was deleted.
        f=Fake();self.review_run(f,f.runs[0]['html_url'],waiting=False)
        gone=[('direct-issue-94',dict(problem='subset-sum',repo_url='https://github.com/darkhipo/subset-sum-mitm'))]
        f.review=([],[],{},{},gone);result=d.check(f,NOW)['review-wait'][1]
        self.assertIn('1 Lean Verified row(s) whose source is gone from GitHub (keep, move or hold): direct-issue-94 (subset-sum, darkhipo/subset-sum-mitm)',result)
        self.assertIn('data/moved-repos.json',result)
        # One alert for the set, a second one when the set grows, and a recovery after the decision.
        self.run_at(f);self.run_at(f)
        f.review=([],[],{},{},gone+[('direct-issue-104',{})]);self.run_at(f)
        f.review=([],[],{},{},[]);self.assertNotIn('review-wait',self.failing(f));self.run_at(f)
        self.assertEqual([p['event'] for p in self.sent if p.get('item')=='review-wait'],['alert','alert','recovered'])

    def test_the_gone_sources_come_from_the_entries_that_wait(self):
        entries={'direct-issue-94':dict(source_gone='waits',submission=dict(problem='subset-sum')),'direct-issue-95':dict(source_gone='decided',submission={}),'direct-issue-96':dict(submission={})}
        files={'data/direct-submissions.json':dict(entries=entries),'data/review-holds.json':dict(holds=[]),'data/claim-review.json':dict(queue=[])}
        def run(args,**kwargs):
            name=next((n for n in files if args[-3].endswith('/contents/'+n)),None)
            return d.subprocess.CompletedProcess(args,0 if name else 1,json.dumps(files.get(name)),'')
        source=d.Sources.__new__(d.Sources)
        with patch.object(d.subprocess,'run',side_effect=run):
            self.assertEqual(source.review_state(),([],[],{},{},[('direct-issue-94',dict(problem='subset-sum'))]))
            del files['data/direct-submissions.json']
            with self.assertRaises(RuntimeError):source.review_state()

    def test_a_crocswap_claim_alerts_only_after_4_hours_from_its_ready_time(self):
        # Lead, 2026-11-11: review-wait fired every hour since 11-10 13:17Z, because the CrocSwap stream never empties
        # and Ops batches the claims. Only a claim over 4 h from "since" counts, and only those are named. Holds count at once.
        f=Fake();self.review_run(f,f.runs[0]['html_url'],waiting=False)  # 2026-10-20 on: a wait leaves the run green
        fresh={'pr':7143,'reason':'r','since':iso(3.9)}
        late={'pr':7142,'reason':'r','since':iso(4+1/3600)}
        f.review=([],[fresh]);self.assertNotIn('review-wait',self.failing(f))
        f.review=([],[fresh,late]);result=d.check(f,NOW)['review-wait'][1]
        self.assertIn('0 hold(s), 1 claim(s) wait (over 4 h, or a new head after a decision): CrocSwap #7142',result);self.assertNotIn('#7143',result)
        # A hold alerts at once; a claim without a readable "since" (an older site) counts as late.
        f.review=([{'board':'3sum','id':'x','score':'1'}],[fresh]);self.assertIn('1 hold(s), 0 claim(s)',d.check(f,NOW)['review-wait'][1])
        f.review=([],[{'pr':1,'reason':'r'},{'pr':2,'reason':'r','since':'bad'}]);self.assertIn('2 claim(s)',d.check(f,NOW)['review-wait'][1])
        # A decided PR with a new head (Lead, 2026-11-11, #7155): its row left the board, so it alerts at once.
        changed={'pr':7155,'reason':'head changed since decision','since':iso(0.5),'head_changed':True}
        f.review=([],[fresh,changed]);result=d.check(f,NOW)['review-wait'][1]
        self.assertIn('1 claim(s) wait (over 4 h, or a new head after a decision): CrocSwap #7155: head changed since decision',result);self.assertNotIn('#7143',result)

    def test_a_new_wait_alerts_again_and_recovery_is_reported(self):
        f=Fake();f.runs[0]['conclusion']='failure';self.review_run(f,f.runs[0]['html_url'])
        f.review=([],[{'pr':3115,'reason':'r1'}]);self.run_at(f);self.run_at(f)
        f.review=([],[{'pr':3115,'reason':'r1'},{'pr':3123,'reason':'r2'}]);self.run_at(f)
        self.review_run(f,f.runs[0]['html_url'],waiting=False);f.runs[0]['conclusion']='success';f.review=([],[]);self.run_at(f)
        self.assertEqual([p['event'] for p in self.sent if p.get('item')=='review-wait'],['alert','alert','recovered'])

    def test_a_wait_in_a_green_run_alerts_from_the_files(self):
        # 2026-10-20: a wait or hold no longer fails the run (Nil gets an email for each red
        # run). The alert comes from the files on main; site-refresh stays green.
        f=Fake();url=f.runs[0]['html_url']
        f.steps={url:[dict(name='List results that wait for lead review',conclusion='success'),dict(name=d.PROVE2ME_STEP,conclusion='success'),
                      dict(name=d.PROVE2ME_FAIL_STEP,conclusion='skipped')]}
        self.assertEqual(self.failing(f),set())
        f.review=([],[{'pr':4076,'reason':'Claude reads the PR text as no new kappa claim.'}])
        f.p2m_state={'boards':{'apsp':{'status':'held','reason':'unreviewed proved entry 2.99'}}}
        result=d.check(f,NOW)
        self.assertEqual(self.failing(f),{'review-wait','prove2me-import'})
        self.assertIn('CrocSwap #4076: Claude reads',result['review-wait'][1]);self.assertIn('apsp: unreviewed proved entry 2.99',result['prove2me-import'][1])
        # A real error in either step alerts without a wait, and site-refresh still counts the run.
        f.review=([],[]);f.p2m_state={'boards':{}};f.runs[0]['conclusion']='failure'
        f.steps[url]=[dict(name='List results that wait for lead review',conclusion='failure'),dict(name=d.PROVE2ME_STEP,conclusion='failure'),
                      dict(name=d.PROVE2ME_FAIL_STEP,conclusion='failure')]
        result=d.check(f,NOW)
        self.assertEqual(self.failing(f),{'review-wait','prove2me-import'})
        self.assertIn('review step failed with no wait listed',result['review-wait'][1]);self.assertIn('without a held board',result['prove2me-import'][1])

    def test_watch_errors_alert_once_per_new_string_and_recover_once(self):
        # Lead, 2026-10-21: "missing diff patch" for MarcosCarreira/catalan-designs was only a log.
        a='MarcosCarreira/catalan-designs: missing diff patch paper/catalan_design_extension_v2.tex'
        b='slitsey/catalan-irrationality-measure: compare from 41531d6 failed (history may be rewritten); README read at 5cdfe00'
        f=Fake();f.werrors=[a]
        self.run_at(f);self.run_at(f)
        alerts=[p for p in self.sent if p.get('item')=='watch-errors']
        self.assertEqual([p['event'] for p in alerts],['alert']);self.assertIn('1 new: '+a,alerts[0]['text'])
        f.werrors=[a,b];self.run_at(f)            # a new string: an alert that lists only it
        f.werrors=[b];self.run_at(f)              # a string cleared, another stays: nothing
        f.werrors=[a,b];self.run_at(f)            # a string seen in this episode: nothing
        alerts=[p for p in self.sent if p.get('item')=='watch-errors']
        self.assertEqual([p['event'] for p in alerts],['alert','alert']);self.assertEqual(alerts[1]['problem'],b)
        f.werrors=[];self.run_at(f);self.run_at(f)  # all clear: one recovery line
        f.werrors=[a];self.run_at(f)              # a new episode alerts again
        self.assertEqual([p['event'] for p in self.sent if p.get('item')=='watch-errors'],['alert','alert','recovered','alert'])
        # The strings are one ASCII line each, capped, so no separator or line break leaks in.
        f=Fake();f.werrors=['x/y: \u00e9\n::error::'+'z'*900]
        problem=d.check(f,NOW)['watch-errors'][1]
        self.assertTrue(problem.isascii());self.assertNotIn('\n',problem);self.assertLessEqual(len(problem),300)
        f.werrors=RuntimeError('gone');self.assertIn('cannot read pivot-watch.json',d.check(f,NOW)['watch-errors'][1])

    def test_verifier_resource_alerts_once_per_new_warning_and_recovers_once(self):
        # Verifier task c46608b8: a receipt's resource_report warns at 80% of a memory cap or of the job deadline.
        a='run 43694265500: build attempt 1 (2 Lake workers): memory at 100% of its cap'
        b='run 43700000000: lean segment check4: memory at 82% of its cap'
        f=Fake();f.rwarnings=[a]
        self.run_at(f);self.run_at(f)
        alerts=[p for p in self.sent if p.get('item')=='verifier-resource']
        self.assertEqual([p['event'] for p in alerts],['alert']);self.assertIn('1 new: '+a,alerts[0]['text'])
        f.rwarnings=[a,b];self.run_at(f)
        f.rwarnings=[b];self.run_at(f)
        f.rwarnings=[];self.run_at(f);self.run_at(f)
        self.assertEqual([p['event'] for p in self.sent if p.get('item')=='verifier-resource'],['alert','alert','recovered'])
        f.rwarnings=RuntimeError('token ghp_secret in message')
        problem=d.check(f,NOW)['verifier-resource'][1]
        self.assertIn('cannot read verifier receipts: RuntimeError',problem);self.assertNotIn('ghp_secret',problem)

    def zipped_receipt(self,warnings):
        import io, zipfile
        buffer=io.BytesIO()
        with zipfile.ZipFile(buffer,'w') as z:z.writestr('receipt.json',json.dumps({'resource_report':{'warnings':warnings}}))
        return buffer.getvalue()

    def test_verifier_resource_reads_each_long_run_once_and_every_issue_of_a_run(self):
        from unittest.mock import MagicMock
        def run(started,minutes,rid,attempt=1,status='completed'):
            end=datetime.fromisoformat(started)+timedelta(minutes=minutes)
            return dict(id=rid,run_attempt=attempt,status=status,created_at=started,run_started_at=started,updated_at=end.isoformat())
        recent=(NOW-timedelta(hours=5)).isoformat()
        listed=[run(recent,5,1),run(recent,200,2),run(recent,200,3,2),run(recent,200,4,status='in_progress')]
        arts={2:[('verifier-receipt-and-logs-2-1-195-lean',11),('verifier-receipt-and-logs-2-1-195',12),   # final wins over -lean
                 ('verifier-receipt-and-logs-2-1-204-lean',13),                                          # only a Lean-stage receipt
                 ('verifier-receipt-and-logs-2-1',14),                                                   # a maintainer run has no issue
                 ('verifier-receipt-and-logs-2-2-195',15),('verifier-receipt-and-logs-9-1-195',16),   # another attempt, another run
                 ('chain-leg-2-1-195-build1',17)],
              3:[('verifier-receipt-and-logs-3-2-205',21)]}
        zips={12:['build attempt 1 (2 Lake workers): memory at 100% of its cap','x'*400,7],13:['lean segment check4: memory at 82% of its cap'],
              14:[],21:['build: wall at 90% of the job deadline']}
        calls=[]
        def api(path,params=None,**kw):
            if path.endswith('/runs'):return {'workflow_runs':listed if 'submissions.yml' in path else []}
            rid=int(path.split('/runs/')[1].split('/')[0]);calls.append(rid)
            return {'artifacts':[dict(name=n,id=i,size_in_bytes=10) for n,i in arts[rid]]}
        downloaded=[]
        def fake_run(args,**kw):
            artifact=int(args[-1].split('/artifacts/')[1].split('/')[0]);downloaded.append(artifact)
            return MagicMock(returncode=0,stdout=self.zipped_receipt(zips[artifact]))
        src=d.Sources(self.root,persist=True)
        with patch.object(d.github_read,'api',api),patch.object(d.subprocess,'run',fake_run):
            found=src.resource_warnings(NOW);again=src.resource_warnings(NOW)
        # Run 1 is under 10 min and run 4 has not finished. Each receipt is read once, run 2's three issues (195, 204 and the
        # maintainer one) all count, and the receipts of another attempt or run do not.
        self.assertEqual(calls,[2,3]);self.assertEqual(sorted(downloaded),[12,13,14,21])
        self.assertEqual(found,again);self.assertEqual(len(found),4)
        self.assertEqual(found[0],'run 2 #195: build attempt 1 (2 Lake workers): memory at 100% of its cap')
        self.assertTrue(found[1].startswith('run 2 #195: xxx') and len(found[1])<190)
        self.assertIn('run 2 #204: lean segment check4: memory at 82% of its cap',found)
        self.assertIn('run 3 #205: build: wall at 90% of the job deadline',found)
        self.assertTrue((self.root/d.RESOURCE_MEMORY).exists())

    def test_verifier_resource_reads_every_page_of_the_artifact_list(self):
        from unittest.mock import MagicMock
        pages=[]
        def api(path,params=None,**kw):
            pages.append(params['page'])
            if params['page']==1:return {'artifacts':[dict(name=f'chain-leg-2-1-195-leg{i}',id=100+i,size_in_bytes=10) for i in range(100)]}
            return {'artifacts':[dict(name='verifier-receipt-and-logs-2-1-195',id=12,size_in_bytes=10)]}
        src=d.Sources(self.root,persist=False)
        with patch.object(d.github_read,'api',api),patch.object(d.subprocess,'run',return_value=MagicMock(returncode=0,stdout=self.zipped_receipt(['build: memory at 100% of its cap']))):
            self.assertEqual(src.receipt_warnings(2,1),['run 2 #195: build: memory at 100% of its cap'])
        self.assertEqual(pages,[1,2])
        with patch.object(d.github_read,'api',lambda path,params=None,**kw:{'artifacts':[dict(name='x',id=1)]*100}):
            with self.assertRaises(RuntimeError):src.receipt_warnings(2,1)

    def test_verifier_resource_one_bad_receipt_hides_no_other_run(self):
        from unittest.mock import MagicMock
        recent=(NOW-timedelta(hours=5)).isoformat();end=(NOW-timedelta(hours=1)).isoformat()
        listed=[dict(id=i,run_attempt=1,status='completed',created_at=recent,run_started_at=recent,updated_at=end) for i in (2,3)]
        def api(path,params=None,**kw):
            if path.endswith('/runs'):return {'workflow_runs':listed if 'submissions.yml' in path else []}
            rid=int(path.split('/runs/')[1].split('/')[0])
            return {'artifacts':[dict(name=f'verifier-receipt-and-logs-{rid}-1-195',id=rid*10,size_in_bytes=10)]}
        def fake_run(args,**kw):
            if '/artifacts/20/' in args[-1]:return MagicMock(returncode=0,stdout=b'not a zip')
            return MagicMock(returncode=0,stdout=self.zipped_receipt(['build: memory at 100% of its cap']))
        src=d.Sources(self.root,persist=True)
        with patch.object(d.github_read,'api',api),patch.object(d.subprocess,'run',fake_run):
            first=src.resource_warnings(NOW);second=src.resource_warnings(NOW);third=src.resource_warnings(NOW)
        # The good run answers at once. The bad one is retried and becomes one string at the third failed read; the string
        # names its issue (task 720237f9).
        self.assertEqual(first,['run 3 #195: build: memory at 100% of its cap']);self.assertEqual(second,first)
        self.assertEqual(third,['run 2 #195: receipt unreadable (BadZipFile)','run 3 #195: build: memory at 100% of its cap'])
        with patch.object(d.github_read,'api',api),patch.object(d.subprocess,'run',side_effect=AssertionError('read again')):
            self.assertEqual(src.resource_warnings(NOW),third)

    def test_verifier_resource_one_unreadable_issue_hides_no_other_issue_of_its_run(self):
        # Task 720237f9 (Reviewer note 1 on ebfb312): a run that checks several issues keeps the tries and the answers per
        # issue. One issue whose receipt cannot be read does not turn the whole run into one string.
        from unittest.mock import MagicMock
        recent=(NOW-timedelta(hours=5)).isoformat();end=(NOW-timedelta(hours=1)).isoformat()
        listed=[dict(id=2,run_attempt=1,status='completed',created_at=recent,run_started_at=recent,updated_at=end)]
        def api(path,params=None,**kw):
            if path.endswith('/runs'):return {'workflow_runs':listed if 'submissions.yml' in path else []}
            return {'artifacts':[dict(name=f'verifier-receipt-and-logs-2-1-{i}',id=i*10,size_in_bytes=10) for i in (195,204,205)]}
        reads=[]
        def fake_run(args,**kw):
            artifact=int(args[-1].split('/artifacts/')[1].split('/')[0]);reads.append(artifact)
            if artifact==2040:return MagicMock(returncode=0,stdout=b'not a zip')
            return MagicMock(returncode=0,stdout=self.zipped_receipt([f'build: memory at {artifact//20}% of its cap']))
        src=d.Sources(self.root,persist=True)
        with patch.object(d.github_read,'api',api),patch.object(d.subprocess,'run',fake_run):
            first=src.resource_warnings(NOW)
            # The two good issues answer at once and are not read again; the bad one is retried.
            self.assertEqual(first,['run 2 #195: build: memory at 97% of its cap','run 2 #205: build: memory at 102% of its cap'])
            second=src.resource_warnings(NOW);third=src.resource_warnings(NOW)
        self.assertEqual(second,first)
        self.assertEqual(third,['run 2 #195: build: memory at 97% of its cap','run 2 #204: receipt unreadable (BadZipFile)',
                                'run 2 #205: build: memory at 102% of its cap'])
        self.assertEqual(sorted(reads),[1950,2040,2040,2040,2050])
        def runs_only(path,params=None,**kw):
            if path.endswith('/runs'):return {'workflow_runs':listed if 'submissions.yml' in path else []}
            raise AssertionError('listed again')
        with patch.object(d.github_read,'api',runs_only),patch.object(d.subprocess,'run',side_effect=AssertionError('read again')):
            self.assertEqual(src.resource_warnings(NOW),third)
        # The state file keeps one flat answer for the finished run.
        self.assertIsNotNone(json.loads((self.root/d.RESOURCE_MEMORY).read_text())['runs']['2.1']['warnings'])
        self.assertNotIn('groups',json.loads((self.root/d.RESOURCE_MEMORY).read_text())['runs']['2.1'])

    def test_verifier_resource_a_failing_list_keeps_the_answered_groups(self):
        # Task 908c318e (Reviewer note on 720237f9): the artifact list fails three times after some issues of the run were answered.
        # The answered warnings stay; the run-level string comes after them.
        from unittest.mock import MagicMock
        recent=(NOW-timedelta(hours=5)).isoformat();end=(NOW-timedelta(hours=1)).isoformat()
        listed=[dict(id=2,run_attempt=1,status='completed',created_at=recent,run_started_at=recent,updated_at=end)]
        state={'fail':False}
        def api(path,params=None,**kw):
            if path.endswith('/runs'):return {'workflow_runs':listed if 'submissions.yml' in path else []}
            if state['fail']:raise RuntimeError('GitHub GET failed')
            return {'artifacts':[dict(name=f'verifier-receipt-and-logs-2-1-{i}',id=i*10,size_in_bytes=10) for i in (204,199,195)]}
        def fake_run(args,**kw):
            if '/artifacts/2040/' in args[-1]:return MagicMock(returncode=0,stdout=b'not a zip')
            return MagicMock(returncode=0,stdout=self.zipped_receipt(['build: memory at 97% of its cap']))
        src=d.Sources(self.root,persist=True)
        with patch.object(d.github_read,'api',api),patch.object(d.subprocess,'run',fake_run):
            first=src.resource_warnings(NOW)
            self.assertEqual(first,['run 2 #195: build: memory at 97% of its cap','run 2 #199: build: memory at 97% of its cap'])
            state['fail']=True
            # The list fails twice: the answered group still shows, and nothing is final.
            self.assertEqual(src.resource_warnings(NOW),first);self.assertEqual(src.resource_warnings(NOW),first)
            third=src.resource_warnings(NOW)
        self.assertEqual(third,first+['run 2: receipt unreadable (RuntimeError)'])
        with patch.object(d.github_read,'api',lambda path,params=None,**kw:{'workflow_runs':listed if 'submissions.yml' in path else []}),patch.object(d.subprocess,'run',side_effect=AssertionError('read again')):
            self.assertEqual(src.resource_warnings(NOW),third)
        self.assertNotIn('groups',json.loads((self.root/d.RESOURCE_MEMORY).read_text())['runs']['2.1'])

    def test_verifier_resource_list_failure_needs_two_in_a_row(self):
        recent=(NOW-timedelta(hours=5)).isoformat();end=(NOW-timedelta(hours=1)).isoformat()
        listed=[dict(id=2,run_attempt=1,status='completed',created_at=recent,run_started_at=recent,updated_at=end)]
        state={'fail':False}
        def api(path,params=None,**kw):
            if state['fail']:raise RuntimeError('GitHub GET failed')
            if path.endswith('/runs'):return {'workflow_runs':listed if 'submissions.yml' in path else []}
            return {'artifacts':[dict(name='verifier-receipt-and-logs-2-1-195',id=20,size_in_bytes=10)]}
        from unittest.mock import MagicMock
        src=d.Sources(self.root,persist=True)
        with patch.object(d.subprocess,'run',return_value=MagicMock(returncode=0,stdout=self.zipped_receipt(['build: memory at 100% of its cap']))):
            with patch.object(d.github_read,'api',api):first=src.resource_warnings(NOW)
            state['fail']=True
            with patch.object(d.github_read,'api',api):
                self.assertEqual(src.resource_warnings(NOW),first)      # one blip keeps the last answer
                with self.assertRaises(RuntimeError):src.resource_warnings(NOW)
            state['fail']=False
            with patch.object(d.github_read,'api',api):self.assertEqual(src.resource_warnings(NOW),first)
            state['fail']=True
            with patch.object(d.github_read,'api',api):self.assertEqual(src.resource_warnings(NOW),first)   # the count restarted

    def test_verifier_resource_a_known_run_missing_from_the_list_neither_recovers_nor_alerts_again(self):
        # Lead, 2026-12-30: at 7:37 AM PT GitHub's list came back without three known runs. The item recovered, and one tick
        # later it alerted the three runs as new.
        from unittest.mock import MagicMock
        def run(rid,hours=5,attempt=1,status='completed'):
            started=NOW-timedelta(hours=hours)
            return dict(id=rid,run_attempt=attempt,status=status,created_at=started.isoformat(),run_started_at=started.isoformat(),
                        updated_at=(started+timedelta(hours=1)).isoformat())
        short=dict(run(9),updated_at=run(9)['created_at'])  # a run with no check: the list is not empty
        state={'listed':[run(2),run(3),short]}
        def api(path,params=None,**kw):
            if path.endswith('/runs'):return {'workflow_runs':state['listed'] if 'submissions.yml' in path else []}
            rid=int(path.split('/runs/')[1].split('/')[0])
            return {'artifacts':[dict(name=f'verifier-receipt-and-logs-{rid}-{a}-195',id=rid*10+a,size_in_bytes=10) for a in (1,2)]}
        def fake_run(args,**kw):
            artifact=int(args[-1].split('/artifacts/')[1].split('/')[0])
            if state.get('broken'):return MagicMock(returncode=0,stdout=b'not a zip')
            return MagicMock(returncode=0,stdout=self.zipped_receipt([] if artifact==32 else [f'build: memory at {80+artifact//10}% of its cap']))
        src=d.Sources(self.root,persist=True);f=Fake()
        two,three='run 2 #195: build: memory at 82% of its cap','run 3 #195: build: memory at 83% of its cap'
        def tick(listed,now=NOW):
            state['listed']=listed
            with patch.object(d.github_read,'api',api),patch.object(d.subprocess,'run',fake_run):
                f.rwarnings=src.resource_warnings(now)
            self.run_at(f)
            return f.rwarnings
        events=lambda:[p['event'] for p in self.sent if p.get('item')=='verifier-resource']
        self.assertEqual(tick([run(2),run(3),short]),[two,three]);self.assertEqual(events(),['alert'])
        # A list without the known runs, then an empty list, then the full list: no message.
        for listed in ([short],[],[run(2),run(3),short]):self.assertEqual(tick(listed),[two,three])
        self.assertEqual(events(),['alert'])
        # Two empty lists in a row are a failure, as two failed reads are.
        self.assertEqual(tick([]),[two,three])
        with self.assertRaisesRegex(RuntimeError,'no verifier run listed'):tick([])
        # A new attempt replaces the old answer only when it was read.
        self.assertEqual(tick([run(3,attempt=2,status='in_progress'),short]),[two,three])
        state['broken']=True;self.assertEqual(tick([run(3,attempt=2),short]),[two,three]);state['broken']=False
        self.assertEqual(tick([run(3,attempt=2),short]),[two])
        # After RESOURCE_DAYS a run ends, listed or not, and the item recovers once.
        self.assertEqual(tick([short],NOW+timedelta(days=d.RESOURCE_DAYS)),[])
        self.assertEqual(events(),['alert','recovered'])

    def test_verifier_resource_receipt_without_the_field_or_bad_zip(self):
        import io, zipfile
        from unittest.mock import MagicMock
        def zipped(payload):
            buffer=io.BytesIO()
            with zipfile.ZipFile(buffer,'w') as z:z.writestr('receipt.json',payload)
            return MagicMock(returncode=0,stdout=buffer.getvalue())
        src=d.Sources(self.root,persist=False)
        arts={'artifacts':[{'id':12,'name':'verifier-receipt-and-logs-2-1-195','size_in_bytes':10}]}
        with patch.object(d.github_read,'api',return_value=arts):
            for payload in ['{}','[]','{"resource_report":null}','{"resource_report":{"warnings":"x"}}']:
                with patch.object(d.subprocess,'run',return_value=zipped(payload)):
                    self.assertEqual(src.receipt_warnings(2),[])
            with patch.object(d.subprocess,'run',return_value=MagicMock(returncode=1,stdout=b'')):
                with self.assertRaises(RuntimeError):src.receipt_warnings(2)
            with patch.object(d.subprocess,'run',return_value=MagicMock(returncode=0,stdout=b'not a zip')):
                with self.assertRaises(Exception):src.receipt_warnings(2)

    def test_watch_errors_reads_only_watchlist_repos(self):
        (self.root/'pivot-watch.json').write_text(json.dumps({'errors':[
            'MarcosCarreira/catalan-designs: missing diff patch paper/v2.tex','simon-oz/AI-News: Unsupported content: simon-oz/AI-News/README.md',
            'eumemic/exact-dft-bounds: Configured headline bound was not found; no change inferred','GitHub search failed; query=x',
            'CrocSwap/integer-mult-bounds PR #4270: missing diff patch research/x/ADMISSION.md']}))
        (self.root/'other-bounds-watchlist.json').write_text(json.dumps({'families':[{'repo':'MarcosCarreira/catalan-designs'}]}))
        (self.root/'pivot-watchlist.json').write_text(json.dumps({'repositories':[{'repo':'eumemic/exact-dft-bounds'}]}))
        self.assertEqual(d.Sources(self.root,persist=False).watch_errors(),
                         ['MarcosCarreira/catalan-designs: missing diff patch paper/v2.tex','eumemic/exact-dft-bounds: Configured headline bound was not found; no change inferred'])

    def test_race_parity_names_each_missing_or_extra_board_and_channel(self):
        f=Fake();self.assertEqual(d.check(f,NOW)['race-parity'][:2],(True,None))
        f.knowledge['otherBounds']['rows'].append({'path':'/other/snaky','title':'Snaky'})
        problem=d.check(f,NOW)['race-parity'][1]
        self.assertIn('no board for other-snaky',problem);self.assertIn('no Discord channel #snaky in Other bounds for other-snaky',problem)
        f=Fake();f.boards.append('other-old');f.channels.append(dict(id='9',name='old-race',type=0,parent_id='1558629622558756944'))
        problem=d.check(f,NOW)['race-parity'][1]
        self.assertIn('extra board other-old',problem);self.assertIn('extra Discord channel #old-race in Big O',problem)
        f=Fake();f.channels.append(dict(f.channels[0],id='8'))
        self.assertIn('2 Discord channels #fourier-transform in Big O',d.check(f,NOW)['race-parity'][1])
        # A channel in the wrong category, or a renamed race, is a gap until the channel matches.
        f=Fake();f.knowledge['problems'][0]['name']='Fourier'
        problem=d.check(f,NOW)['race-parity'][1]
        self.assertIn('no Discord channel #fourier in Big O for exact-dft',problem);self.assertIn('extra Discord channel #fourier-transform',problem)

    def test_method_note_alerts_only_after_a_leader_lacked_one_for_24_hours(self):
        f=Fake();self.assertEqual(d.check(f,NOW)['method-note'][:2],(True,None))
        f.leaders=[('/exact-dft','direct-pr-41',True),('/apsp','new-leader',False)]
        self.assertEqual(d.check(f,NOW)['method-note'][:2],(True,None),'first sight starts the clock')
        self.assertEqual(d.check(f,NOW+timedelta(hours=23))['method-note'][:2],(True,None))
        ok,problem=d.check(f,NOW+timedelta(hours=24))['method-note'][:2]
        self.assertFalse(ok);self.assertIn('new-leader',problem);self.assertIn('/apsp',problem)
        f.leaders=[('/exact-dft','direct-pr-41',True),('/apsp','new-leader',True)]
        self.assertEqual(d.check(f,NOW+timedelta(hours=25))['method-note'][:2],(True,None),'a note clears the alert')
        f.leaders=[('/exact-dft','direct-pr-41',True),('/apsp','newer-leader',False)]
        self.assertEqual(d.check(f,NOW+timedelta(hours=26))['method-note'][:2],(True,None),'another leader starts its own clock')
        self.assertEqual(f.method_mem['missing'],{'/apsp newer-leader':(NOW+timedelta(hours=26)).isoformat()})

    def test_a_crash_of_the_record_post_plan_alerts_once_and_only_a_good_plan_recovers_it(self):
        def steps(plans,marker=None):return [dict(name=n,conclusion=c) for n,c in zip(d.POST_PLANS,plans)]+([dict(name=d.POST_MARKER,conclusion=marker)] if marker else [])
        f=Fake();newest=f.runs[0];url=newest['html_url'];link=lambda *a:setattr(f,'steps',{url:steps(*a)})
        texts=lambda:[(m['event'],m['item']) for m in self.sent if m['item']=='post-plan']
        self.assertEqual(self.run_at(f)['post-plan'],'ok')  # a run from before the marker step
        link(('success','success'),'success');self.run_at(f);self.run_at(f)
        self.assertEqual(texts(),[('alert','post-plan')])
        problem=d.check(f,NOW)['post-plan'];self.assertIn('no record post goes out',problem[1]);self.assertIn(url,problem[3])
        # A newer run with no verdict keeps the alert: no steps, not readable, stopped before a plan, cancelled in a plan.
        f.runs=[dict(newest,html_url='https://github.com/x/runs/newer')]+f.runs
        real=f.run_steps
        def unreadable(run):
            if run is f.runs[0]:raise RuntimeError('GitHub jobs request failed')
            return real(run)
        for quiet in ([],steps(('skipped','skipped'),'skipped'),steps(('success','skipped'),'skipped'),steps(('success','cancelled'),'skipped')):
            f.steps={**f.steps,f.runs[0]['html_url']:quiet};self.assertFalse(d.check(f,NOW)['post-plan'][0],quiet);self.run_at(f)
        f.run_steps=unreadable;self.run_at(f);f.run_steps=real
        self.assertEqual(texts(),[('alert','post-plan')])
        f.steps={**f.steps,f.runs[0]['html_url']:steps(('success','skipped'),'success')};self.assertIn('/newer',d.check(f,NOW)['post-plan'][3],'the Discord plan crashed and the run stopped before the X plan')
        f.steps={**f.steps,f.runs[0]['html_url']:steps(('success','success'),'skipped')};self.run_at(f)
        self.assertEqual(texts(),[('alert','post-plan'),('recovered','post-plan')]);self.assertNotIn('never recorded',self.sent[-1]['text'])
        f.steps={r['html_url']:[] for r in f.runs};self.assertNotIn('post-plan',d.check(f,NOW),'no verdict in any run: the item keeps its state')

    def test_each_record_post_that_did_not_go_out_alerts_once_with_its_channel_board_and_row(self):
        now=datetime(2027,1,2,12,tzinfo=timezone.utc);at=lambda hours:(now-timedelta(hours=hours)).isoformat().replace('+00:00','Z')
        key=lambda row,board='exact-dft':json.dumps([board,row,'1/2','attained'],separators=(',',':'))+':lean'
        entry=lambda status,hours,reason='refused',**more:dict(status=status,at=at(hours),reason=reason,text='secret-free text',**more)
        posted=lambda k,hours,**more:dict(key=k,text='t',posted_at=at(hours),**more)
        lost=lambda *logs:d.lost_posts(*logs,now)
        # Not yet: a send that can still run, and an X post that waits less than 6 h. Never: accepted, deleted, skipped, before POSTS_SINCE.
        self.assertEqual(lost({key('young'):entry('unknown',.4,'reserved before send'),key('in'):entry('unknown',3)},[posted(key('in'),3),posted(key('gone'),9,deleted_at=at(8))],
                              {key('skip'):entry('skipped',9),key('done'):entry('posted',9),key('old'):entry('failed',72,code=403)}),[])
        logs=({key('a'):entry('failed',1,code=404),key('b','other-catalan'):entry('unknown',1,'server error',code=500),key('c'):entry('unknown',1,'reserved before send')},[posted(key('w'),7)],
              {key('d'):entry('failed',1,reason=None,code=403),key('e'):entry('unknown',1,'request outcome unknown')})
        found=lost(*logs);self.assertEqual(len(found),6)
        for part in ('Discord: exact-dft, row a: refused (HTTP 404), Sat Jan 2, 3:00 AM PT; X did not get it either','Discord: other-catalan, row b: outcome unknown (server error), it can be out: look first',
                     'Discord: exact-dft, row c: no result saved (the send step stopped, or its log was not saved), it can be out: look first','X: exact-dft, row d: refused (HTTP 403)','X: exact-dft, row e: outcome unknown','X: exact-dft, row w: on Discord since'):
            self.assertEqual(sum(part in x for x in found),1,part)
        self.assertEqual(found,d.lost_posts(*logs,now+timedelta(hours=1)),'the strings do not change with the time')
        self.assertEqual(len(lost({'no key':dict(status='failed')},[],{})),1,'an entry that cannot be read still alerts')
        f=Fake(now);f.posts=logs;texts=lambda:[m for m in self.sent if m['item']=='record-posts']
        d.run(f,self.send,self.root,now);d.run(f,self.send,self.root,now);self.assertEqual(len(texts()),1);self.assertIn('6 new',texts()[0]['text'])
        f.posts=RuntimeError('GitHub contents request failed');self.assertNotIn('record-posts',d.check(f,now),'a failed read keeps the state')
        f.posts=LookupError('discord-unsent.json');self.assertIn('cannot read',d.check(f,now)['record-posts'][1])
        logs[0][key('new')]=entry('failed',1,code=400);f.posts=logs;d.run(f,self.send,self.root,now)
        self.assertIn('1 new',texts()[-1]['text']);self.assertIn('row new',texts()[-1]['text'])
        f.posts=({},[],{});d.run(f,self.send,self.root,now);self.assertEqual([m['event'] for m in texts()],['alert','alert','recovered'])

    def test_a_post_that_waits_for_its_note_alerts_ops_after_2_h_and_the_lead_at_the_limit_and_after_24_h_on_x(self):
        now=datetime(2027,1,6,12,tzinfo=timezone.utc);at=lambda hours:(now-timedelta(hours=hours)).isoformat().replace('+00:00','Z')
        key=lambda row:json.dumps(['apsp',row,'1/2','attained'],separators=(',',':'))+':lean'
        wait=lambda row,hours:dict(key=key(row),slug='apsp',authors=['A'],credit=dict(since=at(hours),isNew=True))
        f=Fake(now);f.posts=({},[],{});lead=[];ops=[];send=d.route(lead.append,ops.append)
        f.deferred=[wait('young',1.9),dict(key=key('hold'),slug='apsp',authors=['A'],hold=True)];self.assertEqual(d.check(f,now)['post-note'][:2],(True,None))
        f.deferred=[wait('a',2),wait('b',5)];d.run(f,send,self.root,now);d.run(f,send,self.root,now)
        self.assertEqual([m['item'] for m in ops],['post-note']);self.assertIn('2 new',ops[0]['text']);self.assertIn('row b',ops[0]['text']);self.assertEqual(lead,[])
        f.deferred=RuntimeError('down');self.assertNotIn('post-note',d.check(f,now),'a failed read keeps the state')
        f.deferred=ValueError('bad JSON');self.assertEqual(d.check(f,now)['post-note'][:2],(False,'cannot read the waiting record posts of the site: ValueError'))
        # At the limit: the lead hears at once, and again after 24 h. A missing X entry alone does not alert before that.
        post=lambda hours:[dict(key=key('b'),text='t',posted_at=at(hours),unconfirmed=True)]
        f.deferred=[];f.posts=({},post(0),{});d.run(f,send,self.root,now)
        self.assertEqual([(m['item'],m['event']) for m in lead],[('record-posts','alert')]);self.assertIn('without a credit note',lead[0]['text']);self.assertEqual(ops[-1]['event'],'recovered')
        self.assertEqual(len(d.lost_posts({},post(23),{},now)),1);self.assertEqual(len(d.lost_posts({},post(24),{},now)),2)
        for done in ('posted','skipped'):self.assertEqual(d.lost_posts({},post(30),{key('b'):dict(status=done,at=at(1))},now),[])
        def broken(payload):raise RuntimeError('down')
        lead.clear();d.route(lead.append,broken)(dict(item='post-note',text='t'));self.assertIn('For BOS Ops',lead[0]['text'])

    def test_a_leader_without_a_note_by_decision_does_not_alert_and_the_next_leader_does(self):
        # Nil, 2026-12-26: 435 and 436 stay without our note. Lead, 2026-12-28: 450 has a credit note only.
        # Lead, 2026-12-29: 451 is a refile of 435 with only a tighter constant.
        # Lead, 2026-12-30: the note of 453 has only the author's formula.
        # Lead, 2026-12-31: the credits and notice files of 468 do not describe the method.
        self.assertEqual(set(d.METHOD_EXEMPT),{'direct-issue-435','direct-issue-436','direct-pr-450','direct-issue-451','direct-pr-453','direct-issue-468'})
        f=Fake();f.leaders=[('/subset-sum','direct-issue-435',False),('/3sum','direct-issue-436',False)]
        f.method_mem={'missing':{'/subset-sum direct-issue-435':iso(48)},'last_ok':False,'last_problem':'old'}
        self.assertEqual(d.check(f,NOW)['method-note'][:2],(True,None))
        self.assertEqual(f.method_mem['missing'],{})
        f.leaders=[('/subset-sum','direct-issue-4350',False),('/3sum','direct-issue-436',False)]
        self.assertEqual(d.check(f,NOW)['method-note'][:2],(True,None),'the next leader starts its own clock')
        ok,problem=d.check(f,NOW+timedelta(hours=24))['method-note'][:2]
        self.assertFalse(ok);self.assertIn('direct-issue-4350 of /subset-sum',problem);self.assertNotIn('direct-issue-436',problem)

    def test_croc_certifications_alert_only_when_a_read_error_is_older_than_3_hours(self):
        f=Fake();self.assertEqual(d.check(f,NOW)['croc-certifications'][:2],(True,None))
        since=(NOW-timedelta(hours=2)).isoformat()
        f.cert_state={'read_error':{'since':since,'message':'RuntimeError: GitHub GET failed'}}
        self.assertEqual(d.check(f,NOW)['croc-certifications'][:2],(True,None),'a blip is not an alert')
        ok,problem=d.check(f,NOW+timedelta(hours=1))['croc-certifications'][:2]
        self.assertFalse(ok);self.assertIn('GitHub GET failed',problem);self.assertIn('new certifications stay unapplied',problem)
        f.cert_state={};self.assertEqual(d.check(f,NOW+timedelta(hours=2))['croc-certifications'][:2],(True,None),'a good run clears it')
        f.cert_state=OSError('down')
        self.assertNotIn('croc-certifications',self.failing(f),'one failed read is a blip')
        self.assertIn('croc-certifications',self.failing(f),'two in a row alert')
        f.cert_state={};self.assertNotIn('croc-certifications',self.failing(f));f.cert_state=OSError('down')
        self.assertNotIn('croc-certifications',self.failing(f),'a good read resets the count')

    def test_method_note_tolerates_one_failed_read_and_alerts_on_two(self):
        f=Fake();f.leaders_error=OSError('down')
        self.assertNotIn('method-note',self.failing(f))
        self.assertIn('method-note',self.failing(f))
        f.leaders_error=None;self.assertNotIn('method-note',self.failing(f))

    def test_a_leader_covered_by_a_board_note_counts_as_noted(self):
        # The site puts the board note of the leader's repository in `method`, so no row note is needed.
        knowledge={'problems':[{'path':'/integer-multiplication','current':[{'id':'crocswap-pr-9999','method':'Records from this repository build on OpenAI.'}]}]}
        f=Fake();f.leaders=d.leaders_from(knowledge)
        self.assertEqual(d.check(f,NOW+timedelta(hours=48))['method-note'][:2],(True,None))

    def test_a_tie_row_after_the_leader_is_not_a_leader(self):
        # Lead, 2026-12-15: Max's tie row on /integer-multiplication shares rank 1 but ranks after OpenAI's earlier row.
        knowledge={'problems':[{'path':'/integer-multiplication','current':[{'id':'openai-multitape-nov24-2026','method':'A note.'},
                                                                              {'id':'mvp593-uniform-multitape-224c1fe8'}]}]}
        self.assertEqual(d.leaders_from(knowledge),[('/integer-multiplication','openai-multitape-nov24-2026',True)])
        f=Fake();f.leaders=d.leaders_from(knowledge)
        self.assertEqual(d.check(f,NOW+timedelta(hours=48))['method-note'][:2],(True,None))

    def test_leaders_come_from_the_public_knowledge_and_an_empty_list_is_an_error(self):
        knowledge={'problems':[{'path':'/apsp','current':[{'id':'a','method':'A note.'}]},{'path':'/3sum','current':[{'id':'c','method':'  '}]},
                               {'path':'/exact-dft','current':[]},
                               {'path':'/directed-sssp','current':[{'id':'f1','method':'A note.'},{'id':'f2'}]}]}
        self.assertEqual(d.leaders_from(knowledge),[('/apsp','a',True),('/3sum','c',False),('/directed-sssp','f1',True),('/directed-sssp','f2',False)])
        with self.assertRaises(ValueError):d.leaders_from({'problems':[{'path':'/apsp','current':[]}]})

    def test_the_boshealth_read_goes_over_the_tailnet_with_the_pinned_host_key(self):
        command=d.boshealth_command(Path('/x/known'),'66.94.120.107',d.VPS_TAILNET)
        self.assertEqual(command[-1],'boshealth@100.115.7.104')
        self.assertIn('HostKeyAlias=66.94.120.107',command)
        self.assertIn('StrictHostKeyChecking=yes',command)
        self.assertNotIn('boshealth@66.94.120.107',command)

    def test_race_parity_tolerates_one_failed_read_and_alerts_on_two(self):
        f=Fake();f.parity_error=OSError('down')
        self.assertNotIn('race-parity',self.failing(f))
        self.assertIn('race-parity',self.failing(f))
        f.parity_error=None;self.assertNotIn('race-parity',self.failing(f))

    def test_a_new_parity_gap_alerts_again(self):
        f=Fake();f.boards.remove('other-catalan')
        self.run_at(f);self.run_at(f)
        f.channels=[c for c in f.channels if c['name']!='fourier-transform']
        self.run_at(f)
        self.assertEqual([p['event'] for p in self.sent if p.get('item')=='race-parity'],['alert','alert'])

    def test_race_channel_names_follow_the_site_names(self):
        for title,name in [('Fourier Transform','fourier-transform'),('Catalan\u2019s constant','catalans-constant'),('3SUM','3sum'),
                           ('Spin-one Haldane gap','spin-one-haldane-gap'),('One-sample matroid prophet inequality','one-sample-matroid-prophet-inequality')]:
            self.assertEqual(d.race_channel_name(title),name)
        llms='### Problems\n\n- [3SUM](https://board.bigospeedrun.com/3sum): race page x\n- [Catalan](https://board.bigospeedrun.com/other-catalan): y\n- How an agent reads: https://board.bigospeedrun.com/llms.txt\n'
        self.assertEqual(d.boards_from(llms),['3sum','other-catalan'])

    def issue(self,number,hours,title='Lean submission'):
        return dict(number=number,title=title,html_url=f'https://github.com/bigospeedrun/verifier/issues/{number}',created_at=iso(hours))

    def test_issues_open_24_h_or_more_alert_with_name_link_and_age(self):
        f=Fake();f.issues={'bigospeedrun/verifier':[self.issue(4,23.5)]}
        self.assertNotIn('stale-issues',self.failing(f))
        f.issues={'bigospeedrun/verifier':[self.issue(4,49),self.issue(5,2)],'bigospeedrun/site':[dict(self.issue(2,24),html_url='https://github.com/bigospeedrun/site/issues/2')]}
        problem=d.check(f,NOW)['stale-issues'][1]
        self.assertIn('2 issue(s) or PR(s) open for 24 h or more',problem)
        self.assertIn('verifier#4 "Lean submission" open 2 d 1 h https://github.com/bigospeedrun/verifier/issues/4',problem)
        self.assertIn('site#2',problem);self.assertNotIn('#5',problem)

    def test_a_claimed_only_verifier_item_is_not_stale_for_its_current_version(self):
        # Lead, 2026-10-23 (interim): the bot's claimed-only result for the current version is an answer.
        V='bigospeedrun/verifier';f=Fake()
        f.issues={V:[dict(self.issue(4,49),body_sha256='b'*64),dict(self.issue(6,49),pr=True)]}
        f.comments={(V,4):[('2026-10-21T00:00:00Z','<!-- bos-ack-v1 4 '+'b'*64+' -->\nReceived.'),('2026-10-21T00:05:00Z','<!-- bos-claimed-v1 4 '+'d'*64+' -->\nClaimed.')],
                    (V,6):[('2026-10-21T00:00:00Z','<!-- bos-pr-v2 6 '+'a'*40+' -->\nPR proof result: **claimed_only**. Bound below the record')]}
        f.heads={(V,6):'a'*40}
        self.assertNotIn('stale-issues',self.failing(f))
        # A new head, or an edited issue body (a new version, acked again), is stale again.
        f.heads={(V,6):'c'*40};f.issues[V][0]['body_sha256']='e'*64
        problem=d.check(f,NOW)['stale-issues'][1]
        self.assertIn('verifier#4',problem);self.assertIn('verifier#6',problem)
        # A claimed-only comment older than the acknowledgement of the current body does not count.
        f.issues[V][0]['body_sha256']='b'*64;f.comments[(V,4)]=[f.comments[(V,4)][1],('2026-10-21T01:00:00Z','<!-- bos-ack-v1 4 '+'b'*64+' -->')]
        self.assertIn('verifier#4',d.check(f,NOW)['stale-issues'][1])
        # A snoozed item is skipped until its date, then alerts again.
        f.issues={V:[dict(self.issue(52,49),pr=True)]};f.heads={(V,52):'a'*40};f.comments={}
        with patch.dict(d.SNOOZED,{(V,52):('2026-10-01T00:00:00+00:00','2026-10-25T00:00:00+00:00',None)}):
            self.assertNotIn('stale-issues',self.failing(f))
            self.assertIn('verifier#52',d.check(f,d.parse('2026-10-25T00:00:00+00:00'))['stale-issues'][1])
        self.assertIn('verifier#52',d.check(f,NOW)['stale-issues'][1])

    def test_a_snoozed_item_still_alerts_on_outside_activity(self):
        # Lead, 2026-10-26: a snooze hid an outside comment on verifier #21. A new outside comment or head alerts once.
        V='bigospeedrun/verifier'
        f=Fake();f.issues={V:[dict(self.issue(52,49),pr=True)]};f.heads={(V,52):'a'*40}
        f.outside={(V,52):[('2026-10-20T00:00:00Z','darkhipo')]}  # before the snooze began
        with patch.dict(d.SNOOZED,{(V,52):('2026-10-24T00:00:00+00:00','2026-10-29T00:00:00+00:00','a'*40)}):
            self.assertNotIn('stale-issues',self.failing(f));self.run_at(f)
            f.outside[(V,52)].append(('2026-10-26T06:06:08Z','darkhipo'))
            self.run_at(f,NOW+timedelta(hours=1));self.run_at(f,NOW+timedelta(hours=2))
            f.outside[(V,52)].append(('2026-10-26T09:00:00Z','someone'))
            self.run_at(f,NOW+timedelta(hours=3))
            problem=d.check(f,NOW)['stale-issues'][1]
            self.assertIn('verifier#52',problem);self.assertIn('snoozed, but: 2 new outside comment(s), last by someone',problem)
            f.heads={(V,52):'c'*40};f.outside[(V,52)]=[]
            self.assertIn('new head ccccccc',d.check(f,NOW)['stale-issues'][1])
            # One failed read is tolerated and shows the last text; two in a row alert.
            self.run_at(f,NOW+timedelta(hours=4));before=d.check(f,NOW)['stale-issues'][1]
            f.outside[(V,52)]=RuntimeError('x')
            self.assertEqual(d.check(f,NOW)['stale-issues'][1],before)
            self.assertIn('cannot read the issues (2 runs in a row)',d.check(f,NOW)['stale-issues'][1])
        # Own accounts and bots are filtered by the source (outside_comments); the snooze ends at its date as before.
        self.assertEqual([p['event'] for p in self.sent if p.get('item')=='stale-issues'],['alert','alert','alert'])  # two comments, one head

    def test_issue_titles_are_sanitized_and_ages_alone_do_not_realert(self):
        f=Fake();f.issues={'bigospeedrun/watch':[self.issue(7,30,'\u00e9\n::error::'+'x'*300)]}
        problem=d.check(f,NOW)['stale-issues'][1]
        self.assertTrue(problem.isascii());self.assertNotIn('\n',problem);self.assertLess(len(problem),400)
        self.run_at(f,NOW);self.run_at(f,NOW+timedelta(hours=1))
        f.issues['bigospeedrun/watch'].append(self.issue(8,25));self.run_at(f,NOW+timedelta(hours=2))
        f.issues={};self.run_at(f,NOW+timedelta(hours=3))
        self.assertEqual([p['event'] for p in self.sent if p.get('item')=='stale-issues'],['alert','alert','recovered'])

    def test_prs_count_as_stale_items(self):
        f=Fake();f.issues={'bigospeedrun/verifier':[dict(self.issue(11,24*6,'Matrix multiplication statement'),pr=True)]}
        problem=d.check(f,NOW)['stale-issues'][1]
        self.assertIn('1 issue(s) or PR(s) open for 24 h or more',problem);self.assertIn('verifier#11 (PR) "Matrix multiplication statement" open 6 d 0 h',problem)

    def test_a_submission_without_a_bot_reply_alerts_once_per_item(self):
        # Issue #35, 2026-10-21: a form error got no reply for 10 h.
        f=Fake();f.issues={'bigospeedrun/verifier':[self.issue(35,0.5,'[Lean submission] 3SUM: x'),self.issue(36,10,'A question'),
                                                    dict(self.issue(37,2,'audit: y'),pr=True),self.issue(38,3,'[Lean submission] DFT: z')]}
        f.replied={('bigospeedrun/verifier',38)}
        ok,problem,_,_=d.check(f,NOW)['unanswered-submissions']
        self.assertFalse(ok);self.assertNotIn('#35',problem);self.assertNotIn('#36',problem);self.assertNotIn('#38',problem)
        self.assertIn('verifier#37 (PR) "audit: y" has no bot reply',problem)
        f.issues['bigospeedrun/verifier'][0]=self.issue(35,10,'[Lean submission] 3SUM: x')
        self.run_at(f,NOW);self.run_at(f,NOW+timedelta(hours=1))
        f.replied|={('bigospeedrun/verifier',35),('bigospeedrun/verifier',37)};self.run_at(f,NOW+timedelta(hours=2))
        events=[p['event'] for p in self.sent if p.get('item')=='unanswered-submissions']
        self.assertEqual(events,['alert','recovered'])

    def test_a_retitled_submission_needs_a_bot_reply_too(self):
        # verifier#470, 2027-01-01: the submitter replaced the title of the form.
        f=Fake();f.issues={'bigospeedrun/verifier':[dict(self.issue(470,3,'APSP: a better exponent'),form='apsp'),self.issue(471,3,'A question')]}
        problem=d.check(f,NOW)['unanswered-submissions'][1]
        self.assertIn('verifier#470',problem);self.assertNotIn('#471',problem)

    def test_more_than_three_open_submissions_of_one_author_on_one_board_alert_once(self):
        # Lead, 2027-01-02 (verifier #283 to #310, 2026-12-09).
        one=lambda n,login='max',form='dft',**more:dict(self.issue(n,1),login=login,form=form,**more)
        f=Fake();f.issues={'bigospeedrun/verifier':[one(1),one(2),one(3),one(4,'other'),one(5,form='3sum'),one(6,labels=['test']),one(7,pr=True),one(8,form=None)]}
        self.assertTrue(d.check(f,NOW)['submission-flood'][0])
        self.run_at(f,NOW)
        for hour,n in [(1,11),(2,12)]:
            f.issues['bigospeedrun/verifier'].append(one(n));self.run_at(f,NOW+timedelta(hours=hour))
        self.assertIn('max has more than 3 open submissions for dft',d.check(f,NOW)['submission-flood'][1])
        del f.issues['bigospeedrun/verifier'][0:3];self.run_at(f,NOW+timedelta(hours=3))
        self.assertEqual([p['event'] for p in self.sent if p.get('item')=='submission-flood'],['alert','recovered'])

    def test_an_agent_submission_without_the_label_test_alerts_once(self):
        # verifier#448: the bound 9/5 of a maintainer test. Without the label the site would list it as the leading 3SUM claim.
        one=lambda n,**more:dict(self.issue(n,1),**dict(dict(form='3sum',agent=True),**more))
        f=Fake();f.issues={'bigospeedrun/verifier':[one(1,labels=['test']),one(2,agent=False),one(3,form=None),one(4,pr=True)]}
        self.assertTrue(d.check(f,NOW)['agent-submission'][0])
        f.issues['bigospeedrun/verifier'].append(one(5))
        self.assertIn('verifier#5 has the agent line',d.check(f,NOW)['agent-submission'][1])
        self.run_at(f,NOW);self.run_at(f,NOW+timedelta(hours=1));f.issues['bigospeedrun/verifier'][-1]['labels']=['test'];self.run_at(f,NOW+timedelta(hours=2))
        self.assertEqual([p['event'] for p in self.sent if p.get('item')=='agent-submission'],['alert','recovered'])

    def test_the_problem_of_a_submission_form(self):
        form='### Problem\n\ndft\n\n### Repository URL\n\nx\n\n### Commit SHA\n\ny\n\n### Bound\n\n1/2\n'
        for body,want in [(form,'dft'),(form.replace('\n\n','\n \n').replace('\n','\r\n'),'dft'),('Hello\n\n'+form,'dft'),(form.replace('dft','<b>x</b>'),'unknown'),(form.replace('### Bound','### X'),None),(None,None)]:
            with self.subTest(body=body):self.assertEqual(d.form_problem(body),want)

    def test_a_maintainer_test_issue_needs_no_bot_reply(self):
        # verifier#172, 2026-11-06: the prime-gaps smoke is silent by design (label test). An unlabeled one still alerts.
        f=Fake();f.issues={'bigospeedrun/verifier':[dict(self.issue(172,3,'[Lean submission] Agent for Nil: prime-gaps smoke'),labels=['test'])]}
        self.assertTrue(d.check(f,NOW)['unanswered-submissions'][0])
        f.issues['bigospeedrun/verifier'][0]['labels']=[]
        self.assertIn('verifier#172',d.check(f,NOW)['unanswered-submissions'][1])

    def test_a_draft_pr_needs_no_bot_reply_but_still_counts_as_stale(self):
        # Verifier bf55f7b9 (2026-12-29): the bot answers a PR only when it is ready for review.
        f=Fake();draft=dict(self.issue(460,30,'my proof'),pr=True,draft=True);f.issues={'bigospeedrun/verifier':[draft]}
        results=d.check(f,NOW)
        self.assertTrue(results['unanswered-submissions'][0]);self.assertIn('verifier#460 (PR) "my proof" open',results['stale-issues'][1])
        draft['draft']=False
        self.assertIn('verifier#460 (PR) "my proof" has no bot reply',d.check(f,NOW)['unanswered-submissions'][1])

    def test_open_issues_keeps_the_draft_field(self):
        items=[{'number':1,'pull_request':{},'draft':True},{'number':2,'pull_request':{},'draft':False},{'number':3}]
        out=d.subprocess.CompletedProcess([],0,json.dumps(items),'')
        with patch.object(d.subprocess,'run',return_value=out):
            self.assertEqual([(i['number'],i['pr'],i['draft']) for i in d.Sources(Path('.')).open_issues('bigospeedrun/verifier')],
                             [(1,True,True),(2,True,False),(3,False,False)])

    def test_unreadable_replies_alert(self):
        f=Fake();f.issues={'bigospeedrun/verifier':[self.issue(35,10,'[Lean submission] x')]}
        f.bot_replied=lambda repo,number:(_ for _ in ()).throw(RuntimeError('down'))
        ok,problem,_,_=d.check(f,NOW)['unanswered-submissions']
        self.assertFalse(ok);self.assertIn('cannot read the verifier issues and replies: RuntimeError',problem)

    def test_issue_read_failures_alert_on_the_second_run(self):
        f=Fake();f.issue_error=RuntimeError('GitHub issues request failed')
        self.assertNotIn('stale-issues',self.failing(f));self.assertIn('stale-issues',self.failing(f))

    def test_race_channels_checked_only_once_its_timer_is_installed(self):
        f=Fake();self.assertNotIn('race-channels',d.check(f,NOW))
        f.installed=True;f.digest_ok=NOW;f.channels_ok=NOW-timedelta(hours=1)
        self.assertNotIn('race-channels',self.failing(f))
        f.channels_ok=NOW-timedelta(hours=2.5);self.assertIn('race-channels',self.failing(f))

    def test_chain_scan_timer(self):
        # GitHub starts the chain schedule only every few hours, so our timer starts the scan; without it a check chain waits with no sign.
        f=Fake();self.assertNotIn('verifier-chain-scan',d.check(f,NOW))
        f.installed=True;self.assertIn('verifier-chain-scan',d.check(f,NOW));self.assertNotIn('verifier-chain-scan',self.failing(f))
        for unit,key,value in [('service','Result','exit-code'),('timer','LastTriggerUSec',systemd(2)),('timer','ActiveState','inactive')]:
            f=Fake();f.installed=True;getattr(f,unit)[key]=value
            self.assertIn('verifier-chain-scan',self.failing(f),key)

    def test_race_leader_alerts_on_a_problem_and_when_it_stops(self):
        f=Fake();self.assertNotIn('race-leader',d.check(f,NOW))
        f.installed=True;f.digest_ok=NOW;f.leader_state=dict(last_ok=iso(1),problem=None)
        self.assertNotIn('race-leader',self.failing(f))
        f.leader_state=dict(last_ok=iso(1),problem='6 role changes in one run');self.assertIn('race-leader',self.failing(f))
        f.leader_state=dict(last_ok=iso(2.5),problem=None);self.assertIn('race-leader',self.failing(f))
        f.leader_state={};self.assertIn('race-leader',self.failing(f))

    def test_push_marker_counts_as_a_full_cycle(self):
        f=Fake();del f.marks['cycle'];f.marks['push']=iso(1)
        self.assertEqual(self.failing(f),set())

    def test_one_alert_per_item_then_one_recovery(self):
        stale=Fake();stale.runs[0]['conclusion']='failure'
        later=Fake(NOW+timedelta(hours=1));later.runs[0]['conclusion']='failure'
        self.run_at(stale);self.run_at(later,NOW+timedelta(hours=1))
        self.assertEqual([(p['event'],p['item']) for p in self.sent],[('alert','site-refresh')])
        p=self.sent[0];self.assertIn('latest run failure',p['text']);self.assertIn('https://github.com/x/runs/2',p['text'])
        self.assertIn('Last good: Wed Oct 14, 4:30 PM PT',p['text']);self.assertEqual(p['kind'],'bos-deadman')
        self.run_at(Fake());self.run_at(Fake())
        self.assertEqual([(p['event'],p['item']) for p in self.sent],[('alert','site-refresh'),('recovered','site-refresh')])

    def test_unreachable_lead_writes_local_file_once_and_retries(self):
        def stale(hour):
            f=Fake(NOW+timedelta(hours=hour));f.marks['cycle']=iso(6);return f
        def down(payload):raise OSError('office down')
        for hour in range(3):self.run_at(stale(hour),NOW+timedelta(hours=hour),down)
        lines=(self.root/d.ALERTS).read_text().splitlines()
        self.assertEqual(len(lines),1);self.assertIn('watch-cycle is failing or stale',lines[0])
        self.run_at(stale(3),NOW+timedelta(hours=3))  # the lead is reachable again
        self.assertEqual([(p['event'],p['item']) for p in self.sent],[('alert','watch-cycle')])
        self.run_at(stale(4),NOW+timedelta(hours=4));self.assertEqual(len(self.sent),1)

    def test_an_undelivered_alert_whose_problem_is_over_is_sent_late_and_only_once(self):
        def down(payload):raise OSError('office down')
        def bad(hour):
            f=Fake(NOW+timedelta(hours=hour));f.runs[0]['conclusion']='failure';return f
        def lines():return (self.root/d.ALERTS).read_text().splitlines()
        self.run_at(bad(0),NOW,down)
        self.run_at(Fake(NOW+timedelta(hours=1)),NOW+timedelta(hours=1),down)  # over, and the lead is still away
        self.assertEqual(self.sent,[])
        for hour in (2,3):self.run_at(Fake(NOW+timedelta(hours=hour)),NOW+timedelta(hours=hour))
        self.assertEqual([(p['event'],p['item']) for p in self.sent],[('late','site-refresh')])
        self.assertIn('latest run failure',self.sent[0]['text']);self.assertIn('was not delivered then',self.sent[0]['text'])
        self.assertIn(d.pt(NOW),self.sent[0]['text'])
        # The next undelivered alert of the item reaches the local file again.
        before=len(lines());self.run_at(bad(4),NOW+timedelta(hours=4),down);self.assertEqual(len(lines()),before+1)
        self.run_at(bad(5),NOW+timedelta(hours=5));self.run_at(Fake(NOW+timedelta(hours=6)),NOW+timedelta(hours=6))
        self.assertEqual([p['event'] for p in self.sent],['late','alert','recovered'])
        # An undelivered recovery is one local line too, however many passes it waits.
        self.run_at(bad(7),NOW+timedelta(hours=7));before=len(lines())
        for hour in (8,9,10):self.run_at(Fake(NOW+timedelta(hours=hour)),NOW+timedelta(hours=hour),down)
        self.assertEqual(len(lines()),before+1)

    def test_an_undelivered_string_of_a_set_item_is_not_lost_when_it_goes(self):
        def down(payload):raise OSError('office down')
        f=Fake();f.rwarnings=['a'];self.run_at(f)
        f.rwarnings=['a','b'];self.run_at(f,send=down)
        f.rwarnings=['a'];self.run_at(f);self.run_at(f)  # b came and went while the lead was away
        f.rwarnings=['a','c'];self.run_at(f,send=down)
        f.rwarnings=['a','d'];self.run_at(f)             # c went, d is new
        f.rwarnings=['a','e'];self.run_at(f,send=down)
        f.rwarnings=[];self.run_at(f)
        self.assertEqual([p['event'] for p in self.sent],['alert','late','alert','recovered'])
        self.assertIn('not delivered then: b.',self.sent[1]['text'])
        self.assertIn('1 new: d',self.sent[2]['text']);self.assertIn('not delivered then: c.',self.sent[2]['text'])
        self.assertIn('not delivered then: e.',self.sent[3]['text'])

    def test_source_errors_are_failures_without_detail_leak(self):
        class Broken(Fake):
            def refresh_runs(self):raise RuntimeError('token ghp_secret in message')
            def systemd(self,unit,*props):raise RuntimeError('boom')
        report=self.run_at(Broken())
        self.assertIn('alert sent',report['site-refresh']);self.assertIn('alert sent',report['verifier-submissions'])
        self.assertTrue(all('ghp_secret' not in p['text'] for p in self.sent))
        self.assertIn('cannot read GitHub runs: RuntimeError',self.sent[[p['item'] for p in self.sent].index('site-refresh')]['text'])

    def test_unconfigured_webhook_counts_as_unreachable(self):
        with self.assertRaises(RuntimeError):d.webhook_send(self.root)(dict(text='x'))

    def test_a_digest_goes_to_ops_and_to_the_lead_only_when_ops_fails(self):
        got=[];down=[]
        def webhook_send(root,event='deadman',config_name=d.CONFIG):
            self.assertEqual(event,'digest')
            def send(payload):
                if config_name in down:raise OSError('secret detail')
                got.append((config_name,payload['channel'],payload['text']))
            return send
        with patch.object(d,'webhook_send',webhook_send):
            payload=dict(kind='bos-digest',channel='github-comments',text='UNTRUSTED t')
            d.digest_send(self.root)(payload);self.assertEqual(got,[(d.OPS_CONFIG,'github-comments','UNTRUSTED t')])
            down.append(d.OPS_CONFIG);d.digest_send(self.root)(payload)
            self.assertEqual(got[1:],[(d.CONFIG,'github-comments','UNTRUSTED t\n\n(For BOS Ops; their webhook failed: OSError.)')])
            down.append(d.CONFIG)
            with self.assertRaises(OSError):d.digest_send(self.root)(payload)  # the watch keeps its cursor and tries again

    def test_why_names_a_refused_status_and_never_the_response_text(self):
        import io,urllib.error
        self.assertEqual(d.why(urllib.error.HTTPError('http://x',401,'SECRET BODY',{},io.BytesIO(b'SECRET BODY'))),'HTTPError 401')
        self.assertEqual(d.why(OSError('feed text')),'OSError')

    def test_webhook_signature_matches_isomux_verify(self):
        import hashlib,hmac,http.server,threading
        got={}
        class H(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                got['body']=self.rfile.read(int(self.headers['Content-Length']));got['sig']=self.headers['X-Deadman-Signature']
                got['event']=self.headers['X-Deadman-Event'];self.send_response(202);self.end_headers()
            def log_message(self,*a):pass
        server=http.server.HTTPServer(('127.0.0.1',0),H);threading.Thread(target=server.handle_request,daemon=True).start()
        (self.root/'secret').write_text('s3cret\n')
        (self.root/d.CONFIG).write_text(json.dumps(dict(hook_url=f'http://127.0.0.1:{server.server_port}/hooks/wh_x',secret_file=str(self.root/'secret'),
                                                         signature_header='X-Deadman-Signature',event_header='X-Deadman-Event')))
        d.webhook_send(self.root)(dict(kind='bos-deadman',text='t'));server.server_close()
        self.assertEqual(got['sig'],'sha256='+hmac.new(b's3cret',got['body'],hashlib.sha256).hexdigest())
        self.assertEqual(got['event'],'deadman');self.assertEqual(json.loads(got['body'])['kind'],'bos-deadman')


class VpsDeployTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);(self.root/'.git').mkdir();self.sent=[]
    def tearDown(self):self.tmp.cleanup()
    def item(self,src,now=NOW):
        src.vps['auto_deploy']['tick_at']=src.vps['auto_deploy'].get('tick_at') and iso(0.05,now)  # the timer keeps ticking
        return d.check(src,now)['vps-deploy']

    def test_each_bad_state_alerts(self):
        def with_status(**kw):
            f=Fake();f.vps['auto_deploy'].update(kw);return f
        stale=Fake();stale.vps['auto_deploy']['tick_at']=iso(0.8)
        cases={
               'failed':with_status(result='failed'),'rollback_failed':with_status(result='rollback_failed'),
               'stopped result':with_status(result='stopped'),'stopped marker':with_status(stopped=True),
               'refused':with_status(result='refused'),'rolled back':with_status(result='rolled_back'),'tick errors':with_status(result='tick_error',tick_error_since=iso(1.5)),'units error':with_status(units='error'),'units absent':with_status(units='absent'),
               'failed target':with_status(result='failed_target'),
               'waiting a day':with_status(waiting=True,waiting_since=iso(25))}
        f=Fake();f.vps['containers']['bigospeedrun-site-1']['health']='unhealthy';cases['unhealthy']=f
        f=Fake();f.vps['containers']['bigospeedrun-egress-1']={'present':False};cases['missing container']=f
        f=Fake();f.vps['containers']['bigospeedrun-site-1']['status']='restarting';cases['restarting']=f
        f=Fake();f.vps['auto_deploy']={'missing':True};cases['no status']=f
        ok,problem,*_=d.check(stale,NOW)['vps-deploy'];self.assertFalse(ok);self.assertIn('last deploy tick',problem)
        for name,src in cases.items():
            ok,problem,*_=self.item(src)
            self.assertFalse(ok,name);self.assertTrue(problem,name)
        ok,problem,good,_=self.item(Fake());self.assertTrue(ok);self.assertIsNone(problem);self.assertEqual(good,NOW)
        ok,*_=self.item(with_status(waiting=True,waiting_since=iso(20)));self.assertTrue(ok)
        ok,*_=self.item(with_status(result='tick_error',tick_error_since=iso(0.5)));self.assertTrue(ok)
        ok,*_=self.item(with_status(result='locked',units='unchecked'));self.assertTrue(ok)

    def test_held_alerts_only_after_a_day(self):
        f=Fake();f.vps['auto_deploy']['held']=True
        self.assertTrue(self.item(f)[0])
        self.assertTrue(self.item(f,NOW+timedelta(hours=23))[0])
        ok,problem,*_=self.item(f,NOW+timedelta(hours=24.5));self.assertFalse(ok);self.assertIn('held since',problem)
        f.vps['auto_deploy']['held']=False;self.assertTrue(self.item(f,NOW+timedelta(hours=25))[0]);self.assertNotIn('held_since',f.memory)

    def test_one_failed_read_is_tolerated_two_alert(self):
        f=Fake();f.vps_error=RuntimeError('boshealth read exited 255')
        self.assertTrue(self.item(f)[0]);self.assertEqual(f.memory['read_failures'],1)
        ok,problem,*_=self.item(f);self.assertFalse(ok);self.assertIn('2 reads in a row',problem)
        f.vps_error=None;self.assertTrue(self.item(f)[0]);self.assertEqual(f.memory['read_failures'],0)

    def test_single_failed_read_keeps_a_failing_verdict(self):
        f=Fake();f.vps['auto_deploy']['result']='failed'
        self.assertFalse(self.item(f)[0])
        f.vps_error=RuntimeError('x');ok,problem,*_=self.item(f);self.assertFalse(ok);self.assertIn('failed',problem)

    def test_alert_once_then_recovered_line(self):
        f=Fake();f.vps['containers']['bigospeedrun-site-1']['health']='unhealthy'
        d.run(f,self.sent.append,self.root,NOW);d.run(f,self.sent.append,self.root,NOW+timedelta(hours=1))
        alerts=[p for p in self.sent if p['item']=='vps-deploy']
        self.assertEqual([p['event'] for p in alerts],['alert'])
        f.vps['containers']['bigospeedrun-site-1']['health']='healthy';f.vps['auto_deploy']['tick_at']=iso(0.05,NOW+timedelta(hours=2))
        f.marks={k:iso(1,NOW+timedelta(hours=2)) for k in f.marks}
        d.run(f,self.sent.append,self.root,NOW+timedelta(hours=2))
        alerts=[p for p in self.sent if p['item']=='vps-deploy']
        self.assertEqual([p['event'] for p in alerts],['alert','recovered'])
        self.assertNotIn('boshealth.key',json.dumps(self.sent))

def board_section(now=NOW):
    """The "board" section of bos-health-read v2 (2026-10-16), healthy."""
    status=dict(vps_fixture(now)['auto_deploy'],deployed='7de9531')
    names=[f'bigospeedrun-board-board-{s}-1' for s in ('db','api','auth','egress')]
    return {'auto_deploy':status,'containers':{n:{'present':True,'status':'running','health':None if n.endswith('egress-1') else 'healthy',
                                                   'started_at':iso(1,now),'restart_count':0} for n in names}}

class BoardTests(unittest.TestCase):
    def setUp(self):
        self.flag=d.BOARD_DEPLOY_CHECK;d.BOARD_DEPLOY_CHECK=True
    def tearDown(self):d.BOARD_DEPLOY_CHECK=self.flag
    def live(self):
        f=Fake();f.vps['board']=board_section();f.board_code=200;f.cert_days=80.0;f.backup=(0,'FRESH OK product=bigospeedrun-board')
        return f
    def failing(self,src,now=NOW):return {k for k,(ok,*_) in d.check(src,now).items() if not ok}

    def test_not_live_yet_checks_nothing(self):
        d.BOARD_DEPLOY_CHECK=False
        f=Fake();f.vps['board']=board_section();f.vps['board']['auto_deploy']['result']='rolled_back'   # a rehearsal
        report=d.check(f,NOW)
        for item in ('vps-board','board-https','board-cert','board-backup'):self.assertNotIn(item,report)

    def test_the_check_is_on_after_the_rehearsals(self):
        self.assertTrue(self.flag)

    def test_an_old_failed_attempt_is_fine_once_up_to_date(self):
        f=self.live();f.vps['board']['auto_deploy']['last_attempt']={'at':iso(2),'target':'bad','result':'rolled_back'}
        self.assertNotIn('vps-board',self.failing(f))

    def test_one_ssh_read_per_run(self):
        f=self.live();calls=[];read=f.vps_health
        f.vps_health=lambda:calls.append(1) or read()
        d.check(f,NOW);self.assertEqual(calls,[1])

    def test_a_long_wait_for_the_premigration_backup_alerts(self):
        f=self.live();f.vps['board']['auto_deploy'].update(result='waiting',phase='backup',waiting=True,waiting_since=iso(0.5))
        self.assertEqual(self.failing(f),set())
        f.vps['board']['auto_deploy']['waiting_since']=iso(1.5)
        ok,problem,*_=d.check(f,NOW)['vps-board'];self.assertFalse(ok);self.assertIn('off-box backup',problem)

    def test_live_and_healthy(self):
        f=self.live();report=d.check(f,NOW)
        for item in ('vps-board','board-https','board-cert','board-backup'):self.assertTrue(report[item][0],item)
        self.assertEqual(self.failing(f),set())

    def test_board_deploy_states_use_the_site_rules(self):
        cases={}
        f=self.live();f.vps['board']['auto_deploy']['result']='rolled_back';cases['rolled back']=f
        f=self.live();f.vps['board']['auto_deploy']['result']='manual_deploy_needed';cases['manual']=f
        f=self.live();f.vps['board']['auto_deploy']['result']='failed_target';cases['failed target']=f
        f=self.live();f.vps['board']['auto_deploy']['tick_at']=iso(1);cases['stale tick']=f
        f=self.live();f.vps['board']['auto_deploy']={'missing':True};cases['no status']=f
        f=self.live();f.vps['board']['containers']['bigospeedrun-board-board-api-1']['health']='unhealthy';cases['api unhealthy']=f
        f=self.live();f.vps['board']['containers']['bigospeedrun-board-board-db-1']={'present':False};cases['db missing']=f
        for name,src in cases.items():
            with self.subTest(name):self.assertEqual(self.failing(src),{'vps-board'})

    def test_a_missing_board_section_alerts_once_the_check_is_on(self):
        f=self.live();del f.vps['board'];self.assertEqual(self.failing(f),{'vps-board'})

    def test_https_alerts_on_the_second_bad_run(self):
        f=self.live();d.check(f,NOW)
        f.board_code=502;self.assertEqual(self.failing(f),set())
        ok,problem,*_=d.check(f,NOW)['board-https'];self.assertFalse(ok);self.assertIn('502',problem)
        f.board_code=200;self.assertTrue(d.check(f,NOW)['board-https'][0])
        f.board_code=OSError('timeout');d.check(f,NOW);self.assertIn('board-https',self.failing(f))

    def test_https_reads_the_feed_at_the_root_of_the_board_host(self):
        self.assertEqual(d.BOARD_FEED,'https://board.bigospeedrun.com/api/posts?board=3sum&limit=1')

    def test_certificate_under_21_days_or_two_failed_handshakes(self):
        f=self.live();f.cert_days=20.4
        ok,problem,*_=d.check(f,NOW)['board-cert'];self.assertFalse(ok);self.assertIn('20 days',problem)
        f=self.live();d.check(f,NOW);f.cert_days=OSError('handshake')
        self.assertEqual(self.failing(f),set());self.assertEqual(self.failing(f),{'board-cert'})

    def cert_problem(self,error,controls):
        f=self.live();d.check(f,NOW);f.cert_days=error;f.controls=controls
        self.assertEqual(self.failing(f),set())
        report=d.check(f,NOW)['board-cert'];self.assertFalse(report[0]);return report[1]

    def test_cert_alert_names_phase_and_family_and_the_box_controls(self):
        # The origin is an IPv4 literal: a box v6 outage must read as such and not as an origin fault.
        origin=d.ProbeFailed('connect',TimeoutError(),'192.0.2.7')
        text=self.cert_problem(origin,{'v4':'ok','v6':'ok'})
        self.assertIn('v4 connect TimeoutError',text);self.assertIn('control to board.bigospeedrun.com: v4 ok, v6 ok',text)
        self.assertIn('the fault is at the origin or on the path to it',text);self.assertNotIn('v6 egress is down',text)
        text=self.cert_problem(d.ProbeFailed('handshake',ConnectionResetError(),'192.0.2.7'),{'v4':'ok','v6':'TimeoutError'})
        self.assertIn('v4 handshake ConnectionResetError',text);self.assertIn('v6 TimeoutError',text)
        self.assertIn('the box v6 egress is down (this probe does not use v6)',text);self.assertIn('fault is at the origin or on the path to it',text)
        text=self.cert_problem(d.ProbeFailed('connect',ConnectionRefusedError(),'192.0.2.7'),{'v4':'ok','v6':'ok'})
        self.assertIn('v4 connect ConnectionRefusedError',text);self.assertIn('at the origin or on the path to it',text)
        # An expired or wrong certificate is not packet loss, whatever the controls say.
        for controls in ({'v4':'ok','v6':'ok'},{'v4':'TimeoutError','v6':'TimeoutError'}):
            text=self.cert_problem(d.ProbeFailed('handshake',ssl.SSLCertVerificationError(1,'certificate has expired'),'192.0.2.7'),controls)
            self.assertIn('v4 handshake SSLCertVerificationError',text);self.assertIn('did not verify (expired, wrong name or chain): renew or check it',text)
            self.assertNotIn('path to it',text);self.assertNotIn('v4 egress is down',text)
        text=self.cert_problem(d.ProbeFailed('handshake',ssl.SSLError(1,'WRONG_VERSION_NUMBER'),'192.0.2.7'),{'v4':'ok','v6':'ok'})
        self.assertIn('answered with a TLS error',text)
        text=self.cert_problem(d.ProbeFailed('handshake',ssl.SSLEOFError(8,'EOF'),'192.0.2.7'),{'v4':'ok','v6':'ok'})
        self.assertIn('at the origin or on the path to it',text)
        text=self.cert_problem(origin,{'v4':'TimeoutError','v6':'no address'})
        self.assertIn('the box v4 egress is down',text);self.assertNotIn('v6 egress is down',text)

    def test_cert_alert_survives_a_failing_control_and_a_plain_error(self):
        text=self.cert_problem(OSError('x'),OSError('controls broke'))
        self.assertIn('OSError; control to board.bigospeedrun.com: v4 unchecked, v6 unchecked',text)
        self.assertIn('the box controls did not run',text)
        self.assertIn('by name connect',str(d.ProbeFailed('connect',OSError(),'board.example')))

    def test_backup_freshness(self):
        f=self.live();d.check(f,NOW)
        f.backup=(1,'FRESH FAIL product=bigospeedrun-board reason=stale');ok,problem,*_=d.check(f,NOW)['board-backup']
        self.assertFalse(ok);self.assertIn('no fresh backup',problem)
        f.backup=(2,'FRESH OK product=bigospeedrun-board newest=x age_hours=0.9\nDESKTOP FAIL product=bigospeedrun-board reason=Fail: desktop copy x does not match its manifest')
        ok,problem,*_=d.check(f,NOW)['board-backup'];self.assertFalse(ok)
        self.assertEqual(problem,'the desktop copy failed (the desktop answered): Fail: desktop copy x does not match its manifest')
        f.backup=None;self.assertIn('no backup store',d.check(f,NOW)['board-backup'][1])

    def test_an_unreachable_desktop_alerts_only_26_hours_after_its_last_good_read(self):
        # 2026-11-12 11:37Z: ssh to the desktop timed out (asleep), and board-backup alerted at once with the auntie line.
        f=self.live();f.backup=(0,'FRESH OK product=bigospeedrun-board\nDESKTOP OK product=bigospeedrun-board');d.check(f,NOW-timedelta(hours=1))
        f.backup=(2,'FRESH OK product=bigospeedrun-board newest=x age_hours=0.9\nDESKTOP FAIL product=bigospeedrun-board reason=Fail: desktop step exit=255: ssh: connect to host desktop port 22: Connection timed out')
        self.assertTrue(d.check(f,NOW)['board-backup'][0])
        self.assertTrue(d.check(f,NOW+timedelta(hours=24))['board-backup'][0])
        ok,problem,*_=d.check(f,NOW+timedelta(hours=25.5))['board-backup'];self.assertFalse(ok)
        self.assertTrue(problem.startswith('the desktop is unreachable since '),problem)
        self.assertIn('Connection timed out',problem);self.assertIn('last confirmed',problem)
        # The desktop answers again: OK at once, and the grace starts from the new read.
        f.backup=(0,'FRESH OK product=bigospeedrun-board\nDESKTOP OK product=bigospeedrun-board');self.assertTrue(d.check(f,NOW+timedelta(hours=26))['board-backup'][0])
        self.assertNotIn('desktop_unreachable_since',f.board_mem)
        # No earlier good read in memory: the grace counts from the first unreachable read.
        f=self.live();d.check(f,NOW);f.board_mem.pop('desktop_ok_at',None)
        f.backup=(2,'DESKTOP FAIL reason=Fail: desktop step timed out after 600 s')
        self.assertTrue(d.check(f,NOW)['board-backup'][0])
        self.assertIn('never by this check',d.check(f,NOW+timedelta(hours=27))['board-backup'][1])
        # An auntie failure still alerts at once, whatever the desktop says.
        f.backup=(1,'FRESH FAIL product=bigospeedrun-board reason=stale\nDESKTOP FAIL reason=Fail: ssh: connect to host d port 22: Connection timed out')
        self.assertIn('no fresh backup: FRESH FAIL',d.check(f,NOW)['board-backup'][1])

    def test_backup_alerts_when_the_newest_ack_failed(self):
        ok_line='2026-10-15T00:10:00Z bigospeedrun-board ACK OK sha256=%s: the VPS wrote its pull marker\n'%('a'*64)
        fail_line='2026-10-15T00:20:00Z bigospeedrun-board ACK FAIL ssh exit=3: no marker\n'
        pull_line='2026-10-15T00:19:00Z bigospeedrun-board PULL OK artifact=20261015T001900Z\n'
        f=self.live();f.ack_log=None;self.assertTrue(d.check(f,NOW)['board-backup'][0])   # no log yet: no ACK information
        f.ack_log=ok_line+pull_line+fail_line+'2026-10-15T00:21:00Z bigospeedrun-board PRUNE kept=1 removed=0\n'
        ok,problem,good,_=d.check(f,NOW)['board-backup'];self.assertFalse(ok);self.assertIn('ACK FAIL',problem);self.assertIsNone(good)
        f.ack_log=fail_line+ok_line.replace('00:10','00:30');self.assertTrue(d.check(f,NOW)['board-backup'][0])   # a later OK clears it
        f.ack_log=fail_line;f.backup=(1,'FRESH FAIL reason=stale')
        problem=d.check(f,NOW)['board-backup'][1];self.assertIn('no fresh backup',problem);self.assertIn('ACK FAIL',problem)
        # Not armed yet (no fresh copy ever): an ACK FAIL alone does not alert.
        f=self.live();f.backup=(1,'FRESH FAIL reason=none');f.ack_log=fail_line
        self.assertNotIn('board-backup',d.check(f,NOW))
        f=self.live();f.ack_log=OSError('denied');self.assertFalse(d.check(f,NOW)['board-backup'][0])

    def test_held_board_with_an_old_tick_error_since_is_not_ticks_failing(self):
        f=self.live();f.vps['board']['auto_deploy'].update(result='held',held=True,tick_error_since=iso(5))
        ok,problem,*_=d.check(f,NOW)['vps-board'];self.assertTrue(ok,problem)
        for result in ('locked','stopped'):
            f.vps['board']['auto_deploy'].update(result=result,held=False)
            self.assertNotIn('ticks failing',d.check(f,NOW)['vps-board'][1] or '')
        f.vps['board']['auto_deploy'].update(result='tick_error',stopped=False)
        ok,problem,*_=d.check(f,NOW)['vps-board'];self.assertFalse(ok);self.assertIn('ticks failing',problem)
        f.vps['board']['auto_deploy']['tick_error_since']=iso(0.5);self.assertTrue(d.check(f,NOW)['vps-board'][0])

    def test_read_failures_keep_then_alert_for_the_board_too(self):
        f=self.live();d.check(f,NOW)
        f.vps_error=RuntimeError('boshealth read exited 255')
        self.assertTrue(d.check(f,NOW)['vps-board'][0])
        ok,problem,*_=d.check(f,NOW)['vps-board'];self.assertFalse(ok);self.assertIn('2 reads in a row',problem)

    def test_the_site_item_ignores_the_board_section(self):
        f=self.live();f.vps['board']['containers']['bigospeedrun-board-board-api-1']['status']='exited'
        report=d.check(f,NOW);self.assertTrue(report['vps-deploy'][0]);self.assertFalse(report['vps-board'][0])

if __name__=='__main__':unittest.main()
