# Moodle CodeRunner

Moodle CodeRunner (Jobe sandbox) deployment and course management tools for the FTU cluster.

## Architecture

```
Moodle (ftds.online) → frpc tunnel → HAProxy LB → Jobe instances (1 per node)
```

- **Jobe** — code execution sandbox, runs globally across all swarm nodes
- **HAProxy** — load balancer with health checks (`inter 10s`, `fall 5`, `rise 2`)
- **frpc tunnel** — exposes the LB to Moodle via `jobe.ftds.online`

## Deploy

```bash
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
