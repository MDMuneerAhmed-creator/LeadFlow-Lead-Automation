"""Repeatable fault-injection checks for the assignment's reliability requirements."""
import json
from pathlib import Path
from .core import Workflow, local_extract
from .cases import cases

def run():
    checks = {}
    hot = cases()[0]["payload"]
    wf = Workflow()
    attempts = []
    def malformed_then_valid(i):
        attempts.append(i)
        return "{" if i < 2 else local_extract(hot["data"]["text"], "v2")
    r = wf.process(hot, malformed_then_valid)
    checks["malformed_repaired"] = attempts == [0,1,2] and r["score"] == "Hot"

    wf = Workflow()
    def timeout(i): raise TimeoutError()
    r = wf.process(hot, timeout)
    checks["timeout_handover"] = r["route"] == "human" and wf.db.execute(
        "SELECT count(*) FROM errors WHERE stage='qualification'").fetchone()[0] == 1

    wf = Workflow()
    wf.db.execute("CREATE TRIGGER fail_write BEFORE INSERT ON leads BEGIN SELECT * FROM missing_table; END")
    try:
        wf.process(hot)
        failed = False
    except Exception:
        failed = True
    checks["crm_retry_and_queue"] = failed and wf.db.execute(
        "SELECT count(*) FROM errors WHERE stage='crm'").fetchone()[0] == 3

    wf = Workflow()
    r = wf.process(hot)
    calls = []
    def fail_sender(*args):
        calls.append(1)
        raise OSError()
    wf.deliver(fail_sender)
    checks["delivery_retry_and_handover"] = len(calls) == 3 and wf.db.execute(
        "SELECT status FROM leads WHERE id=?", (r["id"],)).fetchone()[0] == "Handed Over" and wf.db.execute(
        "SELECT count(*) FROM errors WHERE stage='delivery'").fetchone()[0] == 1

    wf = Workflow()
    r = wf.process(hot)
    opt = {"source":"website","event_id":"opt","data":{"email":hot["data"]["email"],"message":"Please unsubscribe."}}
    wf.process(opt)
    wf.deliver()
    checks["optout_cancels_pending"] = wf.db.execute(
        "SELECT count(*) FROM outbox WHERE state='sent'").fetchone()[0] == 0
    checks["optout_stays_suppressed"] = wf.process({**hot,"event_id":"later"})["route"] in ("duplicate","suppressed")

    wf = Workflow()
    r = wf.process(cases()[5]["payload"])
    wf.deliver()
    wf.expire_clarifications("9999-01-01T00:00:00+00:00")
    checks["unanswered_handover"] = wf.db.execute(
        "SELECT status FROM leads WHERE id=?", (r["id"],)).fetchone()[0] == "Handed Over"

    wf = Workflow()
    r = wf.process(hot)
    wf.deliver()
    try:
        wf.book(r["id"], "unoffered")
        rejected = False
    except ValueError:
        rejected = True
    checks["unoffered_slot_rejected"] = rejected
    wf.book(r["id"], "2030-01-15T10:00:00Z")
    checks["booking_idempotent"] = wf.book(r["id"], "2030-01-15T10:00:00Z")["lead_id"] == r["id"]
    try:
        wf.transition(r["id"], "New")
        rejected = False
    except ValueError:
        rejected = True
    checks["invalid_transition_rejected"] = rejected
    return checks

if __name__ == "__main__":
    checks = run()
    Path("results").mkdir(exist_ok=True)
    Path("results/reliability.json").write_text(json.dumps(checks, indent=2) + "\n")
    print(json.dumps(checks, indent=2))
    raise SystemExit(0 if all(checks.values()) else 1)
