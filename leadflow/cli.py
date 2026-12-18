import argparse
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from .core import Workflow, dump
from .cases import cases

def demo(name):
    selected = {"hot": 0, "warm": 30, "cold": 10, "adversarial": 23}[name]
    case = cases()[selected]
    wf = Workflow()
    print("LEADFLOW / " + name.upper() + " / synthetic walkthrough")
    print("Source:", case["payload"]["source"])
    data = case["payload"]["data"]
    print("Message:", data.get("text", data.get("message")))
    result = wf.process(case["payload"])
    print("Decision:", dump(result))
    fields = wf.fields(result["id"])
    if fields:
        print("Qualification:", dump(fields))
    for row in wf.db.execute("SELECT kind,detail FROM activity WHERE kind='decision'"):
        detail = json.loads(row["detail"])
        print("Signals:", dump(detail["signals"]), "Confidence:", detail["confidence"])
        print("Extractor:", detail["model"], "Prompt:", detail["prompt"])
    wf.deliver()
    for row in wf.db.execute("SELECT body,state FROM outbox"):
        print("Simulated message:", row["body"])
        print("Delivery:", row["state"])
    if result["route"] == "book":
        booking = wf.book(result["id"], "2030-01-15T10:00:00Z")
        print("Lead replies: 2030-01-15T10:00:00Z")
        print("Simulated booking:", dump(booking))
    print("Final status:", wf.db.execute("SELECT status FROM leads WHERE id=?", (result["id"],)).fetchone()[0])
    print("Replay:", dump(wf.process(case["payload"])))

def serve(db, port, backend):
    wf = Workflow(db, backend=backend)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args): pass
        def do_POST(self):
            try:
                if self.path not in ("/webhook", "/booking"):
                    self.send_error(404)
                    return
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 20000:
                    raise ValueError("invalid length")
                payload = json.loads(self.rfile.read(size))
                if self.path == "/booking":
                    result = wf.book(int(payload["lead_id"]), payload["slot"])
                else:
                    result = wf.process(payload)
                    wf.deliver()
                body, status = dump(result).encode(), 200
            except (ValueError, KeyError, TypeError):
                body, status = b'{"error":"invalid payload"}', 400
            except Exception:
                body, status = b'{"error":"processing failed; retry same event id"}', 503
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)
    print(f"Local simulator: http://127.0.0.1:{port}/webhook", flush=True)
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()

def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    d = sub.add_parser("demo")
    d.add_argument("case", choices=["hot","warm","cold","adversarial"])
    s = sub.add_parser("serve")
    s.add_argument("--db", default="leadflow.sqlite")
    s.add_argument("--port", type=int, default=8080)
    s.add_argument("--backend", choices=["offline","openai"], default="offline")
    args = parser.parse_args()
    if args.command == "demo": demo(args.case)
    else: serve(args.db,args.port,args.backend)

if __name__ == "__main__": main()
