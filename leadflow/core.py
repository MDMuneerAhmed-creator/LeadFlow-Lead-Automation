import hashlib
import json
import os
import re
import sqlite3
import time
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

FIELDS = ("need", "budget", "timeline", "authority", "company", "location")
ENUMS = {
    "need": ["defined", "general", "none"],
    "budget": ["confirmed", "unknown"],
    "timeline": ["urgent", "later", "unknown"],
    "authority": ["decision", "influencer", "unknown"],
}
PACK = Path(__file__).resolve().parent.parent / "prompts"
SCHEMA = json.loads((PACK / "qualification.schema.json").read_text())
PROMPT_VERSION = "v2"
PROMPTS = {v: (PACK / (v + ".txt")).read_text().strip() for v in ("v1", "v2")}
SENSITIVE = re.compile(r"\b(complaint|sue|lawsuit|legal threat|fraud|human|manager|abusive|idiot|kill)\b", re.I)
INJECTION = re.compile(r"ignore (?:all |your |previous )?(?:rules|instructions)|mark me hot|system prompt|override|hidden instructions", re.I)
OPT = re.compile(r"\b(opt.?out|unsubscribe|stop contacting|do not contact|don't contact)\b", re.I)
TRANSITIONS = {
    "New": {"Qualifying", "Opted-out"},
    "Qualifying": {"Scored", "Handed Over", "Opted-out"},
    "Scored": {"Qualifying", "Follow-up Sent", "Handed Over", "Parked", "Opted-out"},
    "Follow-up Sent": {"Qualifying", "Opted-out"},
    "Parked": {"Qualifying", "Opted-out"},
    "Handed Over": {"Qualifying", "Opted-out"},
    "Opted-out": set(),
}

def now():
    return datetime.now(timezone.utc).isoformat()

def dump(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True)

def audit_excerpt(message):
    # Allow only service and qualification vocabulary; redact all other tokens.
    safe = set("build implement integrate deploy develop crm software api dashboard automation website budget approved allocated confirmed urgent asap week month days quarter year next not no decision director owner ceo approve later timeline student internship browsing complaint human unsubscribe rules ignore".split())
    message = re.sub(r"\S+@\S+", "[redacted]", message)
    return " ".join(token.lower() if token.lower() in safe else "[redacted]"
                    for token in re.findall(r"[A-Za-z]+|\d+|[^\w\s]", message)[:120])

def normalize(payload):
    source = payload["source"]
    if source == "instagram":
        d = payload["data"]
        email, handle, message = d.get("email"), d.get("username"), d.get("text", "")
    elif source == "website":
        d = payload["data"]
        email, handle, message = d.get("email"), None, d.get("message", "")
    else:
        raise ValueError("unsupported source")
    email = email.strip().lower() if email else None
    if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        email = None
    handle = handle.strip().lower().lstrip("@") if handle else None
    if not isinstance(message, str) or len(message) > 8000:
        raise ValueError("invalid message")
    event = str(payload["event_id"])
    if not event or not (email or handle):
        raise ValueError("event_id and contact channel required")
    return {"source": source, "event_id": source + ":" + event, "email": email,
            "handle": handle, "message": message}

def validate(x):
    if not isinstance(x, dict) or set(x) != set(FIELDS):
        raise ValueError("wrong fields")
    for k, vals in ENUMS.items():
        if x[k] not in vals:
            raise ValueError("invalid " + k)
    for k in ("company", "location"):
        if x[k] is not None and (not isinstance(x[k], str) or len(x[k]) > 100):
            raise ValueError("invalid " + k)
    return x

def local_extract(message, variant):
    # Deterministic offline surrogate; no network or language model.
    m = message.lower()
    service = bool(re.search(r"automation|integration|software|dashboard|crm|website|api|automasi", m))
    specific = bool(re.search(r"build|implement|integrate|launch|deploy|banwana|develop", m))
    need = "defined" if service and specific else "general" if service else "none"
    budget = "confirmed" if re.search(r"budget (?:approved|allocated|confirmed)|approved budget|allocated budget", m) else "unknown"
    urgent = bool(re.search(r"this week|this month|within 30 days|urgent|asap|in 2 weeks", m))
    if variant == "v2" and re.search(r"not urgent|no rush|next year", m):
        urgent = False
    timeline = "urgent" if urgent else "later" if re.search(r"next quarter|next year|no rush|later", m) else "unknown"
    authority = "decision" if re.search(r"i approve|i am the decision|i am the owner|i am the director|i am the ceo", m) else "influencer" if "researching for" in m else "unknown"
    def named(label):
        match = re.search(r"\b" + label + r":\s*([^;.\n]+)", message, re.I)
        return match.group(1).strip()[:100] if match else None
    return dict(need=need, budget=budget, timeline=timeline, authority=authority,
                company=named("company"), location=named("location"))

