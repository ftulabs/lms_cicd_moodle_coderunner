// Same two problems as the C case, on the JVM.
// Expected: 2680 209783453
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

    public static void main(String[] args) {
        go(0, 0, 0, 0);
        System.out.println(cnt + " " + fib(1000000000000000000L)[0]);
    }
}
