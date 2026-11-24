"""The benchmark's results page: headline numbers per worker and mode, every run's gif, beats hit per prompt.

  python3 -m studio.bench.page        builds runs/bench/page/index.html (+ gif/) from runs/bench/score/*/scores.json
"""
import html
import json
import shutil
import statistics
import sys
from pathlib import Path

from studio.bench import run as rn, score as sc

OUT = rn.ROOT / "runs" / "bench" / "page"
CSS = Path(__file__).resolve().parent / "page.css"
KIND_NAMES = {"hydrogen__alone": "Gemini Hydrogen alone", "hydrogen__judged": "Gemini Hydrogen + judge",
              "haiku__alone": "Claude Haiku alone", "haiku__judged": "Claude Haiku + judge"}
SUBJECTS = ("adventurer", "drake", "fox", "chest", "mech")
LEVELS = {"l1": "24 px", "l2": "48 px", "l3": "64 px"}
e = html.escape


def _scores():
    return {p.parent.name: json.loads(p.read_text()) for p in sorted(sc.SCORE.glob("*/scores.json"))}


def _beats_hit(judge, brief):
    """Share of story beats the blind judge saw, over the character's unusual prompts."""
    if not judge:
        return None
    hit = tot = 0
    for a in brief["animations"]:
        if a.get("unusual"):
            marks = (judge.get("beats") or {}).get(a["name"], [])
            hit += sum(bool(x) for x in marks); tot += len(json.loads((rn.BRIEFS.parent / "beats.json").read_text())[a["name"]])
    return hit / tot if tot else None


def _mean(xs):
    xs = [x for x in xs if x is not None]
    return statistics.mean(xs) if xs else None


def _fmt(x, pct=False, digits=1):
    if x is None:
        return "–"
    return f"{100 * x:.0f}%" if pct else f"{x:.{digits}f}"


def headline(scores):
    rows = []
    for kind, label in KIND_NAMES.items():
        runs = [(i, s["runs"].get(kind)) for i, s in scores.items() if s["runs"].get(kind) and s["runs"][kind]["machine"]]
        briefs = {i: json.loads((rn.BRIEFS / f"{i}.json").read_text()) for i, _ in runs}
        m = [r["machine"] for _, r in runs]
        mins = [x["minutes"] for x in m if x["minutes"] is not None]
        rows.append({"kind": kind, "label": label, "runs": len(runs), "done": sum(x["gate_done"] for x in m),
                     "approved": _mean([x["animations_approved"] / (len(briefs[i]["directions"]) * len(briefs[i]["animations"]))
                                        for (i, _), x in zip(runs, m)]),
                     "beats": _mean([_beats_hit(r["judge"], briefs[i]) for i, r in runs]),
                     "eye": _mean([(r["judge"] or {}).get("eye") for _, r in runs]),
                     "consistency": _mean([(r["judge"] or {}).get("consistency") for _, r in runs]),
                     "false_done": sum(x["false_done"] for x in m), "minutes": statistics.median(mins) if mins else None})
    return rows


def _gif(i, kind, anim):
    src = sc.RENDERS / rn.char_name(rn.latest(i, kind)) / "gif" / f"S_{anim}.gif"
    if not src.exists():
        return None
    dst = OUT / "gif" / f"{i}__{kind}__{anim}.gif"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(src, dst)
    return f"gif/{dst.name}"


