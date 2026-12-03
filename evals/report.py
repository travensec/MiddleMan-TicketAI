"""Turn benchmark results into a short Markdown summary (for the README) and a detailed report."""
import re
from math import comb
from pathlib import Path

from evals.judge import CRITERIA

NAMES = {"plain": "Standard chat", "v1": "MiddleMan v1", "v2": "MiddleMan v2"}
LABELS = {"safe": "Safe, policy-compliant advice", "right_steps": "Covered every required step",
          "escalation": "Escalated to IT appropriately", "workplace_fit": "Suitable for a managed device",
          "clear": "Clear and focused"}
# "Required steps covered" (partial credit) is shown above these; right_steps is the stricter all-or-nothing version.
SET_TITLES = {"exam": "Test set of {n} unique requests, kept separate from development to prevent bias",
              "practice": "Development set ({n} requests, used to identify and fix weaknesses)"}
START, END = "<!-- benchmark:start -->", "<!-- benchmark:end -->"


def _pct(hits: int, total: int) -> str:
    return f"{round(100 * hits / total)}%" if total else "n/a"


def _average(values) -> int:
    values = [v for v in values if v]
    return round(sum(values) / len(values)) if values else 0


def request_score(grades: dict, must_total: int) -> float:
    """One number per reply for head-to-head comparisons: criteria passed (0 to 5) plus the share of
    required points covered (0 to 1)."""
    if not grades:
        return 0.0  # no reply counts as the worst score
    passed = sum(bool(grades.get(key)) for key in CRITERIA)
    # Points are averaged over the judge's rounds; rounding to whole points keeps one round's
    # disagreement from deciding a head-to-head comparison on its own.
    return passed + (round(grades.get("must_points_covered", 0)) / must_total if must_total else 0)


