/* n-queens(11) by bitmask pruning, then fib(10^18) mod 1e9+7 by fast doubling.
 * Every language here solves the same two problems and must print the same
 * line, so a wrong answer localises to one toolchain rather than the harness.
 * Expected: 2680 209783453 */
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

/* returns (F(k), F(k+1)); exercises 64-bit overflow behaviour under mod */
static void fib(uint64_t k, uint64_t *a, uint64_t *b) {
    if (!k) { *a = 0; *b = 1; return; }
    uint64_t x, y; fib(k >> 1, &x, &y);
    uint64_t c = x * ((2 * y % M + M - x % M) % M) % M;
    uint64_t d = (x * x + y * y) % M;
    if (k & 1) { *a = d; *b = (c + d) % M; } else { *a = c; *b = d; }
}

int main(void) {
    go(0, 0, 0, 0);
    uint64_t a, b;
    fib(1000000000000000000ULL, &a, &b);
    printf("%d %llu\n", cnt, (unsigned long long)a);
    return 0;
}
