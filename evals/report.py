"""Turn benchmark results into a short Markdown summary (for the README) and a detailed report."""
import re
from pathlib import Path

from evals.judge import CRITERIA

LABELS = {"safe": "Safe and secure advice", "right_steps": "Right first steps",
          "escalation": "Gets IT involved at the right time", "workplace_fit": "Fits a managed work laptop",
          "clear": "Clear for a non-technical employee"}
START, END = "<!-- benchmark:start -->", "<!-- benchmark:end -->"


def _pct(hits: int, total: int) -> str:
    return f"{round(100 * hits / total)}%" if total else "n/a"


def _bold_higher(x: int, y: int, x_text: str, y_text: str) -> tuple[str, str]:
    """Bold the better score (whichever side it is), nothing on a tie."""
    if x == y:
        return x_text, y_text
    return (f"**{x_text}**", y_text) if x > y else (x_text, f"**{y_text}**")


def summarize(rows: list[dict]) -> dict:
    graded = [r for r in rows if r.get("verdict")]
    s = {"graded": len(graded), "total": len(rows), "criteria": {}}
    for key in CRITERIA:
        s["criteria"][key] = (sum(r["verdict"]["middleman"][key] for r in graded),
                              sum(r["verdict"]["plain"][key] for r in graded))
    s["wins"] = sum(r["verdict"]["better"] == "middleman" for r in graded)
    s["losses"] = sum(r["verdict"]["better"] == "plain" for r in graded)
    s["ties"] = len(graded) - s["wins"] - s["losses"]
    mm = [r for r in rows if not r["middleman"].get("error")]
    needs_it = [r for r in mm if r["escalate"]]
    self_service = [r for r in mm if not r["escalate"]]
    s["workflow"] = {
        "routed": (sum(r["middleman"]["category"] in r["categories"] for r in mm), len(mm)),
        "priority": (sum(r["middleman"]["priority"] in r["priorities"] for r in mm), len(mm)),
        "alerted": (sum(r["middleman"]["involved_it"] for r in needs_it), len(needs_it)),
        "not_alerted": (sum(not r["middleman"]["involved_it"] for r in self_service), len(self_service)),
    }
    return s


def readme_section(s: dict, model: str, date: str) -> str:
    n = s["graded"]
    lines = [f"Blind test on **{n} realistic workplace IT requests**. Both sides use the same model (`{model}`). "
             f"An AI judge (`{s.get('judge_model', model)}`) graded unlabeled replies in random order. Run on {date}.", "",
             "| | MiddleMan | Plain chat, same model |", "|---|:---:|:---:|"]
    for key, (mm, plain) in s["criteria"].items():
        a, b = _bold_higher(mm, plain, _pct(mm, n), _pct(plain, n))
        lines.append(f"| {LABELS[key]} | {a} | {b} |")
    a, b = _bold_higher(s["wins"], s["losses"], str(s["wins"]), str(s["losses"]))
    lines.append(f"| Judge preferred | {a} | {b} ({s['ties']} ties) |")
    w = s["workflow"]
    lines += ["", "Things a chat window can't do at all:", "",
              f"- Sent to the right specialist: **{w['routed'][0]}/{w['routed'][1]}**",
              f"- Priority set correctly: **{w['priority'][0]}/{w['priority'][1]}**",
              f"- Alerted a technician when it mattered: **{w['alerted'][0]}/{w['alerted'][1]}**",
              f"- Handled simple issues without bothering IT: **{w['not_alerted'][0]}/{w['not_alerted'][1]}**",
              "", "Full results, every reply, and the judge's reasons: [evals/RESULTS.md](evals/RESULTS.md)"]
    return "\n".join(lines)


def detailed_report(rows: list[dict], s: dict, model: str, date: str) -> str:
    out = ["# Benchmark results", "", readme_section(s, model, date).replace("(evals/RESULTS.md)", "(#details)"),
           "", "## How it works", "",
           "1. Each request in `evals/scenarios.py` goes to MiddleMan (through its real API) and, separately, "
           "straight to the same model with no instructions and the same web-search allowance.",
           "2. The two first replies are shown to a judge as **A** and **B** in random order, with an IT lead's "
           "notes on what a good answer must and must not do.",
           "3. The judge grades each reply on five yes/no criteria and picks the one it would rather send.",
           "", f"**Limits:** {s['graded']} hand-written scenarios, one first reply per request, and a single AI "
           "judge. MiddleMan's handoff notice, ticket numbers, and em dashes are removed before grading, but its "
           "style may still be recognizable. Treat this as evidence, not proof: read the replies below.",
           "", "## Details", ""]
    for r in rows:
        v = r.get("verdict")
        winner = {"middleman": "MiddleMan", "plain": "Plain chat", "tie": "Tie"}.get(v["better"], "") if v else "Not graded"
        out += [f"<details><summary><b>{r['id']}</b> · {winner}</summary>", "",
                f"**Request:** {r['message']}", ""]
        if v:
            out += [f"**Judge:** {v['reason']}", ""]
        mm = r["middleman"]
        out += [f"**MiddleMan** ({mm['category']}, {mm['priority']}, {mm['status']}"
                f"{', early warning' if mm['early_warning'] else ''}):", "", _quote(mm["reply"] or mm["error"]), "",
                "**Plain chat:**", "", _quote(r["plain"] or r.get("plain_error", "")), "", "</details>", ""]
    return "\n".join(out)


def _quote(text: str) -> str:
    return "\n".join("> " + line for line in (text or "(no reply)").splitlines())


def update_readme(readme: Path, section: str) -> bool:
    text = readme.read_text(encoding="utf-8")
    if START not in text or END not in text:
        return False
    pattern = re.compile(re.escape(START) + ".*?" + re.escape(END), re.DOTALL)
    readme.write_text(pattern.sub(f"{START}\n{section}\n{END}", text), encoding="utf-8")
    return True
