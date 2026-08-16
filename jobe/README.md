# jobe

Sandboxed code execution for Moodle CodeRunner. Students submit source, Jobe
compiles and runs it under a throwaway uid with rlimits, and returns stdout.

## Topology

    internet
      -> Cloudflare edge          TLS, DDoS, no inbound port on site
      -> cloudflared (tunnel)     outbound-only, http2
      -> haproxy (lb)             sticky on X-CodeRunner-Job-Id
      -> jobe x N                 global service, one per eligible node
         + jobe-leader x 2        fallback replicas, pinned

No inbound port is opened anywhere. The tunnel dials out, so the site stays
behind NAT and the lab keeps its firewall closed.

Grading traffic is bursty and short-lived. Sticky routing exists so a multi-run
question lands on one worker; it is not a correctness requirement.

## Base images

Two, deliberately. They differ in exactly one axis: how much the reference
environment is allowed to drift.

| | base | libc | size | gcc | java | python |
|---|---|---|---|---|---|---|
| upstream jobeinabox | ubuntu:24.04 | glibc | 3.71 GB | 13.3 | 21.0.9 | 3.12.3 |
| `Dockerfile.ubuntu` | ubuntu:24.04 | glibc | **1.26 GB** | 13.3 | 21.0.11 | 3.12.3 |
| `Dockerfile.alpine` | alpine:3.21 | musl | **1.02 GB** | **14.2** | 21.0.10 | 3.12.14 |

Read that table twice before reaching for Alpine. Trimming the language set on
Ubuntu removes 2.45 GB. Swapping glibc for musl on top of that removes a further
0.24 GB, and moves the C compiler a whole major version. **The base was never the
problem; the package list was.** Alpine is a 6% cut bought with a toolchain
change; the trim is a 66% cut bought with nothing.

Student code is graded on exact output, so the toolchain is a contract, not an
implementation detail. Ubuntu LTS freezes that contract for years. Alpine does
not: it tracks newer gcc and Python, which changes default language standards,
warnings, and stdlib behaviour under the students' feet. Alpine also swaps glibc
for musl.

Use Ubuntu for teaching. Use Alpine when image size dominates and the course
does not depend on exact compiler behaviour.

## Why the upstream image is large, and why these are not

Upstream jobeinabox installs every language it can reach. That lands near
3.7 GB, and almost none of it is compilers:

    default-jdk       -> openjdk-21-jre (non-headless) -> libgl1 -> mesa -> llvm20
    octave            -> Qt5, FLTK, GLEW, gl2ps        (819 MB, 309 packages)
    python3-opencv    -> libopencv-viz -> libvtk9.1
    libamdhip64-5     -> libamd-comgr2                 (AMD ROCm, never used)
    libllvm17t64                                       (orphan, no reverse deps)

A code grader has no display. Take the *headless* JDK, drop the languages that
are not taught, and the graphics stack has nothing left to hang off. gcc, g++
and the JDK are the cheap part.

## Language set

C, C++, Java, Python 3, SQL. Not a guess -- the question bank says so:

| coderunnertype | uses |
|---|---|
| `sql_AdventureWorksLT2019` (+ variant) | 666,451 |
| `python3` | 2,901 |
| `cpp_program` | 10 |
| `octave_function`, `pascal_*`, `php` | 1 each |

Octave cost 819 MB and a Qt/GL stack to serve a single question. nodejs was
installed and never used at all.

SQL is not a server. CodeRunner transpiles T-SQL/MySQL to SQLite with `sqlglot`
and executes against a local database file, so the requirement is
`python3 + sqlglot + sqlite3`.

PHP and Apache are present because they are Jobe's own runtime, not because PHP
is offered to students.

Add a language at build time rather than editing the file:

    docker build -f Dockerfile.ubuntu \
      --build-arg EXTRA_APT="nodejs" \
      --build-arg EXTRA_PIP="numpy pandas" -t jobe .

Reinstate these only when a course needs them; they are the expensive ones:
`octave`, `python3-opencv`, `python3-sklearn`, `python3-matplotlib`.

## Porting Jobe off Debian