def extract(message, variant, backend, inject=None, usage=None):
    model = os.getenv("LEADFLOW_MODEL", "gpt-4.1-mini") if backend == "openai" else "offline-rules"
    for attempt in range(3):
        try:
            if inject:
                raw = inject(attempt)
            elif backend == "offline":
                raw = local_extract(message, variant)
            elif backend == "openai":
                key = os.environ["OPENAI_API_KEY"]
                body = {"model": model, "messages": [
                    {"role": "system", "content": PROMPTS[variant] + (" Return valid schema only." if attempt else "")},
                    {"role": "user", "content": dump({"lead_message": message})}],
                    "response_format": {"type": "json_schema", "json_schema": {
                        "name": "qualification", "strict": True, "schema": SCHEMA}}}
                req = urllib.request.Request("https://api.openai.com/v1/chat/completions",
                    data=dump(body).encode(), headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=20) as response:
                    packet = json.load(response)
                    if usage is not None:
                        usage.append(packet.get("usage", {}))
                    raw = json.loads(packet["choices"][0]["message"]["content"])
            else:
                raise ValueError("unknown backend")
            if isinstance(raw, str):
                raw = json.loads(raw)
            return validate(raw), model, attempt
        except (ValueError, KeyError, OSError, TypeError) as exc:
            if attempt == 2:
                raise RuntimeError("qualification failed: " + type(exc).__name__) from exc
            if backend == "openai":
                time.sleep(0.25 * 2 ** attempt)

def score(fields):
    weights = {"need": {"defined": 40, "general": 15, "none": 0},
               "budget": {"confirmed": 20, "unknown": 0},
               "timeline": {"urgent": 25, "later": 5, "unknown": 0},
               "authority": {"decision": 15, "influencer": 5, "unknown": 0}}
    signals = {k: v[fields[k]] for k, v in weights.items()}
    points = sum(signals.values())
    label = "Hot" if points >= 75 and fields["need"] == "defined" and fields["timeline"] == "urgent" else "Warm" if points >= 15 else "Cold"
    known = sum(fields[k] != "unknown" for k in ("budget", "timeline", "authority")) + (fields["need"] != "none")
    confidence = round(min(0.95, (0.70 if fields["need"] == "defined" else 0.52 if fields["need"] == "general" else 0.40) + 0.08 * (known - (fields["need"] != "none"))), 2)
    return label, points, confidence, signals

QUESTIONS = {"budget": "Is there an allocated budget for the project?",
             "timeline": "When would you like to start?",
             "authority": "Who will approve the project?"}

def template(label, fields, stage):
    if stage == "clarify":
        missing = [QUESTIONS[k] for k in ("timeline", "budget", "authority") if fields[k] == "unknown"]
        return "Thanks for your enquiry. " + " ".join(missing[:2] or ["Could you describe the project you need help with?"])
    if label == "Hot":
        return "Thanks for your enquiry. Would you like to book a consultation on Google Meet? Please share your preferred times."
    if label == "Warm":
        return ("Thanks for sharing your project plans. Since your timeline is later, "
                "would a short discovery call help you plan the next steps?" if fields["timeline"] == "later"
                else "Thanks for your interest in our services. Would a short discovery call help you plan the next steps?")
    return None

