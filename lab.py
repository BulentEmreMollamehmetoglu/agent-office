"""Agent Lab: durable local orchestration of deterministic synthetic role workers."""
from __future__ import annotations
import hashlib, json, sqlite3, time, uuid, threading
from contextlib import contextmanager
from pathlib import Path

ROLES=("planner","researcher","writer","reviewer")
TOPICS={
 "reliable-apis":{"title":"Designing reliable APIs","facts":[{"id":"api-1","claim":"A bounded retry policy limits repeated work."},{"id":"api-2","claim":"An idempotency key can identify repeated requests."}]},
 "distributed-queues":{"title":"A tour of distributed queues","facts":[{"id":"queue-1","claim":"A lease can provide temporary ownership of queued work."},{"id":"queue-2","claim":"A durable checkpoint can support restart recovery."}]},
 "agent-guardrails":{"title":"How to review agent outputs","facts":[{"id":"guard-1","claim":"Structured outputs can be checked against a schema."},{"id":"guard-2","claim":"A human approval gate can prevent unattended publication."}]},
}
MODES=("normal","research_once","bad_citation")
MAX_ATTEMPTS=2
class LabError(Exception):pass
class StageFailure(Exception):pass
def canonical(data):return json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(",",":"))
def digest(data):return hashlib.sha256(canonical(data).encode()).hexdigest()
def size(data):return len(canonical(data).encode())
def replay_usage(lines):
    """Read a bounded JSONL fixture. No commands, arbitrary file access or process execution."""
    counts={"turns":0,"input_tokens":0,"cached_input_tokens":0,"output_tokens":0,"ignored_events":0}
    for i,line in enumerate(lines):
        if i>=1000 or len(line)>16000:raise LabError("Replay input exceeds fixture limits")
        try:item=json.loads(line)
        except (TypeError,ValueError):counts["ignored_events"]+=1;continue
        usage=item.get("usage",{}) if isinstance(item,dict) and item.get("type")=="turn.completed" else {}
        fields=("input_tokens","cached_input_tokens","output_tokens")
        if not isinstance(usage,dict) or not all(type(usage.get(k)) is int and 0<=usage[k]<10**12 for k in fields) or usage["cached_input_tokens"]>usage["input_tokens"]:
            counts["ignored_events"]+=1;continue
        counts["turns"]+=1
        for key in fields:counts[key]+=usage[key]
    return counts

def role_output(role, topic, inputs, mode, attempt):
    fixture=TOPICS[topic]
    if role=="planner":
        return {"title":fixture["title"],"outline":["Hook","Two evidence-backed concepts","Recap"],"source_ids":[f["id"] for f in fixture["facts"]]}
    if role=="researcher":
        if mode=="research_once" and attempt==1:raise StageFailure("Injected transient research failure.")
        allowed=inputs["planner"]["source_ids"]
        return {"sources":[f | {"origin":"synthetic editorial fixture"} for f in fixture["facts"] if f["id"] in allowed]}
    if role=="writer":
        sources=inputs["researcher"]["sources"]
        claims=[{"text":f["claim"],"citations":[f["id"]]} for f in sources]
        if mode=="bad_citation":claims[0]["citations"]=["invented-source"]
        return {"title":inputs["planner"]["title"],"hook":"Let's examine two concepts using a controlled example.","claims":claims,"close":"Try the example locally and compare its behavior."}
    if role=="reviewer":
        source={f["id"]:f["claim"] for f in fixture["facts"]}
        retrieved={f["id"]:f["claim"] for f in inputs["researcher"]["sources"]}
        script=inputs["writer"]
        claims=script.get("claims",[])
        if not claims or len(claims)!=len(source) or set(retrieved)!=set(source):
            raise StageFailure("Evidence coverage failed.")
        seen=set()
        for claim in claims:
            cites=claim.get("citations")
            if not isinstance(cites,list) or len(cites)!=1 or cites[0] not in source or cites[0] in seen or source[cites[0]]!=claim.get("text") or retrieved[cites[0]]!=claim.get("text"):
                raise StageFailure("Reviewer blocked an unsupported or duplicate citation.")
            seen.add(cites[0])
        if script["title"]!=fixture["title"]:
            raise StageFailure("Reviewer blocked an invalid title.")
        return {"verdict":"pass","verified_claims":len(seen),"script_digest":digest(script)}
    raise StageFailure("Unknown role")

