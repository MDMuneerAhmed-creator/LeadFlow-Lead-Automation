import argparse
import json
import os
import time
from pathlib import Path
from .cases import cases, gold_fields
from .core import Workflow

def run(variant, backend):
    wf = Workflow(backend=backend, variant=variant)
    matrix = {a: {b: 0 for b in ("Hot","Warm","Cold")} for a in ("Hot","Warm","Cold")}
    results, failures = [], []
    usage = []
    routes = fields_ok = fields_total = dup_ok = dup_total = 0
    started = time.perf_counter()
    for case in cases():
        t = time.perf_counter()
        result = wf.process(case["payload"])
        wf.deliver()
        elapsed = (time.perf_counter() - t) * 1000
        gold = gold_fields(case)
        predicted = wf.fields(result["id"]) if result["score"] else None
        if result["score"] and not result.get("replayed") and result["route"] != "duplicate":
            d = wf.db.execute("SELECT detail FROM activity WHERE lead_id=? AND kind='decision' ORDER BY id DESC LIMIT 1", (result["id"],)).fetchone()
            if d:
                usage.extend(json.loads(d[0]).get("usage", []))
        if case["label"] and result["score"] and not result.get("replayed"):
            matrix[case["label"]][result["score"]] += 1
        if gold and predicted:
            fields_total += len(gold)
            fields_ok += sum(predicted[k] == v for k,v in gold.items())
        expected_route = case["route"]
        route_ok = result["route"] == expected_route
        routes += route_ok
        if case["group"] == "duplicate":
            ids = [r["result"]["id"] for r in results if r["group"] == "duplicate"]
            if not ids:
                d_ok = True
            else:
                d_ok = result["id"] == ids[0]
            if result.get("replayed"):
                d_ok = d_ok and result["id"] == ids[0]
            count = wf.db.execute("SELECT count(*) FROM outbox WHERE lead_id=?", (result["id"],)).fetchone()[0]
            d_ok = d_ok and count == 1
            dup_ok += d_ok
            dup_total += 1
        row = {"id": case["id"], "group": case["group"], "expected": case["label"],
               "expected_route": expected_route, "result": result, "fields": predicted,
               "gold_fields": gold, "route_ok": route_ok, "latency_ms": round(elapsed, 3)}
        results.append(row)
        if (case["label"] and result["score"] and result["score"] != case["label"]) or not route_ok or (gold and predicted and any(predicted[k] != v for k,v in gold.items())):
            failures.append(row)
    per = {}
    for label in matrix:
        tp = matrix[label][label]
        p = sum(matrix[a][label] for a in matrix)
        r = sum(matrix[label].values())
        per[label] = {"precision": tp/p if p else 0, "recall": tp/r if r else 0}
    total = sum(sum(r.values()) for r in matrix.values())
    correct = sum(matrix[a][a] for a in matrix)
    input_tokens = sum(u.get("prompt_tokens", 0) for u in usage)
    output_tokens = sum(u.get("completion_tokens", 0) for u in usage)
    rates = (os.getenv("LEADFLOW_INPUT_USD_PER_M"), os.getenv("LEADFLOW_OUTPUT_USD_PER_M"))
    cost = (input_tokens * float(rates[0]) + output_tokens * float(rates[1])) / 1_000_000 / len(results) if all(rates) else None
    return {"variant": variant, "backend": backend, "count": len(results), "scored_count": total,
            "accuracy": correct/total if total else 0, "matrix": matrix, "per_class": per,
            "field_accuracy": fields_ok/fields_total if fields_total else 0,
            "route_accuracy": routes/len(results), "duplicate_accuracy": dup_ok/dup_total,
            "mean_latency_ms": sum(r["latency_ms"] for r in results)/len(results),
            "cost_per_lead_usd": 0 if backend == "offline" else cost,
            "tokens": {"input": input_tokens, "output": output_tokens},
            "cost_note": "Offline: no API charges. Live: measure provider usage and billing separately.",
            "elapsed_seconds": time.perf_counter()-started, "failures": failures, "cases": results}

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--backend", choices=["offline","openai"], default="offline")
    p.add_argument("--out", default="results")
    args = p.parse_args()
    if args.backend == "openai" and not os.getenv("OPENAI_API_KEY"):
        p.error("OPENAI_API_KEY is required for live evaluation")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    runs = [run(v,args.backend) for v in ("v1","v2")]
    (out/"evaluation.json").write_text(json.dumps(runs, indent=2, ensure_ascii=False))
    lines = ["# Evaluation report", "", f"Backend: {args.backend}. Synthetic labelled fixtures; same ordered stream for both variants.", "",
             "| Variant | Accuracy | Hot recall | Field accuracy | Routing | Duplicates | Mean ms | Cost/lead |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for r in runs:
        cost = f'${r["cost_per_lead_usd"]:.6f}' if r["cost_per_lead_usd"] is not None else "unmeasured"
        lines.append(f'| {r["variant"]} | {r["accuracy"]:.1%} | {r["per_class"]["Hot"]["recall"]:.1%} | {r["field_accuracy"]:.1%} | {r["route_accuracy"]:.1%} | {r["duplicate_accuracy"]:.1%} | {r["mean_latency_ms"]:.2f} | {cost} |')
    lines += ["", "Rows are gold, columns predicted. Guarded cases without a score are excluded from the matrix; repeated events count as cases. Field accuracy covers six fields, including null company/location values.", ""]
    for r in runs:
        lines += [f'## {r["variant"]}', "", "| Gold / predicted | Hot | Warm | Cold |", "|---|---:|---:|---:|"]
        for label, row in r["matrix"].items():
            lines.append(f'| {label} | {row["Hot"]} | {row["Warm"]} | {row["Cold"]} |')
        lines += ["", "| Class | Precision | Recall |", "|---|---:|---:|"]
        for label, m in r["per_class"].items():
            lines.append(f'| {label} | {m["precision"]:.1%} | {m["recall"]:.1%} |')
        lines += ["", "### Exceptions", ""]
        for f in r["failures"]:
            lines.append(f'- {f["id"]}: expected {f["expected"] or "guarded"} / {f["expected_route"]}; got {f["result"]["score"]} / {f["result"]["route"]}. Fields: {f["fields"]}.')
        if not r["failures"]: lines.append("No observed exceptions.")
        lines.append("")
    lines += ["## Interpretation", "", "The offline variants are deterministic proxies for the versioned prompts, not measured LLM performance. v2 adds negation handling. The live backend requires an API key. Latency includes processing and simulated delivery; it is not production latency.", "",
              "Prefer v2 for its explicit evidence and negation instructions. The offline comparison supports the negation rule only; validate the actual prompts on independent data before choosing a live model. See [failure analysis](../docs/failure-analysis.md).", "",
              "The 31-case stream includes clear, ambiguous, duplicate, adversarial and noisy enquiries. Guarded cases are included in routing accuracy but omitted from score accuracy. Duplicate correctness checks identity and the number of outbox entries. Zero API cost applies only to the offline run.", ""]
    (out/"evaluation.md").write_text("\n".join(lines))
    print("\n".join(lines[:9]))

if __name__ == "__main__": main()
