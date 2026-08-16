#!/usr/bin/env python3
"""Run every case in tests/ against a Jobe server and diff the output.

A case is a source file plus a `.expected` sibling. The extension picks the
language, so adding a case means adding two files -- no code change here.

    tests/foo.c     + tests/foo.c.expected     -> language_id c
    tests/foo.cpp   + …                        -> cpp
    tests/foo.java  + …                        -> java
    tests/foo.py    + …                        -> python3
    tests/foo.sql   + …                        -> wrapped, see below

`.sql` is not a language Jobe knows. CodeRunner transpiles T-SQL to SQLite with
sqlglot and shells out to the sqlite3 CLI under `.mode column`; this runner
applies the same wrapper and attaches the sample database, so a `.sql` case
tests the real grading path rather than a synthetic one. Column formatting
shifts between sqlite3 releases, which is exactly what makes it worth pinning.

Usage:
    run-tests.py <image> [--db PATH]
    JOBE_URL=https://jobe.ftds.online run-tests.py - --curl [--apikey KEY]
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

TESTS = Path(__file__).resolve().parent / "tests"
LANG = {".c": "c", ".cpp": "cpp", ".java": "java", ".py": "python3"}

# The question prototype, reduced to one test case. Keep in step with the
# template stored on the SQL question type.
SQL_WRAPPER = '''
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
'''


def http(api, path, payload, apikey, use_curl, method="POST", timeout=180):
    body = json.dumps(payload).encode()
    headers = {"Content-Type": "application/json"}
    if apikey:
        headers["X-API-KEY"] = apikey
    if use_curl:
        # Cloudflare Bot Fight Mode rejects some clients by TLS fingerprint
        # (error 1010); User-Agent does not help. curl gets through, urllib
        # does not, so shell out when the endpoint is behind Cloudflare.
        cmd = ["curl", "-sS", "-m", str(timeout), "-X", method,
               f"{api}/{path}", "--data-binary", "@-"]
        for k, v in headers.items():
            cmd += ["-H", f"{k}: {v}"]
        out = subprocess.run(cmd, input=body, capture_output=True,
                             timeout=timeout + 10).stdout
        return json.loads(out) if out.strip() else {}
    req = urllib.request.Request(f"{api}/{path}", data=body,
                                 headers=headers, method=method)
    raw = urllib.request.urlopen(req, timeout=timeout).read()
    return json.loads(raw) if raw.strip() else {}


def run_case(api, src: Path, apikey, use_curl, db_md5):
    ext = src.suffix
    files = []
    if ext == ".sql":
        lang, code = "python3", SQL_WRAPPER % src.read_text()
        files = [[db_md5, "AdventureWorksLT2019.db"]]
    else:
        lang, code = LANG[ext], src.read_text()

    payload = {"run_spec": {"language_id": lang, "sourcecode": code,
                            "input": "", "file_list": files, "parameters": {}}}
    t0 = time.monotonic()
    try:
        d = http(api, "runs", payload, apikey, use_curl)
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code} {e.read()[:100]!r}", time.monotonic() - t0
    except Exception as e:
        return None, f"{type(e).__name__}: {str(e)[:100]}", time.monotonic() - t0
    dt = time.monotonic() - t0
    if d.get("cmpinfo"):
        return None, "compile: " + d["cmpinfo"][:140].replace("\n", " "), dt
    if d.get("outcome") != 15:
        return None, f"outcome={d.get('outcome')} {(d.get('stderr') or '')[:120]}", dt
    return (d.get("stdout") or "").strip("\n").rstrip(), None, dt


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("image", help="image to start, or - to use $JOBE_URL")
    ap.add_argument("--db", default=str(TESTS.parent.parent /
                                        "adventureworks" / "AdventureWorksLT2019.db"))
    ap.add_argument("--apikey", default=os.environ.get("JOBE_APIKEY"))
    ap.add_argument("--curl", action="store_true",
                    help="use curl; required through Cloudflare")
    a = ap.parse_args()

    cases = sorted(p for p in TESTS.iterdir()
                   if p.suffix in {*LANG, ".sql"} and not p.name.endswith(".expected"))
    if not cases:
        print(f"no cases in {TESTS}", file=sys.stderr)
        return 2

    cid, url = None, os.environ.get("JOBE_URL")
    try:
        if a.image != "-":
            cid = subprocess.check_output(["docker", "run", "-d", "-P", a.image],
                                          text=True).strip()
            port = subprocess.check_output(["docker", "port", cid, "80/tcp"],
                                           text=True).split(":")[-1].strip()
            url = f"http://127.0.0.1:{port}"
        api = f"{url}/jobe/index.php/restapi"
        for _ in range(90):
            try:
                urllib.request.urlopen(f"{api}/languages", timeout=3).read()
                break
            except Exception:
                time.sleep(1)

        db_md5 = None
        if any(c.suffix == ".sql" for c in cases):
            blob = Path(a.db).read_bytes()
            db_md5 = hashlib.md5(blob).hexdigest()
            http(api, f"files/{db_md5}",
                 {"file_contents": base64.b64encode(blob).decode()},
                 a.apikey, a.curl, method="PUT")

        bad = 0
        for src in cases:
            want = src.with_name(src.name + ".expected").read_text().strip("\n").rstrip()
            got, err, dt = run_case(api, src, a.apikey, a.curl, db_md5)
            if err:
                print(f"  {src.name:<20} FAIL  {dt:5.2f}s  {err}")
                bad += 1
            elif got != want:
                print(f"  {src.name:<20} WRONG {dt:5.2f}s")
                print(f"      want: {want!r}"[:160])
                print(f"      got : {got!r}"[:160])
                bad += 1
            else:
                first = want.splitlines()[0] if want else ""
                print(f"  {src.name:<20} ok    {dt:5.2f}s  {first[:48]}")
        print("\n  PASS" if not bad else f"\n  FAIL ({bad}/{len(cases)})")
        return 1 if bad else 0
    finally:
        if cid:
            subprocess.run(["docker", "rm", "-f", cid],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


if __name__ == "__main__":
    sys.exit(main())