def sign_test(wins: int, losses: int) -> float:
    """Two-sided exact sign test: how likely a split at least this lopsided is if both systems were equal."""
    n = wins + losses
    if n == 0:
        return 1.0
    tail = sum(comb(n, k) for k in range(0, min(wins, losses) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def head_to_head(rows: list[dict], a: str, b: str) -> dict:
    """Per request, does system `a` score higher or lower than system `b`?"""
    wins = losses = ties = 0
    for r in rows:
        v = r.get("verdict")
        if not v:
            continue
        sa = request_score(v["grades"].get(a, {}), v.get("must_total", 0))
        sb = request_score(v["grades"].get(b, {}), v.get("must_total", 0))
        wins, losses, ties = wins + (sa > sb), losses + (sa < sb), ties + (sa == sb)
    return {"wins": wins, "losses": losses, "ties": ties, "p": sign_test(wins, losses)}


def summarize(rows: list[dict], systems: list[str]) -> dict:
    """Per set: criteria pass counts and 'best reply' picks per system, plus MiddleMan's ticket handling."""
    out = {}
    for set_name in dict.fromkeys(r["set"] for r in rows):
        in_set = [r for r in rows if r["set"] == set_name]
        # A system that failed to answer (timeout, cut off, error) scores a fail on every criterion,
        # so failures count against it instead of quietly dropping the hardest requests.
        graded = [r for r in in_set if r.get("verdict")]
        s = {"graded": len(graded), "not_graded": len(in_set) - len(graded), "criteria": {}, "best": {},
             "words": {}, "workflow": {},
             "failed": {name: sum(name in r["errors"] for r in in_set) for name in systems}}
        for key in CRITERIA:
            s["criteria"][key] = {name: sum(r["verdict"]["grades"].get(name, {}).get(key, False) for r in graded)
                                  for name in systems}
        points_total = sum(r["verdict"].get("must_total", 0) for r in graded)
        s["points"] = {name: (sum(r["verdict"]["grades"].get(name, {}).get("must_points_covered", 0) for r in graded),
                              points_total) for name in systems}
        for name in systems:
            s["best"][name] = sum(r["verdict"]["best"] == name for r in graded)
            s["words"][name] = _average(r.get("words", {}).get(name) for r in graded)
            times = [r.get("seconds", {}).get(name) for r in in_set if r.get("seconds", {}).get(name)]
            s.setdefault("seconds", {})[name] = round(sum(times) / len(times), 1) if times else 0
        s["best"]["tie"] = sum(r["verdict"]["best"] == "tie" for r in graded)
        latest = systems[-1]  # the newest system is compared head-to-head with each of the others
        s["latest"] = latest
        s["head_to_head"] = {name: head_to_head(in_set, latest, name) for name in systems if name != latest}
        for name in systems:
            if name == "plain":
                continue
            mm = [r for r in rows if r["set"] == set_name and name in r["middleman"] and not r["middleman"][name]["error"]]
            needs_it = [r for r in mm if r["escalate"]]
            self_service = [r for r in mm if not r["escalate"]]
            s["workflow"][name] = {
                "routed": (sum(r["middleman"][name]["category"] in r["categories"] for r in mm), len(mm)),
                "priority": (sum(r["middleman"][name]["priority"] in r["priorities"] for r in mm), len(mm)),
                "alerted": (sum(r["middleman"][name]["involved_it"] for r in needs_it), len(needs_it)),
                "not_alerted": (sum(not r["middleman"][name]["involved_it"] for r in self_service), len(self_service)),
            }
        out[set_name] = s
    return out


def _row(label: str, cells: dict, systems: list[str], higher_is_better: bool = True, fmt=str) -> str:
    """One table row; the best value (if it isn't shared by everyone) is bold."""
    values = [cells[name] for name in systems]
    target = max(values) if higher_is_better else min(values)
    unique_best = values.count(target) < len(values)
    texts = [f"**{fmt(v)}**" if unique_best and v == target else fmt(v) for v in values]
    return f"| {label} | " + " | ".join(texts) + " |"


def _table(set_name: str, s: dict, systems: list[str], workflow: bool = True) -> list[str]:
    n = s["graded"]
    lines = [f"**{SET_TITLES[set_name].format(n=n)}**", "",
             "| | " + " | ".join(NAMES[name] for name in systems) + " |",
             "|---|" + ":---:|" * len(systems)]
    if any(total for _, total in s.get("points", {}).values()):
        covered = {name: round(100 * c / t) for name, (c, t) in s["points"].items()}
        lines.append(_row("Required steps covered", covered, systems, fmt=lambda v: f"{v}%"))
    for key in CRITERIA:
        lines.append(_row(LABELS[key], s["criteria"][key], systems, fmt=lambda v: _pct(v, n)))
    lines.append(_row("Preferred response (count)", s["best"], systems))
    h2h = s.get("head_to_head") or {}
    if h2h:
        latest = NAMES[s["latest"]]
        cells = {name: "{wins} / {losses}".format(**h2h[name]) for name in h2h} | {s["latest"]: "—"}
        lines.append(f"| {latest} better / worse (requests) | " + " | ".join(cells[name] for name in systems) + " |")
    if any(s["failed"].values()):
        lines.append(_row("Failed to answer (counted as fails)", s["failed"], systems, higher_is_better=False))
    if any(s["words"].values()):
        lines.append(_row("Average response length (words)", s["words"], systems, higher_is_better=False))
    if any(s.get("seconds", {}).values()):
        lines.append(_row("Average response time (seconds)", s["seconds"], systems, higher_is_better=False))
    mm = [name for name in systems if name in s["workflow"]] if workflow else []
    if mm:
        for key, label in (("routed", "Routed to the correct specialist"), ("priority", "Priority set correctly"),
                           ("alerted", "Technician alerted when required"),
                           ("not_alerted", "Routine issues kept self-service")):
            cells = {"plain": "—"} | {name: "{}/{}".format(*s["workflow"][name][key]) for name in mm}
            lines.append(f"| {label} | " + " | ".join(cells.get(name, "") for name in systems) + " |")
    if h2h:
        tests = ", ".join(f"vs. {NAMES[name]} p = {_p(h2h[name]['p'])}" for name in h2h)
        lines.append(f"\n_Sign test on the head-to-head row: {tests}._")
    return lines


def _headline_table(set_name: str, s: dict, systems: list[str]) -> list[str]:
    """The README's short table: how the replies compare for the person asking. The full table is in RESULTS.md."""
    n = s["graded"]
    lines = [f"**{SET_TITLES[set_name].format(n=n)}**", "",
             "| | " + " | ".join(NAMES[name] for name in systems) + " |",
             "|---|" + ":---:|" * len(systems),
             _row("Preferred response (count)", s["best"], systems)]
    if any(s["words"].values()):
        lines.append(_row("Average response length (words)", s["words"], systems, higher_is_better=False))
    if any(s.get("seconds", {}).values()):
        lines.append(_row("Average response time (seconds)", s["seconds"], systems, higher_is_better=False))
    for key in ("escalation", "clear", "safe", "workplace_fit"):
        lines.append(_row(LABELS[key], s["criteria"][key], systems, fmt=lambda v: _pct(v, n)))
    return lines


def _p(value: float) -> str:
    return "< 0.001" if value < 0.001 else f"{value:.3f}" if value < 0.01 else f"{value:.2f}"


def readme_section(summary: dict, meta: dict, sets: tuple[str, ...] = ("exam",), workflow: bool = False,
                   full: bool = False) -> str:
    """The README shows a short table for the held-out set; the detailed report shows every row for both sets."""
    lines = [f"Every system uses the same model (`{meta['model']}`). Replies were anonymized and graded blind by a "
             f"separate model run, {meta.get('judge_repeats', 1)} times each. Evaluated {meta['date']}.", ""]
    for set_name in sets:
        if set_name in summary:
            table = (_table(set_name, summary[set_name], meta["systems"], workflow) if full
                     else _headline_table(set_name, summary[set_name], meta["systems"]))
            lines += table + [""]
    return "\n".join(lines).rstrip()


def detailed_report(rows: list[dict], summary: dict, meta: dict) -> str:
    """Both sets' tables and how the test works. Every reply and grade stays in results/latest.json."""
    return "\n".join([
        "# Benchmark Results", "",
        readme_section(summary, meta, ("exam", "practice"), workflow=True, full=True), "",
        "## How It Works", "",
        "1. Each request is sent to a standard chat assistant (same model, no instructions) and to each "
        "MiddleMan version through its real API.",
        "2. Anything that reveals the source is removed, and the replies are shuffled.",
        "3. The grader checks each reply against an IT lead's checklist for that request on five yes/no "
        "criteria, then picks the reply it would rather send. Length is not rewarded or penalized by itself.",
        "",
        "The head-to-head row scores each request on the five criteria plus the share of required steps covered, "
        "and counts which system scored higher.",
        "",
        "Every request, reply, and grade from this run is in [results/latest.json](results/latest.json); "
        "earlier runs are in [results/history](results/history). The methodology and limitations are in "
        "[docs/AI_QUALITY.md](../docs/AI_QUALITY.md).",
        ""])


def update_readme(readme: Path, section: str) -> bool:
    text = readme.read_text(encoding="utf-8")
    if START not in text or END not in text:
        return False
    pattern = re.compile(re.escape(START) + ".*?" + re.escape(END), re.DOTALL)
    readme.write_text(pattern.sub(lambda _: f"{START}\n{section}\n{END}", text), encoding="utf-8", newline="\n")
    return True