def _cell(i, kind, s, brief):
    r = s["runs"].get(kind) if s else None
    if not r or not r["machine"]:
        return '<div class="cell none">not run yet</div>'
    unusual = [a for a in brief["animations"] if a.get("unusual")]
    show = unusual[0]["name"] if unusual else brief["animations"][0]["name"]
    g = _gif(i, kind, show)
    m, j = r["machine"], r["judge"] or {}
    beats = ""
    for a in unusual:
        marks = (j.get("beats") or {}).get(a["name"], [])
        n = len(json.loads((rn.BRIEFS.parent / "beats.json").read_text())[a["name"]])
        beats += (f'<div class="m">{e(a["name"])} <span class="beats" aria-label="{sum(map(bool, marks))} of {n} beats">'
                  + "".join(f'<i class="{"y" if k < len(marks) and marks[k] else ""}"></i>' for k in range(n)) + "</span></div>")
    img = f'<img src="{g}" alt="{e(show)} seen from the front">' if g else '<div class="m">no gif</div>'
    flag = '<span class="tag t-done">done</span>' if m["gate_done"] else (
        '<span class="tag t-open">said done</span>' if m["false_done"] else "")
    return (f'<div class="cell">{img}<div class="m">{flag} {m["animations_approved"]} anim · '
            f'{_fmt(m["minutes"], digits=0)} min · eye {j.get("eye", "–")}</div>{beats}</div>')


def build():
    scores = _scores()
    OUT.mkdir(parents=True, exist_ok=True)
    head = headline(scores)
    n = sum(r["runs"] for r in head)
    t = ["<meta charset='utf-8'><title>Studio Benchmark</title>",
         '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Silkscreen:wght@400;700&family=VT323&family=Inter:wght@400;600&display=swap">',
         f"<style>{CSS.read_text()}</style>", '<div class="wrap">',
         f'<header><h1>Studio<br>Benchmark</h1><p class="sub">{n} of 60 runs scored</p></header>',
         '<section class="panel" aria-label="Headline"><h2>Who made what</h2>'
         "<p>Two AI workers made each character through the pixel studio: once alone, with only the studio's own checks, and "
         "once with a Claude judge reviewing every stage. Beats are the story steps of each unusual animation that a judge "
         "who did not know which worker made it could see.</p><div class=\"tbl\"><table><tr><th>Worker</th><th>Runs</th>"
         "<th>Finished</th><th>Animations approved</th><th>Beats seen</th><th>Look (1-5)</th><th>Same in every view (1-5)</th>"
         "<th>Said done, wasn't</th><th>Median minutes</th></tr>"]
    for r in head:
        t.append(f'<tr><td>{e(r["label"])}</td><td>{r["runs"]}</td><td>{r["done"]}</td><td>{_fmt(r["approved"], True)}</td>'
                 f'<td>{_fmt(r["beats"], True)}</td><td>{_fmt(r["eye"])}</td><td>{_fmt(r["consistency"])}</td>'
                 f'<td>{r["false_done"]}</td><td>{_fmt(r["minutes"], digits=0)}</td></tr>')
    t.append("</table></div></section>")
    for subj in SUBJECTS:
        t.append(f'<section class="panel" aria-label="{subj}"><h2>{e(subj.title())}</h2><div class="tbl"><div class="runs">'
                 '<div class="h"></div>' + "".join(f'<div class="h">{e(v)}</div>' for v in KIND_NAMES.values()))
        for lv, px in LEVELS.items():
            i = f"{subj}_{lv}"
            brief = json.loads((rn.BRIEFS / f"{i}.json").read_text())
            t.append(f'<div class="h">{px}</div>' + "".join(_cell(i, k, scores.get(i), brief) for k in KIND_NAMES))
        t.append("</div></div></section>")
    t.append('<section class="panel" aria-label="Method"><h2>How it was run</h2><ul class="loot sky">'
             "<li><div>Fifteen characters: five subjects at three sizes. Their briefs and story beats were written before any "
             "run, and none of them was used while building the studio or its instructions.</div></li>"
             "<li><div>Each run started from the same views, with four hours of wall time. Whatever was made by then is "
             "what is scored.</div></li>"
             "<li><div>The west-facing views are mirrors of the east-facing ones, so a held item changes hands there.</div></li>"
             "<li><div>The judge who scored the animations saw them as A to D, in a shuffled order, without knowing who "
             "made which.</div></li></ul></section></div>")
    (OUT / "index.html").write_text("\n".join(t))
    return OUT / "index.html"


if __name__ == "__main__":
    print(build())
    sys.exit(0)
