# Moodle CodeRunner

Moodle CodeRunner (Jobe sandbox) deployment and course management tools for the FTU cluster.

## Architecture

```
Students → ftds.online (DigitalOcean VPS, frps)
              ├── ftds.online       → frpc tunnel → Swarm Leader → KVM VM (Moodle/Apache)
              └── jobe.ftds.online  → frpc tunnel (Docker) → HAProxy LB → Jobe instances (1 per swarm node)
```

- **Jobe** — code execution sandbox with sqlglot (MySQL/T-SQL → SQLite transpiler), runs globally across all swarm nodes
- **HAProxy** — load balancer with health checks (`inter 10s`, `fall 5`, `rise 2`)
- **frpc tunnel** — Docker swarm service exposing the LB to Moodle via `jobe.ftds.online`

> **Important:** The `[jobe]` tunnel MUST only exist in the Docker swarm `coderunner_tunnel` service
> (which can resolve `lb` on the overlay network). Do NOT add a `[jobe]` section to the native
> frpc config at `/etc/frp/frpc.toml` on the swarm leader — it causes a "router config conflict".

## Build & Deploy

```bash
# Build custom Jobe image with sqlglot
docker build -t ${REGISTRY:-<registry-host>:5000}/jobe-sqlglot:latest ./jobe
docker push ${REGISTRY:-<registry-host>:5000}/jobe-sqlglot:latest

# Deploy stack
docker stack deploy -c docker-compose.yml coderunner
```

To exclude a node (e.g. embedded devices with unreliable networking):
```bash
docker node update --label-add jobe.exclude=true <node-id>
```

## Clone a Course

Clone an existing course for a new semester (content only — no students, grades, or logs):

```bash
./scripts/clone-course.sh <source_id> <shortname> <fullname> [start_date] [category_id]
```

Run without arguments to list available courses. Requires SSH access to `moodle_pointer`.

**Example:**
```bash
# Clone CSDL for semester 2627-1
./scripts/clone-course.sh 8 "TIN313(2627-1)GD1.01" \
  "TIN313(2627-1)GD1.01 - CƠ SỞ DỮ LIỆU - Minh" "2026-09-01"

# Clone Python for semester 2627-1
./scripts/clone-course.sh 12 "TIN314(2627-1)GD1.01" \
  "TIN314(2627-1)GD1.01 - LẬP TRÌNH PYTHON - Minh" "2026-09-01"
```

**What gets cloned:** activities, quizzes, questions, resources, files, question bank
**What gets excluded:** students, grades, logs, completion data, comments, badges

## AdventureWorks Database

The `adventureworks/` directory contains the AdventureWorksLT SQLite database and quiz materials used for SQL CodeRunner questions.

- `AdventureWorksLT2019.db` — SQLite database (converted from SQL Server `.bak`)
- `AdventureWorksLT_schema.md` — ER diagram and table summary
- `sql_quizzes.xml` — Moodle XML quiz export (importable via Moodle question bank)
- `quiz7.xml` ... `quiz11.xml` — Individual quiz exports
- `schema_zoomable.html` — Interactive zoomable schema diagram

Tables use `SalesLT_` prefix (e.g. `SELECT * FROM SalesLT_Product;`).

## Directory Structure

```
├── docker-compose.yml          # Swarm stack (Jobe + HAProxy + tunnel)
├── jobe/
│   ├── Dockerfile              # Custom Jobe image (base + sqlglot)
│   ├── haproxy.cfg             # HAProxy load balancer config
│   └── frpc.toml               # frpc tunnel config
├── scripts/
│   ├── clone-course.sh         # Shell wrapper for course cloning
│   └── clone-course.php        # Moodle backup/restore PHP script
└── adventureworks/
    ├── AdventureWorksLT2019.db # SQLite database
    ├── sql_quizzes.xml         # Quiz questions (Moodle XML)
    ├── convert_bak_to_db.sh    # .bak → .db conversion script
    └── ...
```

## sqlglot (MySQL/T-SQL Support)

Students can write SQL in MySQL or SQL Server (T-SQL) syntax. The Jobe image includes
[sqlglot](https://github.com/tobymao/sqlglot) which transpiles to SQLite before execution.

The CodeRunner template uses `sqlglot.transpile(sql, read="tsql", write="sqlite")` to convert
T-SQL syntax (e.g. `TOP 5`, `ISNULL()`, square bracket identifiers) to SQLite equivalents.
