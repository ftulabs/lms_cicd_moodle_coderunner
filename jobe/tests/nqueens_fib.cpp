// Same two problems as the C case. Also proves <bits/stdc++.h> resolves, which
// competitive-programming submissions almost always open with.
// Expected: 2680 209783453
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