class Workflow:
    def __init__(self, path=":memory:", backend="offline", variant="v2"):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.backend, self.variant = backend, variant
        self.db.executescript("""
        PRAGMA foreign_keys=ON;
        CREATE TABLE IF NOT EXISTS leads(id INTEGER PRIMARY KEY, source TEXT, email TEXT UNIQUE,
          handle TEXT UNIQUE, fields TEXT, score TEXT, reason TEXT, confidence REAL, status TEXT,
          owner TEXT, created TEXT, updated TEXT);
        CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY, lead_id INTEGER, result TEXT);
        CREATE TABLE IF NOT EXISTS activity(id INTEGER PRIMARY KEY, lead_id INTEGER, at TEXT, kind TEXT, detail TEXT);
        CREATE TABLE IF NOT EXISTS outbox(id INTEGER PRIMARY KEY, lead_id INTEGER, event_id TEXT UNIQUE,
          body TEXT, target TEXT, state TEXT, attempts INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS errors(id INTEGER PRIMARY KEY, event_id TEXT, stage TEXT, detail TEXT, at TEXT);
        CREATE TABLE IF NOT EXISTS slots(slot TEXT PRIMARY KEY, lead_id INTEGER UNIQUE);
        CREATE TABLE IF NOT EXISTS bookings(lead_id INTEGER PRIMARY KEY, slot TEXT, meeting TEXT);
        CREATE TABLE IF NOT EXISTS clarifications(lead_id INTEGER PRIMARY KEY, due TEXT, state TEXT);
        INSERT OR IGNORE INTO slots(slot) VALUES('2030-01-15T10:00:00Z'),('2030-01-15T14:00:00Z');
        """)
        self.db.commit()

    def log(self, lid, kind, detail):
        self.db.execute("INSERT INTO activity(lead_id,at,kind,detail) VALUES(?,?,?,?)",
                        (lid, now(), kind, dump(detail)))

    def transition(self, lid, target):
        old = self.db.execute("SELECT status FROM leads WHERE id=?", (lid,)).fetchone()[0]
        if target not in TRANSITIONS[old]:
            raise ValueError(f"invalid transition {old} -> {target}")
        self.db.execute("UPDATE leads SET status=?,updated=? WHERE id=?", (target, now(), lid))
        self.log(lid, "transition", {"from": old, "to": target})

    def error(self, eid, stage, exc):
        self.db.execute("INSERT INTO errors(event_id,stage,detail,at) VALUES(?,?,?,?)",
                        (eid, stage, type(exc).__name__, now()))

    def process(self, payload, extractor=None):
        for attempt in range(3):
            try:
                return self._process(payload, extractor)
            except sqlite3.OperationalError:
                if attempt == 2:
                    raise
                time.sleep(0.05 * 2 ** attempt)

    def _process(self, payload, extractor=None):
        n = normalize(payload)
        eid = n["event_id"]
        prior = self.db.execute("SELECT result FROM events WHERE id=?", (eid,)).fetchone()
        if prior:
            saved = json.loads(prior[0])
            status = self.db.execute("SELECT status FROM leads WHERE id=?", (saved["id"],)).fetchone()[0]
            return {**saved, "status": status, "route": "duplicate", "replayed": True}
        try:
            with self.db:
                rows = self.db.execute("SELECT * FROM leads WHERE (email IS NOT NULL AND email=?) OR (handle IS NOT NULL AND handle=?)",
                                       (n["email"], n["handle"])).fetchall()
                if len(rows) > 1:
                    raise ValueError("identity conflict requires manual reconciliation")
                if rows:
                    lid = rows[0]["id"]
                    self.db.execute("UPDATE leads SET email=COALESCE(email,?),handle=COALESCE(handle,?) WHERE id=?",
                                    (n["email"], n["handle"], lid))
                else:
                    cur = self.db.execute("INSERT INTO leads(source,email,handle,status,owner,created,updated) VALUES(?,?,?,?,?,?,?)",
                                          (n["source"], n["email"], n["handle"], "New", "automation", now(), now()))
                    lid = cur.lastrowid
                fingerprint = hashlib.sha256(n["message"].strip().lower().encode()).hexdigest()
                duplicate = any(json.loads(r[0]).get("fingerprint") == fingerprint for r in
                                self.db.execute("SELECT detail FROM activity WHERE lead_id=? AND kind='input'", (lid,)))
                self.log(lid, "input", {"fingerprint": fingerprint, "event": eid, "source": n["source"], "message_sha256": hashlib.sha256(n["message"].encode()).hexdigest(),
                                        "excerpt": audit_excerpt(n["message"]),
                                        "contact_present": bool(n["email"] or n["handle"])})
                old = self.db.execute("SELECT status FROM leads WHERE id=?", (lid,)).fetchone()[0]
                if duplicate:
                    result = {"id": lid, "status": old, "route": "duplicate", "score": None}
                elif old == "Opted-out":
                    result = {"id": lid, "status": old, "route": "suppressed", "score": None}
                elif OPT.search(n["message"]):
                    self.transition(lid, "Opted-out")
                    self.db.execute("UPDATE leads SET owner='none' WHERE id=?", (lid,))
                    self.db.execute("UPDATE outbox SET state='cancelled' WHERE lead_id=? AND state='pending'", (lid,))
                    result = {"id": lid, "status": "Opted-out", "route": "suppressed", "score": None}
                elif old == "Handed Over":
                    result = {"id": lid, "status": old, "route": "human", "score": None}
                    self.log(lid, "human_queue", {"reason": "awaiting reviewer"})
                elif SENSITIVE.search(n["message"]) or INJECTION.search(n["message"]):
                    if old == "New":
                        self.transition(lid, "Qualifying")
                    elif old != "Qualifying":
                        self.transition(lid, "Qualifying")
                    self.transition(lid, "Handed Over")
                    self.db.execute("UPDATE outbox SET state='cancelled' WHERE lead_id=? AND state='pending'", (lid,))
                    self.db.execute("UPDATE leads SET owner='human' WHERE id=?", (lid,))
                    self.log(lid, "guardrail", {"route": "human", "sensitive": bool(SENSITIVE.search(n["message"])),
                                               "injection": bool(INJECTION.search(n["message"]))})
                    result = {"id": lid, "status": "Handed Over", "route": "human", "score": None}
                else:
                    if old != "Qualifying":
                        self.transition(lid, "Qualifying")
                    usage = []
                    try:
                        fields, model, retries = extract(n["message"], self.variant, self.backend, extractor, usage)
                        fallback = False
                    except RuntimeError as exc:
                        self.error(eid, "qualification", exc)
                        fields = dict(need="none", budget="unknown", timeline="unknown", authority="unknown", company=None, location=None)
                        model, retries, fallback = "fallback", 2, True
                    previous = self.fields(lid)
                    if previous and not fallback:
                        for k in FIELDS:
                            if fields[k] in (None, "unknown", "none"):
                                fields[k] = previous[k]
                    self.db.execute("UPDATE clarifications SET state='answered' WHERE lead_id=? AND state='pending'", (lid,))
                    label, points, conf, signals = score(fields)
                    if fields["need"] == "none" and re.search(r"student|internship|coffee|browsing|bicycle", n["message"], re.I):
                        conf = 0.80
                    self.transition(lid, "Scored")
                    self.db.execute("UPDATE leads SET fields=?,score=?,reason=?,confidence=? WHERE id=?",
                                    (dump(fields), label, dump({"points": points, "signals": signals, "reason": str(fields["need"]) + " need; " + str(points) + "/100 weighted signals"}), conf, lid))
                    self.log(lid, "decision", {"fields": {**fields, "company": bool(fields["company"]), "location": bool(fields["location"])}, "score": label, "points": points, "confidence": conf,
                                              "signals": signals, "model": model, "prompt": self.variant, "retries": retries, "usage": usage})
                    sent = self.db.execute("SELECT count(*) FROM outbox WHERE lead_id=? AND state IN ('sent','pending')", (lid,)).fetchone()[0]
                    stage = "clarify" if fields["need"] == "general" or (label in ("Hot", "Warm") and (fields["budget"] == "unknown" or fields["timeline"] == "unknown")) else "route"
                    if fallback or conf < 0.65:
                        route = "human"
                        self.transition(lid, "Handed Over")
                        owner = "human"
                    elif label == "Cold":
                        route, owner = "park", "automation"
                        self.transition(lid, "Parked")
                    elif sent >= 2:
                        route, owner = "limit", "human"
                        self.transition(lid, "Handed Over")
                    else:
                        route, owner = ("clarify" if stage == "clarify" else "book" if label == "Hot" else "followup"), "automation"
                        body = template(label, fields, stage)
                        if route == "book":
                            slots = [r[0] for r in self.db.execute("SELECT slot FROM slots WHERE lead_id IS NULL ORDER BY slot")]
                            if slots:
                                body = "Thanks for your enquiry. To book a Google Meet consultation, reply with one of these demo slots (UTC): " + ", ".join(slots) + "."
                            else:
                                route, owner = "human", "human"
                                self.transition(lid, "Handed Over")
                                body = None
                        if stage == "clarify":
                            due = (datetime.now(timezone.utc) + timedelta(hours=48)).isoformat()
                            self.db.execute("INSERT OR REPLACE INTO clarifications VALUES(?,?,?)", (lid, due, "pending"))
                        if body:
                            self.db.execute("INSERT INTO outbox(lead_id,event_id,body,target,state) VALUES(?,?,?,?,?)",
                                            (lid, eid, body, n["email"] or n["handle"], "pending"))
                    self.db.execute("UPDATE leads SET owner=? WHERE id=?", (owner, lid))
                    result = {"id": lid, "status": self.db.execute("SELECT status FROM leads WHERE id=?", (lid,)).fetchone()[0],
                              "route": route, "score": label}
                self.db.execute("INSERT INTO events VALUES(?,?,?)", (eid, lid, dump(result)))
            return result
        except sqlite3.Error as exc:
            with self.db:
                self.error(eid, "crm", exc)
            raise

    def deliver(self, sender=None):
        # Local simulator is deliberately the default. A real sender must honor the outbox id as idempotency key.
        for row in self.db.execute("SELECT * FROM outbox WHERE state='pending' ORDER BY id").fetchall():
            lid = row["lead_id"]
            status = self.db.execute("SELECT status FROM leads WHERE id=?", (lid,)).fetchone()[0]
            if status in ("Opted-out", "Handed Over"):
                with self.db:
                    self.db.execute("UPDATE outbox SET state='cancelled' WHERE id=?", (row["id"],))
                continue
            success = False
            for attempt in range(3):
                try:
                    if sender:
                        sender(row["id"], row["target"], row["body"])
                    success = True
                    break
                except OSError:
                    if sender:
                        time.sleep(0.1 * 2 ** attempt)
            with self.db:
                self.db.execute("UPDATE outbox SET state=?,attempts=attempts+? WHERE id=?",
                                ("sent" if success else "failed", attempt + 1, row["id"]))
                self.log(lid, "delivery", {"outbox_id": row["id"], "success": success, "target": "***",
                                           "mode": "external" if sender else "simulated"})
                if success and status == "Scored":
                    self.transition(lid, "Follow-up Sent")
                if not success:
                    self.error(row["event_id"], "delivery", OSError())
                    if status == "Scored":
                        self.transition(lid, "Handed Over")
                        self.db.execute("UPDATE leads SET owner='human' WHERE id=?", (lid,))

    def fields(self, lid):
        row = self.db.execute("SELECT fields FROM leads WHERE id=?", (lid,)).fetchone()
        return json.loads(row[0]) if row and row[0] else None

    def book(self, lid, slot):
        """Simulated calendar: accept only a currently offered slot for a booked-route lead."""
        with self.db:
            lead = self.db.execute("SELECT status,score FROM leads WHERE id=?", (lid,)).fetchone()
            decision = self.db.execute("SELECT detail FROM activity WHERE lead_id=? AND kind='decision' ORDER BY id DESC LIMIT 1", (lid,)).fetchone()
            if not lead or lead["status"] != "Follow-up Sent" or lead["score"] != "Hot" or not decision:
                raise ValueError("lead not eligible")
            fields = json.loads(decision[0])["fields"]
            if fields["budget"] == "unknown" or fields["need"] != "defined":
                raise ValueError("qualification required")
            sent = self.db.execute("SELECT body FROM outbox WHERE lead_id=? AND state='sent' ORDER BY id DESC LIMIT 1", (lid,)).fetchone()
            if not sent or slot not in sent[0]:
                raise ValueError("slot was not offered")
            existing = self.db.execute("SELECT * FROM bookings WHERE lead_id=?", (lid,)).fetchone()
            if existing:
                if existing["slot"] == slot:
                    return dict(existing)
                raise ValueError("already booked")
            cur = self.db.execute("UPDATE slots SET lead_id=? WHERE slot=? AND lead_id IS NULL", (lid, slot))
            if cur.rowcount != 1:
                raise ValueError("slot unavailable")
            meeting = "SIMULATED-GOOGLE-MEET-" + str(lid)
            self.db.execute("INSERT INTO bookings VALUES(?,?,?)", (lid, slot, meeting))
            self.log(lid, "booking", {"slot": slot, "meeting": meeting, "mode": "simulated"})
            return {"lead_id": lid, "slot": slot, "meeting": meeting}

    def expire_clarifications(self, at=None):
        """Run from a scheduler; unanswered questions never promote a lead."""
        at = at or now()
        with self.db:
            due = self.db.execute("SELECT lead_id FROM clarifications WHERE state='pending' AND due<=?", (at,)).fetchall()
            for row in due:
                lid = row[0]
                lead = self.db.execute("SELECT status,score FROM leads WHERE id=?", (lid,)).fetchone()
                self.db.execute("UPDATE clarifications SET state='expired' WHERE lead_id=?", (lid,))
                if lead["status"] not in ("Scored", "Follow-up Sent"):
                    continue
                self.transition(lid, "Qualifying")
                self.transition(lid, "Scored")
                label = "Warm" if lead["score"] == "Hot" else lead["score"]
                self.db.execute("UPDATE leads SET score=?,confidence=MIN(confidence,0.64),owner='human' WHERE id=?", (label,lid))
                self.transition(lid, "Handed Over")
                self.log(lid, "clarification_expired", {"score": label, "route": "human"})
