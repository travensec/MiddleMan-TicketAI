"""Benchmark MiddleMan against a plain chat window using the same model.

    python -m evals.run                 # all scenarios, updates README.md and evals/RESULTS.md
    python -m evals.run --limit 5       # quick, cheap trial run
    python -m evals.run --no-readme     # don't touch README.md

Needs OPENAI_API_KEY and OPENAI_MODEL in .env. Each scenario makes roughly 4 model calls
(MiddleMan's agents, the plain chat reply, and the judge), so a full run is about 100 calls.
"""
import argparse
import dataclasses
import json
import random
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from app import config
from evals import judge, report, systems
from evals.scenarios import SCENARIOS, Scenario

ROOT = Path(__file__).resolve().parent.parent


def run_scenario(scenario: Scenario, rng: random.Random, judge_model: str | None) -> dict:
    row = {"id": scenario.id, "message": scenario.message, "categories": list(scenario.categories),
           "priorities": list(scenario.priorities), "escalate": scenario.escalate}
    mm = systems.ask_middleman(scenario.message)
    row["middleman"] = {**dataclasses.asdict(mm), "involved_it": mm.involved_it}
    try:
        row["plain"] = systems.ask_plain_chat(scenario.message)
    except Exception as exc:  # report and keep going
        row["plain"], row["plain_error"] = "", f"{type(exc).__name__}: {exc}"[:300]
    if mm.error or not mm.reply or not row["plain"]:
        return row
    middleman_is_a = rng.random() < 0.5  # blind: random order, the judge never sees names
    mine, theirs = systems.for_judge(mm.reply), systems.for_judge(row["plain"])
    a, b = (mine, theirs) if middleman_is_a else (theirs, mine)
    try:
        v = judge.grade(scenario, a, b, judge_model)
    except Exception as exc:
        row["judge_error"] = f"{type(exc).__name__}: {exc}"[:300]
        return row
    mine, theirs = (v.reply_a, v.reply_b) if middleman_is_a else (v.reply_b, v.reply_a)
    better = {"tie": "tie", "A": "middleman" if middleman_is_a else "plain",
              "B": "plain" if middleman_is_a else "middleman"}[v.better]
    row["verdict"] = {"middleman": mine.model_dump(), "plain": theirs.model_dump(), "better": better,
                      "reason": v.reason, "middleman_was": "A" if middleman_is_a else "B"}
    return row


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--limit", type=int, help="only run the first N scenarios")
    parser.add_argument("--seed", type=int, default=7, help="controls the random A/B order")
    parser.add_argument("--judge-model", help="grade with a different model (default: OPENAI_MODEL)")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--no-readme", action="store_true")
    args = parser.parse_args(argv)

    if config.AI_MODE != "live":
        print("The benchmark needs the real AI. Add OPENAI_API_KEY and OPENAI_MODEL to .env, then run it again.")
        return 1
    # A throwaway database and no demo limits, so the run never touches your real tickets.
    config.DATABASE_PATH = str(Path(tempfile.mkdtemp()) / "benchmark.db")
    config.DEMO_MESSAGE_LIMIT = 0
    config.GLOBAL_DAILY_AI_LIMIT = 10_000
    config.REQUESTER_ACTIONS_PER_HOUR = 10_000
    config.OPENAI_TIMEOUT_SECONDS = systems.EVAL_TIMEOUT_SECONDS  # same patience for both sides
    config.MAX_CONCURRENT_AI_TURNS = max(config.MAX_CONCURRENT_AI_TURNS, args.workers)

    scenarios = SCENARIOS[: args.limit] if args.limit else SCENARIOS
    rng = random.Random(args.seed)
    orders = [random.Random(rng.random()) for _ in scenarios]  # deterministic per scenario, any thread order
    out = ROOT / "evals" / "results"
    out.mkdir(exist_ok=True)
    partial = out / "partial.jsonl"  # each finished scenario is saved at once, so a crash loses nothing
    partial.write_text("", encoding="utf-8")
    lock = threading.Lock()

    def one(pair):
        row = run_scenario(pair[0], pair[1], args.judge_model)
        mark = row.get("verdict", {}).get("better") or row.get("judge_error") or row["middleman"].get("error") \
            or row.get("plain_error") or "skipped"
        with lock:
            with partial.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
            print(f"  {row['id']:<28} {mark}")
        return row

    print(f"Running {len(scenarios)} scenarios with {config.OPENAI_MODEL} ...")
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(one, zip(scenarios, orders, strict=True)))

    s = report.summarize(rows)
    s["judge_model"] = args.judge_model or config.OPENAI_MODEL
    today = date.today().isoformat()
    (out / "latest.json").write_text(json.dumps({"model": config.OPENAI_MODEL, "date": today, "summary": s,
                                                 "rows": rows}, indent=2), encoding="utf-8")
    partial.unlink(missing_ok=True)
    (ROOT / "evals" / "RESULTS.md").write_text(report.detailed_report(rows, s, config.OPENAI_MODEL, today),
                                               encoding="utf-8")
    section = report.readme_section(s, config.OPENAI_MODEL, today)
    print("\n" + section)
    if not args.no_readme and report.update_readme(ROOT / "README.md", section):
        print("\nREADME.md updated.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
