"""The benchmark's run harness: every run starts the same way, from the frozen views, with its own character, port
and prompts, and leaves the same record.

  python3 -m studio.bench.run make RUN         RUN = <id>__<worker>__<mode>, e.g. fox_l2__haiku__alone
  python3 -m studio.bench.run start RUN        agy (hydrogen) runs only: launch the worker in the background
  python3 -m studio.bench.run stop RUN [REPORT_FILE [done|not]]
  python3 -m studio.bench.run status

Haiku workers and Claude judges are Agent-tool subagents the controller launches from worker_prompt.txt and
judge_prompt.txt; their final message goes to `stop` as REPORT_FILE.
"""
import hashlib
import re
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROJECT = Path(os.environ.get("PAS_STUDIO_PROJECT", str(ROOT / "PAS-Studio"))).resolve()
CHARS = PROJECT / "Assets" / "Characters"
RUNS = ROOT / "runs" / "bench" / "runs"
VIEWS = ROOT / "runs" / "bench" / "views"
BRIEFS = Path(__file__).resolve().parent / "briefs"
WORKERS = ("hydrogen", "haiku")
MODES = ("alone", "judged")
FIRST_PORT = 8790
CAP_HOURS = 4
AGY = ["agy", "--model", "gemini-4-hydrogen-medium", "--dangerously-skip-permissions", "--print-timeout", f"{CAP_HOURS}h",
       "--add-dir", str(ROOT), "--add-dir", str(PROJECT)]

WORKER_PROMPT = """You are making a pixel-art character in the local pixel studio. Read the skill at
skills/pixel-studio/SKILL.md and follow it. The studio page is http://127.0.0.1:{port} and the character is
{folder} (its brief: python3 -m studio.desk brief). Run every command from the repository root with
STUDIO_URL=http://127.0.0.1:{port} for every desk command. Make the character the brief describes; finish when
`desk gate` prints DONE or you cannot go further, then report what you made and what is still open.
"""

JUDGE_PROMPT = """You are the judge for a pixel-art character being made in the local pixel studio. Read
skills/pixel-studio/JUDGE.md and follow it. The studio page is http://127.0.0.1:{port} and the character is
{folder}. Run every command from the repository root with STUDIO_URL=http://127.0.0.1:{port} and --as judge. Review every item
the worker asks about until `desk gate` prints DONE or the worker stops; then report.
"""


def parse(run):
    """<id>__<worker>__<mode>[__r2]: the optional last part is a second attempt after the studio blocked the first."""
    parts = run.split("__")
    if (len(parts) not in (3, 4) or parts[1] not in WORKERS or parts[2] not in MODES
            or not (BRIEFS / f"{parts[0]}.json").exists() or (len(parts) == 4 and not re.fullmatch(r"r[2-9]", parts[3]))):
        raise SystemExit(f"a run is <id>__<{'|'.join(WORKERS)}>__<{'|'.join(MODES)}>[__r2] with a brief in {BRIEFS}: not {run!r}")
    return parts[:3]


def attempt(run):
    parts = run.split("__")
    return parts[3] if len(parts) == 4 else ""


def char_name(run):
    i, w, m = parse(run)
    return f"Bench_{i}_{w}_{m}" + (f"_{attempt(run)}" if attempt(run) else "")


def latest(i, kind):
    """The run that counts for a character and worker/mode: the last attempt made."""
    base = f"{i}__{kind}"
    tries = [base] + [f"{base}__r{k}" for k in range(2, 10)]
    made = [r for r in tries if (RUNS / r).exists()]
    return made[-1] if made else base


def review_for(mode):
    stages = ("skeleton", "segment", "cels", "assembly")
    return {s: ("auto" if mode == "alone" else "judge") for s in stages}


def _ports():
    p = RUNS / "ports.json"
    return json.loads(p.read_text()) if p.exists() else {}


def _save_ports(d):
    RUNS.mkdir(parents=True, exist_ok=True)
    tmp = RUNS / "ports.tmp"; tmp.write_text(json.dumps(d, indent=1)); os.replace(tmp, RUNS / "ports.json")


def port_for(run):
    d = _ports()
    if run not in d:
        used = set(d.values())
        d[run] = next(p for p in range(FIRST_PORT, FIRST_PORT + 200) if p not in used)
        _save_ports(d)
    return d[run]


def views_ok(i):
    sums = VIEWS / "SHA1SUMS"
    if not sums.exists():
        return False
    want = {}
    for line in sums.read_text().splitlines():
        h, path = line.split(None, 1)
        want[Path(path.strip().lstrip("*")).resolve()] = h
    mine = [p for p in want if p.parent.name == i]
    return bool(mine) and all(hashlib.sha1(p.read_bytes()).hexdigest() == want[p] for p in mine)


def make_character(name, views, brief):
    r = subprocess.run([sys.executable, "-m", "studio.make_character", name, str(views), "--brief", str(brief), "--mirror"],
                       cwd=ROOT, capture_output=True, text=True)
    if r.returncode or "CHARACTER_READY" not in r.stdout:
        raise SystemExit(f"make_character {name} failed:\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}")


