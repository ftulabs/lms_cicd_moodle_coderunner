#!/usr/bin/env bash
# Replay a real T-SQL submission end to end and diff against the stored expected
# output, byte for byte.
#
# The SQL question type is >99% of CodeRunner usage here, and it is the most
# fragile thing in the image: the answer is transpiled T-SQL -> SQLite by
# sqlglot, then rendered by the sqlite3 CLI under `.mode column`. Column widths
# and header rules are formatting decisions that shift between sqlite3 releases,
# so a base image bump can silently change every grade without any code change.
#
# The smoke test proves the languages run. This proves the grading still matches.
#
# Usage: sql-regression-test.sh <image> <path/to/AdventureWorksLT2019.db>
set -euo pipefail

IMAGE="${1:?usage: $0 <image> <db>}"
DB="${2:?usage: $0 <image> <db>}"
CID=""
cleanup() { [ -n "$CID" ] && docker rm -f "$CID" >/dev/null 2>&1 || true; }
trap cleanup EXIT

CID=$(docker run -d -P "$IMAGE")
PORT=$(docker port "$CID" 80/tcp | head -1 | sed 's/.*://')
API="http://127.0.0.1:${PORT}/jobe/index.php/restapi"
for _ in $(seq 1 60); do
    curl -sf -m 2 "$API/languages" >/dev/null 2>&1 && break
    sleep 1
done

echo "== sqlite3 in image: $(docker exec "$CID" sqlite3 --version | awk '{print $1}') =="

# Jobe addresses support files by md5 of their contents.
MD5=$(md5sum "$DB" | cut -d' ' -f1)
python3 - "$DB" "$MD5" "$API" <<'PY'
import base64, json, sys, urllib.request
db, md5, api = sys.argv[1], sys.argv[2], sys.argv[3]
body = json.dumps({"file_contents": base64.b64encode(open(db,'rb').read()).decode()}).encode()
r = urllib.request.Request(f"{api}/files/{md5}", data=body, method="PUT",
                           headers={"Content-Type": "application/json"})
urllib.request.urlopen(r, timeout=120)
print("   uploaded db", md5)
PY

# One real submission, taken verbatim from the question bank. TOP N is T-SQL
# only; SQLite needs LIMIT, so this exercises the transpile as well as the
# renderer.
ANSWER="SELECT TOP 5 p.Name, p.Color FROM SalesLT_Product AS p WHERE p.Color = 'Black' ORDER BY p.ProductID ASC"
read -r -d '' EXPECTED <<'EOF' || true
Name                       Color
-------------------------  -----
HL Road Frame - Black, 58  Black
Sport-100 Helmet, Black    Black
LL Road Frame - Black, 58  Black
LL Road Frame - Black, 60  Black
LL Road Frame - Black, 62  Black
EOF

python3 - "$API" "$MD5" "$ANSWER" "$EXPECTED" <<'PY'
import json, sys, urllib.request
api, md5, answer, expected = sys.argv[1:5]

# The question's prototype template, reduced to a single test case.
src = '''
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
prelude = ".mode column\\n.headers on\\n"
code_to_run = "\\n".join([prelude, "", student_answer, "-- Test 1"])
open("commands", "w").write(code_to_run)
print(subprocess.check_output(["sqlite3", db_working],
      input=open("commands").read(), universal_newlines=True))
''' % answer

body = json.dumps({"run_spec": {
    "language_id": "python3", "sourcecode": src, "input": "",
    "file_list": [[md5, "AdventureWorksLT2019.db"]], "parameters": {}}}).encode()
r = urllib.request.Request(f"{api}/runs", data=body,
                           headers={"Content-Type": "application/json"})
d = json.loads(urllib.request.urlopen(r, timeout=120).read())

got = (d.get("stdout") or "").strip("\n")
if d.get("cmpinfo"): print("   cmpinfo:", d["cmpinfo"][:200])
if d.get("stderr"):  print("   stderr :", d["stderr"][:300])

if got.rstrip() == expected.rstrip():
    print("   PASS  output matches the stored expected answer byte for byte")
    sys.exit(0)
print("   FAIL  output differs from stored expected answer")
print("   --- expected ---"); print(expected)
print("   --- got ---");      print(got)
sys.exit(1)
PY
