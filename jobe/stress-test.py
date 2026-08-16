#!/usr/bin/env python3
"""Load-test a Jobe container with the workload it actually serves.

Concurrency in Jobe is bounded by its pool of `jobe_max_users` service accounts,
not by CPU. Past that ceiling submissions do not queue politely -- Jobe returns
an overload result and CodeRunner surfaces it to the student as a sandbox error.
So the number worth knowing is not peak throughput, it is the concurrency at
which overloads begin, and what latency looks like just below it.

Drives the real SQL path: a T-SQL answer transpiled by sqlglot and executed by
the sqlite3 CLI against an attached database, which is >99% of live usage.

Usage:
    stress-test.py <image> <db> [--levels 1,4,8,16,24,32] [--per-level 60]
    JOBE_URL=http://host:port stress-test.py - <db>
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ANSWER = ("SELECT TOP 5 p.Name, p.Color FROM SalesLT_Product AS p "
          "WHERE p.Color = 'Black' ORDER BY p.ProductID ASC")

SRC = '''
import subprocess, os, shutil
student_answer = """%s""".rstrip()
if not student_answer.endswith(";"):
    student_answer += ";"
try:
    import sqlglot
    student_answer = "\\n".join(sqlglot.transpile(student_answer, read="tsql", write="sqlite"))
except Exception:
    pass
db_files = [f for f in os.listdir() if f.endswith(".db")]
db_working = db_files[0][:-3]
shutil.copyfile(db_files[0], db_working)
open("commands", "w").write("\\n".join([".mode column\\n.headers on\\n", "",
                                        student_answer, "-- Test 1"]))
print(subprocess.check_output(["sqlite3", db_working],
      input=open("commands").read(), universal_newlines=True))
''' % ANSWER


def post(api: str, md5: str, timeout: int = 120):
    """One submission. Returns (ok, overloaded, seconds)."""
    body = json.dumps({"run_spec": {
        "language_id": "python3", "sourcecode": SRC, "input": "",
        "file_list": [[md5, "AdventureWorksLT2019.db"]], "parameters": {}}}).encode()
    req = urllib.request.Request(f"{api}/runs", data=body,
                                 headers={"Content-Type": "application/json"})
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = json.loads(r.read())
            # 15 == RESULT_SUCCESS. Anything else is a failure to grade.
            return d.get("outcome") == 15, False, time.monotonic() - t0
    except urllib.error.HTTPError as e:
        # Jobe answers 202 when every service account is busy.
        return False, e.code == 202, time.monotonic() - t0
    except Exception:
        return False, False, time.monotonic() - t0


def level(api: str, md5: str, conc: int, total: int):
    lat, ok, over, err = [], 0, 0, 0
    t0 = time.monotonic()
    with ThreadPoolExecutor(max_workers=conc) as pool:
        for good, overloaded, dt in pool.map(lambda _: post(api, md5), range(total)):
            lat.append(dt)
            if good:
                ok += 1
            elif overloaded:
                over += 1
            else:
                err += 1
    wall = time.monotonic() - t0
    lat.sort()
    p = lambda q: lat[min(int(len(lat) * q), len(lat) - 1)]
    return {"conc": conc, "ok": ok, "over": over, "err": err,
            "rps": total / wall if wall else 0,
            "p50": statistics.median(lat), "p95": p(0.95), "max": lat[-1]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("image", help="image to start, or - to use $JOBE_URL")
    ap.add_argument("db")
    ap.add_argument("--levels", default="1,4,8,16,24,32")
    ap.add_argument("--per-level", type=int, default=60)
    a = ap.parse_args()

    cid = None
    url = os.environ.get("JOBE_URL")
    try:
        if a.image != "-":
            cid = subprocess.check_output(["docker", "run", "-d", "-P", a.image],
                                          text=True).strip()
            port = subprocess.check_output(
                ["docker", "port", cid, "80/tcp"], text=True).split(":")[-1].strip()
            url = f"http://127.0.0.1:{port}"
        api = f"{url}/jobe/index.php/restapi"
        for _ in range(90):
            try:
                urllib.request.urlopen(f"{api}/languages", timeout=2).read()
                break
            except Exception:
                time.sleep(1)

        md5 = subprocess.check_output(["md5sum", a.db], text=True).split()[0]
        payload = json.dumps({"file_contents":
                              base64.b64encode(open(a.db, "rb").read()).decode()}).encode()
        urllib.request.urlopen(urllib.request.Request(
            f"{api}/files/{md5}", data=payload, method="PUT",
            headers={"Content-Type": "application/json"}), timeout=180)

        print(f"  {'conc':>5} {'ok':>5} {'overload':>9} {'err':>5} "
              f"{'req/s':>7} {'p50':>7} {'p95':>7} {'max':>7}")
        rows = []
        for c in [int(x) for x in a.levels.split(",")]:
            r = level(api, md5, c, max(a.per_level, c))
            rows.append(r)
            print(f"  {r['conc']:>5} {r['ok']:>5} {r['over']:>9} {r['err']:>5} "
                  f"{r['rps']:>7.1f} {r['p50']:>6.2f}s {r['p95']:>6.2f}s {r['max']:>6.2f}s")

        knee = next((r["conc"] for r in rows if r["over"] or r["err"]), None)
        print(f"\n  first level with overload/error: "
              f"{knee if knee else 'none at tested levels'}")
        return 0
    finally:
        if cid:
            subprocess.run(["docker", "rm", "-f", cid],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


if __name__ == "__main__":
    sys.exit(main())
