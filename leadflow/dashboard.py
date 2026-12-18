"""Local demonstration UI. Each request uses an isolated synthetic CRM."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from .cases import cases
from .core import Workflow

HTML = Path(__file__).with_name("dashboard.html")

def run_case(name):
    index = {"hot": 0, "warm": 30, "cold": 10, "adversarial": 23}[name]
    case = cases()[index]
    wf = Workflow()
    result = wf.process(case["payload"])
    wf.deliver()
    booking = wf.book(result["id"], "2030-01-15T10:00:00Z") if name == "hot" else None
    data = case["payload"]["data"]
    out = [dict(r) for r in wf.db.execute("SELECT body,state FROM outbox")]
    history = [{"kind": r["kind"], "detail": json.loads(r["detail"])} for r in
               wf.db.execute("SELECT kind,detail FROM activity ORDER BY id") if r["kind"] != "input"]
    return {"source": case["payload"]["source"], "message": data.get("text",data.get("message")),
            "decision": result, "fields": wf.fields(result["id"]), "outbox": out,
            "booking": booking, "history": history, "replay": wf.process(case["payload"])["route"]}

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def do_GET(self):
        if self.path != "/":
            self.send_error(404)
            return
        body = HTML.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type","text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)
    def do_POST(self):
        try:
            name = self.path.removeprefix("/run/")
            body = json.dumps(run_case(name)).encode()
            self.send_response(200)
            self.send_header("Content-Type","application/json")
            self.end_headers()
            self.wfile.write(body)
        except KeyError:
            self.send_error(404)

if __name__ == "__main__":
    print("Dashboard: http://127.0.0.1:8765", flush=True)
    HTTPServer(("127.0.0.1",8765), Handler).serve_forever()
