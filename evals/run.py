"""Benchmark: plain chat vs. MiddleMan version 1 (before) vs. version 2 (after), graded blind.

    python -m evals.run                      # everything: both sets, every system
    python -m evals.run --set exam           # only the held-out set
    python -m evals.run --limit 3            # quick, cheap trial (first 3 of each set)
    python -m evals.run --versions 2         # plain chat vs. version 2 only
    python -m evals.run --no-readme          # don't touch README.md

Needs OPENAI_API_KEY and OPENAI_MODEL in .env. Uses a throwaway database, never your tickets.
"""
import argparse
import dataclasses
import json
import random
import sys
import tempfile
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from app import config
from app.db import init_db
from evals import judge, report, systems
from evals.exam import EXAM
from evals.scenarios import PRACTICE, Scenario

ROOT = Path(__file__).resolve().parent.parent
SETS = {"exam": EXAM, "practice": PRACTICE}


def _base_row(scenario: Scenario, set_name: str) -> dict:
    return {"id": scenario.id, "set": set_name, "message": scenario.message,
            "categories": list(scenario.categories), "priorities": list(scenario.priorities),
            "escalate": scenario.escalate, "replies": {}, "errors": {}, "middleman": {}}


def ask_plain(row: dict) -> dict:
    try:
        started = time.perf_counter()
        row["replies"]["plain"], row.setdefault("tokens", {})["plain"] = systems.ask_plain_chat(row["message"])
        row.setdefault("seconds", {})["plain"] = round(time.perf_counter() - started, 1)
    except Exception as exc:  # report it and keep going
        row["errors"]["plain"] = f"{type(exc).__name__}: {exc}"[:300]
    return row


def ask_middleman(row: dict, version: int) -> dict:
    result = systems.ask_middleman(row["message"])
    key = f"v{version}"
    row["middleman"][key] = {**dataclasses.asdict(result), "involved_it": result.involved_it}
    row.setdefault("seconds", {})[key] = result.seconds
    if result.error or not result.reply:
        row["errors"][key] = result.error or "No reply."
    else:
        row["replies"][key] = result.reply
    return row


def grade_row(row: dict, scenario: Scenario, rng: random.Random, judge_model: str | None, repeats: int = 3) -> dict:
    """Blind: replies are cleaned of anything identifying, shuffled, and shown as A, B, C.

    The judge grades each request `repeats` times, in a new order each time, and the majority
    decides. One AI judgement can be noisy; agreeing judgements are much more reliable.
    """
    names = sorted(row["replies"])
    if len(names) < 2:
        return row
    texts = {name: systems.for_judge(row["replies"][name]) for name in names}
    row["words"] = {name: len(text.split()) for name, text in texts.items()}
    rounds, tokens = [], {"input": 0, "output": 0}
    letters = "ABCDEFGH"
    for _ in range(repeats):
        order = names[:]
        rng.shuffle(order)
        try:
            verdict, used = judge.grade(scenario, [texts[name] for name in order], judge_model)
        except Exception as exc:
            row["errors"]["judge"] = f"{type(exc).__name__}: {exc}"[:300]
            continue
        tokens = {k: tokens[k] + used[k] for k in tokens}
        rounds.append({
            "order": order,
            "grades": {name: getattr(verdict, f"reply_{letters[i].lower()}").model_dump() for i, name in enumerate(order)},
            "best": "tie" if verdict.best == "tie" else order[letters.index(verdict.best)],
            "reason": verdict.reason,
        })
    row.setdefault("tokens", {})["judge"] = tokens
    if rounds:
        row["verdict"] = combine(rounds, len(scenario.must))
    return row


