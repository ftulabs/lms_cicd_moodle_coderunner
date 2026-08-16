#!/usr/bin/env bash
# Prove the image can grade, not merely that it built.
#
# Runs one submission per supported language through Jobe's REST API and checks
# stdout. A build that produces a container which starts but cannot compile C is
# a build that failed; catch that here rather than in front of a class.
#
# Usage: smoke-test.sh <image>            # starts and removes its own container
#        JOBE_URL=http://host smoke-test.sh   # test something already running
set -euo pipefail

IMAGE="${1:-}"
CID=""
cleanup() { [ -n "$CID" ] && docker rm -f "$CID" >/dev/null 2>&1 || true; }
trap cleanup EXIT

if [ -z "${JOBE_URL:-}" ]; then
    [ -n "$IMAGE" ] || { echo "usage: $0 <image>" >&2; exit 2; }
    CID=$(docker run -d -P "$IMAGE")
    PORT=$(docker port "$CID" 80/tcp | head -1 | sed 's/.*://')
    JOBE_URL="http://127.0.0.1:${PORT}"
    for _ in $(seq 1 60); do
        curl -sf -m 2 "$JOBE_URL/jobe/index.php/restapi/languages" >/dev/null 2>&1 && break
        sleep 1
    done
fi

API="$JOBE_URL/jobe/index.php/restapi"
echo "== languages =="
curl -sf -m 10 "$API/languages" | tr -d '[]" ' | tr ',' '\n' | paste - - | sed 's/^/   /'

fail=0
run() { # lang, source, expected substring
    local lang="$1" src="$2" want="$3" body out got
    body=$(python3 -c '
import json,sys
print(json.dumps({"run_spec":{"language_id":sys.argv[1],"sourcecode":sys.argv[2],
                              "input":"","parameters":{}}}))' "$lang" "$src")
    out=$(curl -sf -m 60 -H 'Content-Type: application/json' -d "$body" "$API/runs" || echo '{}')
    got=$(python3 -c '
import json,sys
d=json.loads(sys.stdin.read() or "{}")
print((d.get("stdout") or d.get("cmpinfo") or d.get("stderr") or "").strip())' <<<"$out")
    if [ "$got" = "$want" ]; then
        printf "   ok    %-8s -> %s\n" "$lang" "$got"
    else
        printf "   FAIL  %-8s -> want %-12s got %s\n" "$lang" "$want" "${got:-<empty>}"
        fail=1
    fi
}

echo "== submissions =="
run c       '#include <stdio.h>
int main(void){printf("42\n");return 0;}'                                  42
run cpp     '#include <iostream>
int main(){std::cout << 42 << std::endl;}'                                 42
run java    'public class Main{public static void main(String[] a){System.out.println(42);}}' 42
run python3 'print(42)'                                                    42

# SQL is T-SQL transpiled to SQLite by sqlglot, then executed locally. Exercise
# both halves: the transpile and the engine.
run python3 'import sqlglot, sqlite3
q = sqlglot.transpile("SELECT TOP 1 x FROM t ORDER BY x DESC",
                      read="tsql", write="sqlite")[0]
c = sqlite3.connect(":memory:")
c.execute("CREATE TABLE t (x int)")
c.executemany("INSERT INTO t VALUES (?)", [(1,),(42,),(7,)])
print(c.execute(q).fetchone()[0])'                                         42

echo
[ "$fail" -eq 0 ] && echo "PASS" || { echo "FAIL"; exit 1; }
