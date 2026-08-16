#!/usr/bin/env python3
"""Exercise every supported language with real work, not hello-world.

The smoke test proves a toolchain exists. This proves it produces correct
results under load a real question would create: deep recursion with pruning,
64-bit modular arithmetic, and for Python the libraries the image actually
ships. All three compiled languages solve the same two problems and must agree,
so a wrong answer localises to one toolchain rather than the harness.

    n-queens(11)              = 2680        recursion, bitmask pruning
    fib(10^18) mod 1e9+7      = 209783453   fast doubling, 64-bit overflow traps

Usage:
    language-test.py <image>
    JOBE_URL=https://jobe.ftds.online language-test.py -   [--apikey KEY]
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

EXPECT = "2680 209783453"

C_LIKE_NOTE = """/* n-queens by bitmask + fib by fast doubling under mod */"""

PROGRAMS = {
"c": r'''
#include <stdio.h>
#include <stdint.h>
static int n = 11, cnt = 0;
static void go(int row, unsigned cols, unsigned d1, unsigned d2) {
    if (row == n) { cnt++; return; }
    for (int c = 0; c < n; c++)
        if (!((cols >> c) & 1) && !((d1 >> (row + c)) & 1) && !((d2 >> (row - c + n)) & 1))
            go(row + 1, cols | 1u << c, d1 | 1u << (row + c), d2 | 1u << (row - c + n));
}
static const uint64_t M = 1000000007ULL;
static void fib(uint64_t n, uint64_t *a, uint64_t *b) {          /* (F(n), F(n+1)) */
    if (!n) { *a = 0; *b = 1; return; }
    uint64_t x, y; fib(n >> 1, &x, &y);
    uint64_t c = x * ((2 * y % M + M - x % M) % M) % M;
    uint64_t d = (x * x + y * y) % M;
    if (n & 1) { *a = d; *b = (c + d) % M; } else { *a = c; *b = d; }
}
int main(void) {
    go(0, 0, 0, 0);
    uint64_t a, b; fib(1000000000000000000ULL, &a, &b);
    printf("%d %llu\n", cnt, (unsigned long long)a);
    return 0;
}
''',

"cpp": r'''
#include <bits/stdc++.h>
using namespace std;
static const unsigned long long M = 1000000007ULL;
int n = 11, cnt = 0;
void go(int row, unsigned cols, unsigned d1, unsigned d2) {
    if (row == n) { ++cnt; return; }
    for (int c = 0; c < n; ++c)
        if (!((cols >> c) & 1) && !((d1 >> (row + c)) & 1) && !((d2 >> (row - c + n)) & 1))
            go(row + 1, cols | 1u << c, d1 | 1u << (row + c), d2 | 1u << (row - c + n));
}
pair<unsigned long long, unsigned long long> fib(unsigned long long k) {
    if (!k) return {0, 1};
    auto [x, y] = fib(k >> 1);
    unsigned long long c = x % M * ((2 * y % M + M - x % M) % M) % M;
    unsigned long long d = (x % M * (x % M) + y % M * (y % M)) % M;
    return (k & 1) ? make_pair(d, (c + d) % M) : make_pair(c, d);
}
int main() {
    go(0, 0, 0, 0);
    cout << cnt << " " << fib(1000000000000000000ULL).first << endl;
}
''',

"java": r'''
public class Main {
    static int n = 11, cnt = 0;
    static final long M = 1000000007L;
    static void go(int row, int cols, int d1, int d2) {
        if (row == n) { cnt++; return; }
        for (int c = 0; c < n; c++)
            if ((cols >> c & 1) == 0 && (d1 >> (row + c) & 1) == 0 && (d2 >> (row - c + n) & 1) == 0)
                go(row + 1, cols | 1 << c, d1 | 1 << (row + c), d2 | 1 << (row - c + n));
    }
    static long[] fib(long k) {
        if (k == 0) return new long[]{0, 1};
        long[] p = fib(k >> 1);
        long x = p[0] % M, y = p[1] % M;
        long c = x * ((2 * y % M + M - x) % M) % M;
        long d = (x * x % M + y * y % M) % M;
        return (k & 1) == 1 ? new long[]{d, (c + d) % M} : new long[]{c, d};
    }
    public static void main(String[] a) {
        go(0, 0, 0, 0);
        System.out.println(cnt + " " + fib(1000000000000000000L)[0]);
    }
}
''',

# Python solves the same two problems, then exercises the libraries the image
# ships. sqlglot is not optional here: the SQL question type depends on it.
"python3": r'''
import sys, json, math, re, sqlite3, hashlib, decimal, fractions, datetime, itertools, functools, collections
sys.setrecursionlimit(10000)
M = 10**9 + 7
n = 11
def go(row, cols, d1, d2, _c=[0]):
    if row == n:
        _c[0] += 1; return _c[0]
    for c in range(n):
        if cols >> c & 1 or d1 >> (row + c) & 1 or d2 >> (row - c + n) & 1: continue
        go(row + 1, cols | 1 << c, d1 | 1 << (row + c), d2 | 1 << (row - c + n))
    return _c[0]
@functools.lru_cache(maxsize=None)
def fib(k):
    if k == 0: return (0, 1)
    x, y = fib(k >> 1)
    c = x * ((2 * y - x) % M) % M
    d = (x * x + y * y) % M
    return (d, (c + d) % M) if k & 1 else (c, d)
print(go(0, 0, 0, 0), fib(10**18)[0])

# stdlib the grading templates lean on
assert decimal.Decimal("0.1") + decimal.Decimal("0.2") == decimal.Decimal("0.3")
assert fractions.Fraction(1, 3) + fractions.Fraction(1, 6) == fractions.Fraction(1, 2)
assert hashlib.sha256(b"x").hexdigest().startswith("2d711642")
assert json.loads(json.dumps({"a": [1, 2]}))["a"][1] == 2
assert re.findall(r"\d+", "a1b22c333") == ["1", "22", "333"]
assert collections.Counter("aab")["a"] == 2
assert list(itertools.islice(itertools.count(5), 3)) == [5, 6, 7]
assert math.isqrt(10**18) == 10**9
assert datetime.date(2026, 1, 1).isoformat() == "2026-01-01"
c = sqlite3.connect(":memory:")
c.execute("CREATE TABLE t(x int)"); c.executemany("INSERT INTO t VALUES(?)", [(i,) for i in range(100)])
assert c.execute("SELECT sum(x) FROM t").fetchone()[0] == 4950

# sqlglot: the SQL question type is built on it
import sqlglot
# the T-SQL forms students actually write, and what SQLite receives
for src, want in [
    ("SELECT TOP 3 a FROM t",      "SELECT a FROM t LIMIT 3"),
    ("SELECT ISNULL(a,0) FROM t",  "SELECT COALESCE(a, 0) FROM t"),
    ("SELECT [a] FROM [t]",        'SELECT "a" FROM "t"'),
    ("SELECT LEN(a) FROM t",       "SELECT LENGTH(CAST(a AS TEXT)) FROM t"),
]:
    got = sqlglot.transpile(src, read="tsql", write="sqlite")[0]
    assert got == want, f"{src!r} -> {got!r} != {want!r}"
# Nothing may reach stderr: Jobe reports any stderr output as a runtime error.
''',
}


def run(api: str, lang: str, src: str, apikey: str | None, timeout: int = 180,
        use_curl: bool = False):
    body = json.dumps({"run_spec": {"language_id": lang, "sourcecode": src,
                                    "input": "", "parameters": {}}}).encode()
    headers = {"Content-Type": "application/json"}
    if apikey:
        headers["X-API-KEY"] = apikey
    t0 = time.monotonic()
    if use_curl:
        # Cloudflare Bot Fight Mode rejects some clients by TLS fingerprint with
        # error 1010 -- User-Agent does not help. curl gets through; urllib does
        # not. Shell out when testing a Cloudflare-fronted endpoint.
        cmd = ["curl", "-sS", "-m", str(timeout), "-X", "POST", f"{api}/runs",
               "--data-binary", "@-"]
        for k, v in headers.items():
            cmd += ["-H", f"{k}: {v}"]
        try:
            out = subprocess.run(cmd, input=body, capture_output=True,
                                 timeout=timeout + 10).stdout
            d = json.loads(out)
        except Exception as e:
            return None, f"curl: {str(e)[:100]}", time.monotonic() - t0
        dt = time.monotonic() - t0
        if d.get("cmpinfo"):
            return None, "compile: " + d["cmpinfo"][:160].replace("\n", " "), dt
        if d.get("outcome") != 15:
            return None, f"outcome={d.get('outcome')} {(d.get('stderr') or '')[:140]}", dt
        return (d.get("stdout") or "").strip(), None, dt
    req = urllib.request.Request(f"{api}/runs", data=body, headers=headers)
    try:
        d = json.loads(urllib.request.urlopen(req, timeout=timeout).read())
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code} {e.read()[:120]!r}", time.monotonic() - t0
    dt = time.monotonic() - t0
    if d.get("cmpinfo"):
        return None, "compile: " + d["cmpinfo"][:160].replace("\n", " "), dt
    if d.get("outcome") != 15:
        return None, f"outcome={d.get('outcome')} {(d.get('stderr') or '')[:140]}", dt
    return (d.get("stdout") or "").strip(), None, dt


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("image", help="image to start, or - to use $JOBE_URL")
    ap.add_argument("--apikey", default=os.environ.get("JOBE_APIKEY"))
    ap.add_argument("--curl", action="store_true",
                    help="use curl (needed through Cloudflare: urllib is fingerprint-blocked)")
    a = ap.parse_args()

    cid, url = None, os.environ.get("JOBE_URL")
    try:
        if a.image != "-":
            cid = subprocess.check_output(["docker", "run", "-d", "-P", a.image], text=True).strip()
            port = subprocess.check_output(["docker", "port", cid, "80/tcp"],
                                           text=True).split(":")[-1].strip()
            url = f"http://127.0.0.1:{port}"
        api = f"{url}/jobe/index.php/restapi"
        for _ in range(90):
            try:
                urllib.request.urlopen(f"{api}/languages", timeout=3).read(); break
            except Exception:
                time.sleep(1)

        bad = 0
        for lang, src in PROGRAMS.items():
            out, err, dt = run(api, lang, src, a.apikey, use_curl=a.curl)
            if err:
                print(f"  {lang:<8} FAIL  {dt:5.2f}s  {err}"); bad += 1
            elif out != EXPECT:
                print(f"  {lang:<8} WRONG {dt:5.2f}s  want {EXPECT!r} got {out!r}"); bad += 1
            else:
                print(f"  {lang:<8} ok    {dt:5.2f}s  {out}")
        print("\n  PASS" if not bad else f"\n  FAIL ({bad})")
        return 1 if bad else 0
    finally:
        if cid:
            subprocess.run(["docker", "rm", "-f", cid],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


if __name__ == "__main__":
    sys.exit(main())
