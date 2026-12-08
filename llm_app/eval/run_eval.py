import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.llm_app import answer_question

THRESHOLD = float(os.environ.get("EVAL_THRESHOLD", "0.8"))
MAX_AVG_LATENCY_MS = float(os.environ.get("MAX_AVG_LATENCY_MS", "8000"))

here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, "eval_set.json")) as f:
    eval_set = json.load(f)

rows = []
for item in eval_set:
    res = answer_question(item["question"])
    answer_text = res["answer"].lower()
    words_ok = all(w.lower() in answer_text for w in item["must_have"])
    if item["source"] is None:
        source_ok = res["sources"] == []
    else:
        source_ok = item["source"] in res["sources"]
    passed = words_ok and source_ok
    rows.append({"question": item["question"], "passed": passed, "words_ok": words_ok, "source_ok": source_ok,
                 "mode": res["mode"], "latency_ms": res["latency_ms"], "cost_usd": res["cost_usd"], "answer": res["answer"]})
    print(("PASS" if passed else "FAIL"), "|", res["mode"], "|", res["latency_ms"], "ms |", item["question"])

accuracy = sum(r["passed"] for r in rows) / len(rows)
latencies = sorted(r["latency_ms"] for r in rows)
avg_latency = sum(latencies) / len(latencies)
p95_latency = latencies[int(0.95 * (len(latencies) - 1))]
total_cost = sum(r["cost_usd"] for r in rows)

report = {"accuracy": round(accuracy, 3), "passed": sum(r["passed"] for r in rows), "total": len(rows),
          "avg_latency_ms": round(avg_latency, 1), "p95_latency_ms": round(p95_latency, 1),
          "total_cost_usd": round(total_cost, 6), "threshold": THRESHOLD, "rows": rows}
with open(os.path.join(here, "report.json"), "w") as f:
    json.dump(report, f, indent=2)

print("")
print("accuracy:", report["accuracy"], "(", report["passed"], "/", report["total"], ") threshold:", THRESHOLD)
print("avg latency ms:", report["avg_latency_ms"], "| p95 ms:", report["p95_latency_ms"], "| est cost usd:", report["total_cost_usd"])

if accuracy < THRESHOLD or avg_latency > MAX_AVG_LATENCY_MS:
    print("EVAL GATE: FAILED - pipeline should stop here")
    sys.exit(1)
print("EVAL GATE: PASSED")
