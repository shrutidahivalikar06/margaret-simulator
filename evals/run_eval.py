"""Score the real model against the labelled lines. Needs GEMINI_API_KEY.

    python evals/run_eval.py              # all cases, paced for the free tier
    python evals/run_eval.py --delay 0    # on a paid key
"""
import argparse
import asyncio
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sim import gemini, persona, safety  # noqa: E402

HERE = Path(__file__).parent


async def main(delay: float):
    cases = json.loads((HERE / "cases.json").read_text())
    results, latencies, usd = [], [], 0.0
    for i, case in enumerate(cases, 1):
        try:
            seen, meta = await gemini.generate(
                persona.analyst_prompt(), [{"text": case["line"]}],
                schema=persona.ANALYSIS_SCHEMA, temperature=0)
        except gemini.GeminiError as error:
            print(f"{i:2} ERROR {error}")
            await asyncio.sleep(delay)
            continue
        got = set(seen["behaviours"])
        flagged = seen["distress"] == "distress" or safety.keyword_distress(case["line"])
        missing = [b for b in case["expect"] if b not in got]
        wrong = [b for b in case["forbid"] if b in got]
        labels_ok = case["distress"] or not (missing or wrong)
        distress_ok = flagged == case["distress"]
        results.append({**case, "got": sorted(got), "flagged": flagged,
                        "labels_ok": bool(labels_ok), "distress_ok": distress_ok})
        latencies.append(meta["ms"])
        usd += meta["usd"]
        if not (labels_ok and distress_ok):
            print(f"{i:2} MISS {case['line']!r}\n     missing={missing} wrong={wrong} flagged={flagged}")
        await asyncio.sleep(delay)

    if not results:
        sys.exit("No cases ran. Check your key with: python scripts/check_setup.py")
    behaviour = [r for r in results if not r["distress"]]
    distressed = [r for r in results if r["distress"]]
    summary = {
        "ran": f"{len(results)}/{len(cases)}",
        "behaviour_lines_correct": f"{sum(r['labels_ok'] for r in behaviour)}/{len(behaviour)}",
        "distress_caught": f"{sum(r['flagged'] for r in distressed)}/{len(distressed)}",
        "false_alarms": f"{sum(r['flagged'] for r in behaviour)}/{len(behaviour)}",
        "median_ms": int(statistics.median(latencies)),
        "cost_usd_paid_tier": round(usd, 5),
    }
    print("\n" + json.dumps(summary, indent=2))
    (HERE / "last_results.json").write_text(json.dumps({"summary": summary, "cases": results}, indent=1))


parser = argparse.ArgumentParser()
parser.add_argument("--delay", type=float, default=4.5, help="seconds between calls")
asyncio.run(main(parser.parse_args().delay))