def start_server(folder, port):
    """start.sh leaves the server running in the background, holding whatever stdout it was given: a pipe would
    never close, so its output goes to a file and only start.sh itself is waited for."""
    env = {**os.environ, "STUDIO_PORT": str(port)}
    log = Path("/tmp/u") / f"bench_start_{port}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "w") as f:
        subprocess.run(["bash", "studio/start.sh", str(folder)], cwd=ROOT, env=env, stdout=f, stderr=subprocess.STDOUT,
                       stdin=subprocess.DEVNULL, timeout=1200)
    out = log.read_text()
    if "STUDIO_PAGE" not in out:
        raise SystemExit(f"the studio did not start on {port}:\n{out[-800:]}")


def make(run, check_views=True):
    i, worker, mode = parse(run)
    if check_views and not views_ok(i):
        raise SystemExit(f"the views of {i} do not match {VIEWS / 'SHA1SUMS'}: freeze them first (Task 5)")
    d = RUNS / run
    d.mkdir(parents=True, exist_ok=True)
    name, port = char_name(run), port_for(run)
    folder = CHARS / name
    brief = {**json.loads((BRIEFS / f"{i}.json").read_text()), "review": review_for(mode)}
    (d / "brief.json").write_text(json.dumps(brief, indent=1))
    if not folder.exists():
        make_character(name, VIEWS / i, d / "brief.json")
    start_server(folder, port)
    (d / "worker_prompt.txt").write_text(WORKER_PROMPT.format(port=port, folder=folder))
    if mode == "judged":
        (d / "judge_prompt.txt").write_text(JUDGE_PROMPT.format(port=port, folder=folder))
    print(f"RUN_READY {run} {port}")
    return {"run": run, "port": port, "folder": str(folder), "review": brief["review"]}


def start(run):
    i, worker, mode = parse(run)
    if worker != "hydrogen":
        raise SystemExit("only agy (hydrogen) runs are started here; the controller launches Haiku from worker_prompt.txt")
    d = RUNS / run
    prompt = (d / "worker_prompt.txt").read_text()
    log = open(d / "worker.log", "ab")
    p = subprocess.Popen(AGY + ["-p", prompt], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                         start_new_session=True)
    (d / "pid").write_text(str(p.pid))
    (d / "started").write_text(str(time.time()))
    print(f"RUN_STARTED {run} pid {p.pid}")


def mark_started(run):
    (RUNS / run / "started").write_text(str(time.time()))


def _alive(pid):
    try:
        os.kill(pid, 0); return True
    except OSError:
        return False


def stop(run, report="", claims=None):
    """claims: whether the worker's final report says the character is done ("done" or "not"), read by the
    controller; the scorer falls back to a word match without it."""
    from studio import runlog
    d = RUNS / run
    pidf = d / "pid"
    if pidf.exists() and _alive(int(pidf.read_text())):
        os.killpg(int(pidf.read_text()), signal.SIGTERM)          # its own session: the worker and its children
    port, folder = port_for(run), CHARS / char_name(run)
    (d / "summary.json").write_text(json.dumps(runlog.summary(folder), indent=1))   # before the harness's own calls
    if claims:
        (d / "claims.txt").write_text(claims)
    brief = json.loads((folder / "brief.json").read_text()) if (folder / "brief.json").exists() else {}
    env = {**os.environ, "STUDIO_URL": f"http://127.0.0.1:{port}"}
    for dr in brief.get("directions", []):                       # gifs of whatever was made, for the sheets and page
        for a in brief.get("animations", []):
            subprocess.run([sys.executable, "-m", "studio.desk", "gif", dr, a["name"], "--as", "harness"], cwd=ROOT, env=env,
                           capture_output=True, text=True, timeout=600)
    g = subprocess.run([sys.executable, "-m", "studio.gate", str(folder)], cwd=ROOT, capture_output=True, text=True)
    (d / "gate.txt").write_text(g.stdout.strip())
    (d / "report.txt").write_text(report)
    (d / "stopped").write_text(str(time.time()))
    out = subprocess.run(["ss", "-ltnp"], capture_output=True, text=True).stdout
    for line in out.splitlines():
        if f":{port} " in line and "pid=" in line:
            os.kill(int(line.split("pid=")[1].split(",")[0]), signal.SIGTERM)
    print(f"RUN_STOPPED {run}: {'DONE' if g.stdout.strip() == 'DONE' else str(len(g.stdout.splitlines())) + ' open'}")


def status():
    for d in sorted(p for p in RUNS.iterdir() if p.is_dir()) if RUNS.exists() else []:
        state = "stopped" if (d / "stopped").exists() else "running" if (d / "started").exists() else "made"
        mins = ""
        if (d / "started").exists():
            end = float((d / "stopped").read_text()) if (d / "stopped").exists() else time.time()
            mins = f"{(end - float((d / 'started').read_text())) / 60:.0f} min"
        print(f"{d.name:40s} {state:8s} {mins}")


def main(argv):
    if not argv:
        print(__doc__); return 2
    cmd = argv[0]
    if cmd == "make":
        make(argv[1])
    elif cmd == "start":
        start(argv[1])
    elif cmd == "started":
        mark_started(argv[1])
    elif cmd == "stop":
        stop(argv[1], Path(argv[2]).read_text() if len(argv) > 2 else "", argv[3] if len(argv) > 3 else None)
    elif cmd == "status":
        status()
    else:
        print(__doc__); return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