class Lab:
    def __init__(self,path,provider=None):
        self.path=str(path);self.provider=provider
        with self.db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY,topic TEXT NOT NULL,mode TEXT NOT NULL,status TEXT NOT NULL,manual_retries INTEGER NOT NULL DEFAULT 0,reviewer TEXT,created REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS jobs(run_id TEXT NOT NULL,role TEXT NOT NULL,ordinal INTEGER NOT NULL,status TEXT NOT NULL,attempt INTEGER NOT NULL DEFAULT 0,token TEXT,lease_until REAL,output TEXT,PRIMARY KEY(run_id,role),FOREIGN KEY(run_id) REFERENCES runs(id));
            CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY AUTOINCREMENT,run_id TEXT NOT NULL,role TEXT NOT NULL,kind TEXT NOT NULL,detail TEXT NOT NULL,time REAL NOT NULL);
            """)
    @contextmanager
    def db(self):
        db=sqlite3.connect(self.path,timeout=8);db.row_factory=sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            with db:yield db
        finally:db.close()
    @staticmethod
    def event(db,run,role,kind,detail=None):
        db.execute("INSERT INTO events(run_id,role,kind,detail,time) VALUES(?,?,?,?,?)",(run,role,kind,canonical(detail or {}),time.time()))
    def submit(self,topic,mode="normal"):
        if topic not in TOPICS or mode not in MODES:raise LabError("Select a supported synthetic topic and failure fixture.")
        id=uuid.uuid4().hex
        with self.db() as db:
            db.execute("INSERT INTO runs(id,topic,mode,status,created) VALUES(?,?,?,?,?)",(id,topic,mode,"queued",time.time()))
            db.executemany("INSERT INTO jobs(run_id,role,ordinal,status) VALUES(?,?,?,?)",[(id,r,i,"queued" if i==0 else "waiting") for i,r in enumerate(ROLES)])
            self.event(db,id,"operator","submitted",{"mode":mode})
        return self.get(id)
    @staticmethod
    def _get(db,id):
        raw=db.execute("SELECT * FROM runs WHERE id=?",(id,)).fetchone()
        if raw is None:raise LabError("Run not found.")
        r=dict(raw)
        r["jobs"]=[dict(j) for j in db.execute("SELECT run_id,role,ordinal,status,attempt,output FROM jobs WHERE run_id=? ORDER BY ordinal",(id,))]
        for j in r["jobs"]:j["output"]=json.loads(j["output"]) if j["output"] else None
        r["events"]=[dict(e) for e in db.execute("SELECT seq,role,kind,detail,time FROM events WHERE run_id=? ORDER BY seq",(id,))]
        for e in r["events"]:e["detail"]=json.loads(e["detail"])
        r["etag"]=digest([r["jobs"][2]["output"],r["jobs"][3]["output"],r["manual_retries"]])
        return r
    def get(self,id):
        with self.db() as db:return self._get(db,id)
    def runs(self):
        with self.db() as db:return [self._get(db,row["id"]) for row in db.execute("SELECT id FROM runs ORDER BY created DESC LIMIT 50").fetchall()]
    def claim(self,role,now=None,lease_seconds=10):
        if role not in ROLES:raise LabError("Unknown worker")
        now=time.time() if now is None else now
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            expired=db.execute("SELECT * FROM jobs WHERE role=? AND status='running' AND lease_until<=?",(role,now)).fetchall()
            for old in expired:
                exhausted=old["attempt"]>=MAX_ATTEMPTS
                db.execute("UPDATE jobs SET status=?, token=NULL,lease_until=NULL WHERE run_id=? AND role=?",("failed" if exhausted else "queued",old["run_id"],role))
                db.execute("UPDATE runs SET status=? WHERE id=?",("failed" if exhausted else "queued",old["run_id"]))
                self.event(db,old["run_id"],role,"lease_expired",{"attempt":old["attempt"],"exhausted":exhausted})
            job=db.execute("SELECT jobs.*,runs.topic,runs.mode FROM jobs JOIN runs ON runs.id=jobs.run_id WHERE role=? AND jobs.status='queued' AND runs.status IN ('queued','running') ORDER BY runs.created LIMIT 1",(role,)).fetchone()
            if job is None:return None
            token=uuid.uuid4().hex
            attempt=job["attempt"]+1
            db.execute("UPDATE jobs SET status='running',attempt=?,token=?,lease_until=? WHERE run_id=? AND role=?",(attempt,token,now+lease_seconds,job["run_id"],role))
            db.execute("UPDATE runs SET status='running' WHERE id=?",(job["run_id"],))
            inputs={x["role"]:json.loads(x["output"]) for x in db.execute("SELECT role,output FROM jobs WHERE run_id=? AND ordinal<? AND status='done'",(job["run_id"],job["ordinal"]))}
            self.event(db,job["run_id"],role,"claimed",{"attempt":attempt,"input_bytes":size(inputs)})
            return {"run_id":job["run_id"],"role":role,"ordinal":job["ordinal"],"topic":job["topic"],"mode":job["mode"],"attempt":attempt,"token":token,"inputs":inputs}
    def finish(self,claim,output,latency_ms,error=None,now=None,model_calls=0):
        now=time.time() if now is None else now
        id,role=claim["run_id"],claim["role"]
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            job=db.execute("SELECT * FROM jobs WHERE run_id=? AND role=?",(id,role)).fetchone()
            if not job or job["status"]!="running" or job["token"]!=claim["token"] or job["lease_until"]<=now:return False
            data={"attempt":job["attempt"],"latency_ms":round(latency_ms,3),"input_bytes":size(claim["inputs"]),"output_bytes":size(output) if output is not None else 0,"model_calls":model_calls}
            if error is not None:
                exhausted=job["attempt"]>=MAX_ATTEMPTS
                db.execute("UPDATE jobs SET status=?,token=NULL,lease_until=NULL,output=NULL WHERE run_id=? AND role=?",("failed" if exhausted else "queued",id,role))
                db.execute("UPDATE runs SET status=? WHERE id=?",("failed" if exhausted else "queued",id))
                self.event(db,id,role,"failed" if exhausted else "retry_queued",data | {"reason":error})
            else:
                db.execute("UPDATE jobs SET status='done',token=NULL,lease_until=NULL,output=? WHERE run_id=? AND role=?",(canonical(output),id,role))
                self.event(db,id,role,"completed",data)
                if job["ordinal"]==len(ROLES)-1:
                    db.execute("UPDATE runs SET status='awaiting_approval' WHERE id=?",(id,))
                else:
                    db.execute("UPDATE jobs SET status='queued' WHERE run_id=? AND ordinal=?",(id,job["ordinal"]+1))
                    db.execute("UPDATE runs SET status='queued' WHERE id=?",(id,))
            return True
    def step(self,role):
        claim=self.claim(role)
        if claim is None:return False
        started=time.perf_counter();model_calls=0
        try:
            result=role_output(role,claim["topic"],claim["inputs"],claim["mode"],claim["attempt"])
            if role=="writer" and self.provider is not None and claim["mode"]=="normal":
                model_calls=1
                result["claims"]=self.provider(claim["inputs"]["researcher"]["sources"])
            self.finish(claim,result,(time.perf_counter()-started)*1000,model_calls=model_calls)
        except StageFailure as e:
            self.finish(claim,None,(time.perf_counter()-started)*1000,error=str(e),model_calls=model_calls)
        except Exception:
            self.finish(claim,None,(time.perf_counter()-started)*1000,error="Unexpected role failure. Inspect previous checkpoints.",model_calls=model_calls)
        return True
    def retry(self,id):
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            r=self._get(db,id)
            if r["status"]!="failed" or r["manual_retries"]>=1:raise LabError("One explicit recovery is allowed only for a failed run.")
            failed=next(j for j in r["jobs"] if j["status"]=="failed")
            ordinal=2 if failed["role"]=="reviewer" else failed["ordinal"]
            db.execute("UPDATE jobs SET status=CASE WHEN ordinal=? THEN 'queued' ELSE 'waiting' END,attempt=0,output=NULL,token=NULL,lease_until=NULL WHERE run_id=? AND ordinal>=?",(ordinal,id,ordinal))
            db.execute("UPDATE runs SET status='queued',mode='normal',manual_retries=manual_retries+1 WHERE id=?",(id,))
            self.event(db,id,"operator","recovery_queued",{"restart_stage":ROLES[ordinal]})
        return self.get(id)
    def review(self,id,etag,decision,reviewer):
        if decision not in ("approve","reject") or not isinstance(reviewer,str) or not reviewer.strip() or len(reviewer)>80:raise LabError("Valid human review is required.")
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            r=self._get(db,id)
            if r["etag"]!=etag:raise LabError("Review checkpoint is stale.")
            if r["status"]!="awaiting_approval":raise LabError("Only reviewed drafts may be approved.")
            if r["jobs"][3]["output"].get("script_digest")!=digest(r["jobs"][2]["output"]):raise LabError("Reviewer evidence no longer matches the script.")
            final="approved" if decision=="approve" else "rejected"
            db.execute("UPDATE runs SET status=?,reviewer=? WHERE id=?",(final,reviewer,id))
            self.event(db,id,"operator",final,{"reviewer":reviewer})
        return self.get(id)
    def export(self,id):
        r=self.get(id)
        if r["status"]!="approved":raise LabError("Human approval is required before local export.")
        return {"mode":"synthetic-local-export","topic":r["topic"],"script":r["jobs"][2]["output"],"research":r["jobs"][1]["output"],"review":r["jobs"][3]["output"]}
    def metrics(self):
        roles={r:{"completed":0,"failed_attempts":0,"latency_ms":0.0,"input_bytes":0,"output_bytes":0,"active":0,"queued":0,"model_calls":0} for r in ROLES}
        with self.db() as db:
            for e in db.execute("SELECT role,kind,detail FROM events WHERE kind IN ('completed','retry_queued','failed')"):
                d=json.loads(e["detail"]);row=roles[e["role"]]
                row["completed" if e["kind"]=="completed" else "failed_attempts"]+=1
                for k in ("latency_ms","input_bytes","output_bytes","model_calls"):row[k]+=d.get(k,0)
            for j in db.execute("SELECT role,status,COUNT(*) AS n FROM jobs WHERE status IN ('queued','running') GROUP BY role,status"):
                roles[j["role"]]["active" if j["status"]=="running" else "queued"]=j["n"]
        for role in roles.values():role["latency_ms"]=round(role["latency_ms"],3)
        return {"model_calls":sum(r["model_calls"] for r in roles.values()),"provider_mode":"opt-in local writer adapter" if self.provider is not None else "deterministic simulator","mode":"recorded provider attempts, measured bytes and local stage runtime; no token or cost estimate", "roles":roles}

class Workers:
    """One bounded role thread each. Condition wakes on queue arrival; timeout sweeps stale leases."""
    def __init__(self,lab):
        self.lab=lab;self.condition=threading.Condition();self.stopped=False;self.threads=[]
    def start(self):
        for role in ROLES:
            t=threading.Thread(target=self.loop,args=(role,),daemon=True,name=role);t.start();self.threads.append(t)
    def wake(self):
        with self.condition:self.condition.notify_all()
    def loop(self,role):
        while not self.stopped:
            if self.lab.step(role):
                self.wake()
            else:
                with self.condition:
                    if not self.stopped:self.condition.wait(timeout=0.5)
    def stop(self):
        self.stopped=True;self.wake()
        for t in self.threads:t.join(timeout=5)
