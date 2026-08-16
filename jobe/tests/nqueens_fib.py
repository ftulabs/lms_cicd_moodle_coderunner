# Same two problems as the C case, plus the libraries this image actually ships.
# Nothing may reach stderr: Jobe reports any stderr output as a runtime error,
# whatever the exit status.
# Expected: 2680 209783453
import sys, json, math, re, sqlite3, hashlib, decimal, fractions, datetime
import itertools, functools, collections

sys.setrecursionlimit(10000)
M = 10**9 + 7
n = 11


def go(row, cols, d1, d2, _c=[0]):
    if row == n:
        _c[0] += 1
        return _c[0]
    for c in range(n):
        if cols >> c & 1 or d1 >> (row + c) & 1 or d2 >> (row - c + n) & 1:
            continue
        go(row + 1, cols | 1 << c, d1 | 1 << (row + c), d2 | 1 << (row - c + n))
    return _c[0]


@functools.lru_cache(maxsize=None)
def fib(k):
    if k == 0:
        return (0, 1)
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

con = sqlite3.connect(":memory:")
con.execute("CREATE TABLE t(x int)")
con.executemany("INSERT INTO t VALUES(?)", [(i,) for i in range(100)])
assert con.execute("SELECT sum(x) FROM t").fetchone()[0] == 4950

# sqlglot underpins the SQL question type; assert the exact translations
# students depend on, not just that it imports.
import sqlglot

for src, want in [
    ("SELECT TOP 3 a FROM t",     "SELECT a FROM t LIMIT 3"),
    ("SELECT ISNULL(a,0) FROM t", "SELECT COALESCE(a, 0) FROM t"),
    ("SELECT [a] FROM [t]",       'SELECT "a" FROM "t"'),
    ("SELECT LEN(a) FROM t",      "SELECT LENGTH(CAST(a AS TEXT)) FROM t"),
]:
    got = sqlglot.transpile(src, read="tsql", write="sqlite")[0]
    assert got == want, f"{src!r} -> {got!r} != {want!r}"
