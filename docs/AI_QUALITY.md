# How MiddleMan's AI was tested and improved

**Short version:** we measured the assistant against the same AI model in a plain chat window, found
where it fell short, improved it, and measured again on a final exam it had never seen. The first
round of improvements didn't help on the exam (section 5), so we went back to the practice set,
fixed what it showed, and measured again. The latest results are in the [README](../README.md#why-not-just-ask-chatgpt).

## 1. Measure

`python -m evals.run` sends the same IT requests to three systems that all use the **same AI model**:

| System | What it is |
|---|---|
| **Plain chat** | The request pasted straight into the model, with web search, and no instructions. Close to using a chat window. |
| **MiddleMan v1** | The first version of the help desk. |
| **MiddleMan v2** | The improved version described below. |

A separate AI judge grades each reply against an IT lead's checklist for that request: is it safe,
does it give the right first steps, does it bring in IT at the right time, does it suit a company
laptop, and is it short and clear. Replies are shown without names, in a new random order every time,
with ticket numbers removed. Style and details (Contoso's portals, a "technician notified" line) can
still hint at which is which, so this is blind to labels, not to style.

For a help desk, a short reply that covers what matters beats a long one, because the person asking
is in the middle of a problem. The judge is told this, and it applies the same way to every reply.

## 2. Find the weaknesses (practice set)

The practice set is 24 requests written for this project ([evals/scenarios.py](../evals/scenarios.py)).
In an early trial on its first five, the judge preferred plain chat four times. Reading the replies showed why:

- MiddleMan's safety advice was correct but sometimes skipped a step an IT lead expects (for
  ransomware: "don't contact the attackers").
- Replies were generic. A real help desk knows its own company's portals and procedures.
- A request to turn off antivirus was flagged as an urgent security incident, though nothing had happened yet.

## 3. Improve (version 2)

We didn't retrain the model. Version 2 changes what each AI specialist is given and what the app
checks. This is the standard way to improve an AI product, and it can be measured and undone.

1. **Incident playbooks** ([app/ai/playbooks.py](../app/ai/playbooks.py)). For nine high-stakes
   situations (malware, exposed passwords, scams, lost devices, data mistakes, physical hazards, outages,
   access requests, and attempts to bypass security), the app holds the points a reply *must* make.
   - The AI reports which points it covered, and the app puts any it reports missing at the top of the reply.
   - For incidents, the app sets a minimum priority and brings in a technician. Requests that need
     approval also go to a technician. Requests to bypass security are answered without raising an alarm.
   - Even if triage can't tell what kind of problem it is, a matched incident still gets its safety steps.
2. **Company knowledge base** ([app/knowledge/](../app/knowledge/)). 35 short articles about the
   fictional company Contoso: how passwords are reset, how to request software, what to do with a spill.
   - The most relevant one or two are looked up for each request with a standard keyword search
     (no extra AI calls, though the longer instructions use more tokens; the benchmark reports
     token use per system).
   - Replies now point to the company's real process instead of generic advice.
3. **Style guide.** One urgent line first, at most three short steps, one clear next step, about 80 words.
   Plain, calm, professional.
4. **Example replies.** Four short model answers on unrelated topics show the tone and length.

Version 1 is kept unchanged (`ASSISTANT_VERSION=1`), so anyone can rerun the comparison.

## 4. Prove it (final exam)

Improving on the same questions you test on inflates the score, so the final score comes from a
separate **final exam** of 22 requests ([evals/exam.py](../evals/exam.py)):

- It was written by an **independent AI agent** that was given no access to the code, the prompts, the
  knowledge base, or the playbooks. It was only told which practice topics to avoid repeating.
- It was saved exactly as written and was never used while improving version 2.
- The exam was written after the playbooks and knowledge base. They weren't changed after we read it.

## 5. Round 1 result: no clear improvement yet

The first full run (Nov 29, 2026, judged once per request) gave this on the **final exam**:

| | Plain chat | MiddleMan v1 | MiddleMan v2 (round 1) |
|---|:---:|:---:|:---:|
| Picked as the best reply | 7 | 7 | 8 |
| Short and clear | 9% | 95% | 95% |
| Fits a managed work laptop | 82% | 100% | 100% |
| Gets IT involved at the right time | 55% | 77% | 82% |
| Safe and secure advice | 100% | 100% | 91% |
| Covered every required step | 18% | 14% | 14% |
| Average length (words) | 145 | 68 | 59 |

Both MiddleMan versions clearly beat plain chat on being short, fitting a company laptop, and
bringing in IT at the right time. But version 2 was **not clearly better than version 1**: 8 picks
against 7 is within noise. We report that rather than hide it. The full run is kept in
`evals/results/history/`.

**What we learned, from the practice set only** (we did not tune on exam replies):

- Version 2 was *too* brief. It often gave one step and then asked a question ("Tell me which phone
  you have") instead of giving the standard fix. For example, it offered Outlook safe mode but no Office repair.
- It leaned on company details at the expense of standard troubleshooting. For a printer showing
  offline, it only said which printer to use.

**What we changed for round 2:**

- **The assistant:** the style guide now says to answer first and ask second. Give the two or three
  steps a technician would have you try right away. End with what to do if that doesn't work. Use
  company details to make the standard fix specific, not to replace it.
- **The measurement** (applied equally to every system):
  - **"Covered every required step" was almost always failed by everyone.** Most requests list three
    required points, and short replies rarely hit all three, so it couldn't show progress. The table
    now also shows **Required steps covered**: the share of required points each reply makes.
  - **One AI judgement is noisy.** For example, a correct reply about suspicious sign-in prompts was
    marked unsafe with no reason given. The judge now grades each request **three times**, in a new
    random order each time, and the majority decides.

## Limits worth knowing

- The judge is an AI, by default the same model that writes the replies, and one AI judge can be wrong.
  Every reply and every judge's reason is in [evals/RESULTS.md](../evals/RESULTS.md), so the scores can
  be checked by reading them. `--judge-model` grades with a different model.
- The grading rules match what a help desk should do (short replies, company procedures, bring in IT
  when needed). Those are also the goals version 2 was built for; that's deliberate, but worth knowing.
- The playbook check relies on the AI's own report of which points it covered.
- The practice set, the knowledge base, and the playbooks were written by the same team. That's
  normal for a help desk, which is why the exam was written independently.
- Each request is judged on the first reply only, and AI replies vary a little from run to run.
- The company is fictional. Plain chat can't know Contoso's procedures; knowing them is part of what
  a company help desk is for.