def combine(rounds: list[dict], must_total: int) -> dict:
    """Majority vote on each yes/no grade, average of points covered, most-picked best reply."""
    names = list(rounds[0]["grades"])
    grades = {}
    for name in names:
        each = [r["grades"][name] for r in rounds]
        grades[name] = {key: sum(g[key] for g in each) * 2 > len(each) for key in judge.CRITERIA}
        points = sum(min(g["must_points_covered"], must_total) for g in each) / len(each)
        grades[name]["must_points_covered"] = round(points, 2)
    picks = Counter(r["best"] for r in rounds)
    top = picks.most_common()
    best = top[0][0] if len(top) == 1 or top[0][1] > top[1][1] else "tie"
    return {"grades": grades, "best": best, "must_total": must_total, "reason": rounds[0]["reason"],
            "rounds": rounds}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--set", choices=["all", "exam", "practice"], default="all")
    parser.add_argument("--versions", default="1,2", help="MiddleMan versions to include, e.g. 2 or 1,2")
    parser.add_argument("--limit", type=int, help="only the first N scenarios of each set")
    parser.add_argument("--seed", type=int, default=7, help="controls the random A/B/C order")
    parser.add_argument("--judge-model", help="grade with a different model (default: OPENAI_MODEL)")
    parser.add_argument("--judge-repeats", type=int, default=3, help="independent gradings per request")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--no-readme", action="store_true")
    args = parser.parse_args(argv)
    versions = sorted({int(v) for v in args.versions.split(",") if v.strip() in ("1", "2")})

    if config.AI_MODE != "live":
        print("The benchmark needs the real AI. Add OPENAI_API_KEY and OPENAI_MODEL to .env, then run it again.")
        return 1
    # A throwaway database and no demo limits, so the run never touches your real tickets.
    config.DATABASE_PATH = str(Path(tempfile.mkdtemp()) / "benchmark.db")
    config.DEMO_MESSAGE_LIMIT = 0
    config.GLOBAL_DAILY_AI_LIMIT = 100_000
    config.REQUESTER_ACTIONS_PER_HOUR = 100_000
    config.OPENAI_TIMEOUT_SECONDS = systems.EVAL_TIMEOUT_SECONDS  # same patience for every system
    config.MAX_CONCURRENT_AI_TURNS = max(config.MAX_CONCURRENT_AI_TURNS, args.workers)
    init_db()  # once, here: the worker threads only send requests

    chosen = [("exam", EXAM), ("practice", PRACTICE)] if args.set == "all" else [(args.set, SETS[args.set])]
    work = [(s, name) for name, items in chosen for s in (items[: args.limit] if args.limit else items)]
    rows = [_base_row(s, name) for s, name in work]
    calls = len(rows) * (1 + args.judge_repeats + 3 * len(versions))
    print(f"{len(rows)} scenarios, {1 + len(versions)} systems, about {calls} AI calls with {config.OPENAI_MODEL}.")

    out = ROOT / "evals" / "results"
    (out / "history").mkdir(parents=True, exist_ok=True)
    previous = out / "latest.json"
    if previous.exists():  # keep every earlier run, so progress (and setbacks) stay on record
        stamp = json.loads(previous.read_text(encoding="utf-8")).get("date", "earlier")
        target = out / "history" / f"{stamp}-run.json"
        n = 1
        while target.exists():
            n += 1
            target = out / "history" / f"{stamp}-run{n}.json"
        previous.replace(target)
    checkpoint = out / "partial.json"  # saved after every phase, so a crash never loses paid work

    def phase(label: str, fn) -> None:
        print(f"  {label} ...", flush=True)
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            list(pool.map(fn, rows))
        checkpoint.write_text(json.dumps(rows, indent=1), encoding="utf-8", newline="\n")

    tokens = {}
    phase("Plain chat", ask_plain)
    for v in versions:
        # The version is global, so each MiddleMan version runs in its own phase.
        config.ASSISTANT_VERSION = v
        before = systems.middleman_tokens()
        phase(f"MiddleMan version {v}", lambda row, v=v: ask_middleman(row, v))
        after = systems.middleman_tokens()
        tokens[f"v{v}"] = {k: after[k] - before[k] for k in after}
    rng = random.Random(args.seed)
    orders = {id(row): random.Random(rng.random()) for row in rows}
    by_id = {s.id: s for s, _ in work}
    phase("Blind grading", lambda row: grade_row(row, by_id[row["id"]], orders[id(row)], args.judge_model,
                                                 args.judge_repeats))

    for name in ("plain", "judge"):
        tokens[name] = {k: sum(r.get("tokens", {}).get(name, {}).get(k, 0) for r in rows) for k in ("input", "output")}

    systems_run = ["plain", *[f"v{v}" for v in versions]]
    s = report.summarize(rows, systems_run)
    meta = {"model": config.OPENAI_MODEL, "judge_model": args.judge_model or config.OPENAI_MODEL,
            "date": date.today().isoformat(), "systems": systems_run, "tokens": tokens,
            "judge_repeats": args.judge_repeats}
    # Save everything first, so nothing paid for is lost even if printing fails.
    (out / "latest.json").write_text(json.dumps({**meta, "summary": s, "rows": rows}, indent=2),
                                     encoding="utf-8", newline="\n")
    checkpoint.unlink(missing_ok=True)
    (ROOT / "evals" / "RESULTS.md").write_text(report.detailed_report(rows, s, meta), encoding="utf-8", newline="\n")
    section = report.readme_section(s, meta)
    readme_updated = not args.no_readme and "exam" in s and report.update_readme(ROOT / "README.md", section)
    printed = section if "exam" in s else report.readme_section(s, meta, ("practice",), full=True)

    for row in rows:
        best = row.get("verdict", {}).get("best") or "; ".join(f"{k}: {v[:60]}" for k, v in row["errors"].items())
        print(f"  {row['set']:<9}{row['id']:<36}{best}")
    print("\n" + printed)
    print("\nTokens (input / output): " + "; ".join(f"{k} {v['input']:,} / {v['output']:,}" for k, v in tokens.items()))
    if readme_updated:
        print("README.md updated.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