Jobe assumes Debian in five places. All are fixed in `Dockerfile.alpine`, and
all failed in ways that named the wrong culprit:

| assumption | symptom |
|---|---|
| `useradd` exists | install aborts; busybox has `adduser`, `shadow` has `useradd` |
| `ps aux` puts USER in column 1 | busybox puts PID there, so web-user detection matches nothing |
| web server runs as `/usr/sbin/httpd` | started via PATH, argv[0] is `httpd`, the grep misses |
| PHP bundles tokenizer, sysvsem, ctype | every route 500s with `undefined function token_get_all()`; ctype only fails once a question ships a support file |
| `exec('bash prog.cmd')` | no bash, exec fails silently, caller reports a *missing file* |

Plus: Alpine's httpd denies the filesystem by default, and without `acl` the
installer's `setfacl` calls vanish and runs die with EACCES on `__pycache__`.

None of it is hard. None of it is a one-line `FROM` change either.

## Runner environment

Jobe's installer creates `jobe00..jobeNN` service accounts and builds
`runguard`, a setuid helper that applies rlimits and drops privileges before
exec. One submission, one uid, no reuse. `--max_uid=500` bounds the pool.

Concurrency is bounded by that uid pool, not by the container. Memory is bounded
by the orchestrator, not by Jobe. Set both.

## Secrets

API keys are injected at boot by `docker-entrypoint.sh`, from
`/run/secrets/api_keys` or `$JOBE_API_KEYS`. They are never built into a layer:
a key in an image layer is readable by anyone who can pull the image, and it
makes the image un-shareable and un-cacheable.

No key supplied means Jobe runs open. That is fine on a private overlay and not
fine anywhere else.

## Cloudflare tunnel

`cloudflared.yml` pins `protocol: http2`. The default is QUIC over UDP 7844,
which flaps on links that throttle UDP and produces a steady drip of
`failed to dial to edge with quic: timeout`.

Do not route a Headscale control plane through this tunnel. The edge strips
`Upgrade: tailscale-control-protocol` and the noise handshake dies. Control
planes need a direct A record.

## Build and deploy

    docker build -f jobe/Dockerfile.ubuntu -t $REGISTRY/jobeinabox:latest jobe/
    docker push $REGISTRY/jobeinabox:latest
    docker stack deploy -c docker-compose.yml coderunner

The build clones Jobe at `JOBE_VERSION` (default `master`). Pin a tag for
anything you intend to reproduce.

## Tests

`smoke-test.sh <image>` compiles and runs one submission per language. A
container that starts but cannot compile C is a failed build.

`sql-regression-test.sh <image> <db>` replays a real T-SQL submission through
sqlglot and the sqlite3 CLI and diffs against the expected output stored in the
question bank, byte for byte. SQL is >99% of usage and is graded on exact text,
so this is the test that actually protects grades. Both run in CI on both bases.

`stress-test.py <image> <db>` ramps concurrency against the same SQL workload.

Measured per container, 24-thread host:

| concurrency | req/s | p50 | p95 |
|---|---|---|---|
| 1 | 2.4 | 0.42s | 0.44s |
| 8 | 19.2 | 0.41s | 0.45s |
| 16 | 30.3 | 0.42s | 0.74s |
| 24 | 33.3 | 0.48s | 1.42s |
| 32 | 31.9 | 0.45s | 1.49s |
| 128 | 28.8 | 1.93s | 3.92s |

Throughput saturates near 16–24 concurrent at roughly 33 req/s; past that,
latency grows and throughput does not. **Jobe queues rather than rejecting** —
zero overload responses and zero errors all the way to 128 concurrent, so the
capacity signal is latency, never a sandbox error the student can see. Alpine
tracks Ubuntu within about 5%.

`jobe_max_users` is 16, below the host's 24 threads. Raising it buys little:
24 concurrent already yields only ~10% more throughput than 16.

Note both bases pass the SQL regression despite shipping different sqlite3 releases
(3.45 vs 3.48). That is one query, not a proof: `.mode column` widths and header
rules are formatting decisions that can shift between releases. Widen this test
before trusting a base bump.
