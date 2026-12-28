"""Run the Playwright CLI and sample Linux proportional memory across its process tree."""
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

cli = ["node", "node_modules/@playwright/test/cli.js", *sys.argv[1:]]
if "--list" in cli or "test" not in cli:
    os.execvp("node", cli)

out = Path(os.environ["RUNNER_TEMP"])
report = out / "report.json"
cli.extend(["--test-list", os.environ["GITHUB_WORKSPACE"] + "/.github/scripts/shared-browser-tests.txt"])
start = time.monotonic()
proc = subprocess.Popen([*cli, "--reporter=list,json"],
                        env=dict(os.environ, PLAYWRIGHT_JSON_OUTPUT_FILE=str(report)))
peak = samples = 0
while proc.poll() is None:
    parents = {}
    for stat in Path("/proc").glob("[0-9]*/stat"):
        try:
            parent = stat.read_text().rsplit(")", 1)[1].split()[1]
            parents.setdefault(parent, []).append(stat.parent.name)
        except OSError:
            pass
    tree = [str(proc.pid)]
    total = 0
    for pid in tree:
        tree.extend(parents.get(pid, []))
        try:
            for line in Path(f"/proc/{pid}/smaps_rollup").read_text().splitlines():
                if line.startswith("Pss:"):
                    total += int(line.split()[1])
                    break
        except OSError:
            pass
    peak = max(peak, total)
    samples += 1
    time.sleep(0.25)

cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
stats = dict(seconds=round(time.monotonic()-start, 2), peakMiB=round(peak/1024, 1),
             cpuSeconds=round(cpu.ru_utime+cpu.ru_stime, 2), samples=samples,
             mode=os.environ["MODE"], workers=os.environ["E2E_WORKERS"], part=os.environ["PART"])
if report.exists():
    data = json.loads(report.read_text())
    stats.update(data["stats"])
    def results(suite):
        for spec in suite.get("specs", []):
            for test in spec["tests"]:
                yield [spec["file"], spec["line"], spec["title"], test["status"], sum(r["duration"] for r in test["results"]) ]
        for child in suite.get("suites", []):
            yield from results(child)
    stats["tests"] = list(results(data))
(out / "metrics.json").write_text(json.dumps(stats))
sys.exit(proc.returncode)
