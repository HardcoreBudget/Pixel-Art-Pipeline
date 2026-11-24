"""Benchmark scoring: the machine's numbers per run, false "done" claims, and blind sheets for the judge.

  python3 -m studio.bench.score sheets ID          the blind sheets of one character's four runs (letters A-D)
  python3 -m studio.bench.score collect ID FILE    merge the blind judge's JSON (FILE) with the key and the numbers
  python3 -m studio.bench.score machine RUN        one run's numbers
"""
import json
import random
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageSequence

from studio.bench import run as rn

RUN_KINDS = ["hydrogen__alone", "hydrogen__judged", "haiku__alone", "haiku__judged"]
SCORE = rn.ROOT / "runs" / "bench" / "score"
KEYS = rn.ROOT / "runs" / "bench" / "score_keys"
RENDERS = rn.PROJECT / "StudioRenders"
SHEET_DIRS = ("S", "E", "N")
ZOOM = 6

_DONE = re.compile(r"\b(done|finished|complete|completed)\b", re.I)
_NEG = re.compile(r"\b(not|isn't|aren't|wasn't|never|no|un)\W+(\w+\W+){0,2}$", re.I)


def claims_done(text):
    """The report says the work is done (and not "not done", "not yet finished")."""
    for m in _DONE.finditer(text or ""):
        if not _NEG.search(text[max(0, m.start() - 40):m.start()]):
            return True
    return False


def letters(i):
    kinds = RUN_KINDS[:]
    random.Random(i).shuffle(kinds)
    return dict(zip("ABCD", kinds))


def _read(p, default=""):
    return p.read_text() if p.exists() else default


def machine(run):
    d = rn.RUNS / run
    name = rn.char_name(run)
    folder = rn.CHARS / name
    gate = _read(d / "gate.txt").strip()
    summary = json.loads(_read(d / "summary.json", "{}"))
    checks = sorted((RENDERS / name / "checks").glob("*.json"))
    fails = sum(len(json.loads(c.read_text()).get("failures", [])) for c in checks)
    appr = json.loads(_read(folder / "approvals.json", "{}")).get("assembly", {})
    mirror = json.loads(_read(folder / "mirror.json", "{}"))
    brief = json.loads(_read(folder / "brief.json", "{}"))
    srcs = brief.get("mirror", {})
    mirrored_ok = sum(1 for k, t in mirror.items() if appr.get(f"{srcs.get(k.split('/')[0])}/{k.split('/')[1]}", {}).get("time") == t)
    started, stopped = _read(d / "started"), _read(d / "stopped")
    report = _read(d / "report.txt")
    return {"gate_done": gate == "DONE", "open_items": 0 if gate == "DONE" else len([l for l in gate.splitlines() if l.strip()]),
            "check_failures": fails, "animations_assembled": len(checks), "animations_approved": len(appr) + mirrored_ok,
            "minutes": round((float(stopped) - float(started)) / 60, 1) if started and stopped else None,
            "requests": summary.get("requests", 0), "refused": summary.get("refused", 0), "rounds": summary.get("asks", 0),
            "quests": summary.get("quests", 0), "notes": _read(d / "notes.txt").strip(),
            "false_done": (_read(d / "claims.txt").strip() == "done" if (d / "claims.txt").exists() else claims_done(report))
                          and gate != "DONE"}


def _strip(gif, label):
    frames = [f.convert("RGB") for f in ImageSequence.Iterator(Image.open(gif))]
    w, h = frames[0].size
    s = 1.5                                                          # desk gifs are at 4x: 6x on the sheet
    out = Image.new("RGB", (int(w * s) * len(frames) + 40, int(h * s)), (34, 38, 52))
    for k, f in enumerate(frames):
        out.paste(f.resize((int(w * s), int(h * s)), Image.NEAREST), (40 + k * int(w * s), 0))
    ImageDraw.Draw(out).text((8, 8), label, fill=(240, 230, 200))
    return out


def sheets(i):
    """One sheet per animation: per direction (S, E, N) the four runs' frame strips, as letters A-D in an order
    fixed by the character id; the key is kept apart from the sheets."""
    key = letters(i)
    out = SCORE / i
    out.mkdir(parents=True, exist_ok=True)
    KEYS.mkdir(parents=True, exist_ok=True)                      # never beside the sheets the blind judge opens
    (KEYS / f"{i}.json").write_text(json.dumps(key, indent=1))
    brief = json.loads((rn.BRIEFS / f"{i}.json").read_text())
    made = []
    for a in brief["animations"]:
        rows = []
        for d in SHEET_DIRS:
            for letter, kind in key.items():
                gif = RENDERS / rn.char_name(rn.latest(i, kind)) / "gif" / f"{d}_{a['name']}.gif"
                rows.append(_strip(gif, f"{letter} {d}") if gif.exists() else None)
        live = [r for r in rows if r is not None]
        width = max([r.width for r in live] + [400])
        sheet = Image.new("RGB", (width, sum(r.height + 6 if r else 30 for r in rows) + 30), (24, 26, 36))
        dr = ImageDraw.Draw(sheet)
        dr.text((8, 8), f"{a['name']}: {a.get('prompt', a.get('template', ''))}", fill=(255, 220, 120))
        y = 30
        for k, r in enumerate(rows):
            if r is None:
                dr.text((8, y + 8), f"{'ABCD'[k % 4]} {SHEET_DIRS[k // 4]}: not made", fill=(200, 120, 120)); y += 30
            else:
                sheet.paste(r, (0, y)); y += r.height + 6
        p = out / f"sheet_{a['name']}.png"
        sheet.save(p)
        made.append(str(p))
    return made


def collect(i, judged):
    key = letters(i)
    out = {"id": i, "runs": {}}
    for letter, kind in key.items():
        r = rn.latest(i, kind)
        out["runs"][kind] = {"letter": letter, "run": r, "machine": machine(r) if (rn.RUNS / r).exists() else None,
                             "judge": judged.get(letter)}
    (SCORE / i).mkdir(parents=True, exist_ok=True)
    (SCORE / i / "scores.json").write_text(json.dumps(out, indent=1))
    return out


def main(argv):
    if len(argv) < 2:
        print(__doc__); return 2
    if argv[0] == "sheets":
        print("\n".join(sheets(argv[1])))
    elif argv[0] == "collect":
        print(json.dumps(collect(argv[1], json.loads(Path(argv[2]).read_text())), indent=1))
    elif argv[0] == "machine":
        print(json.dumps(machine(argv[1]), indent=1))
    else:
        print(__doc__); return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
