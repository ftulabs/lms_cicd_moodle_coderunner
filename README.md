# Moodle CodeRunner + AI Ops

Moodle deployment, course management, and AI-powered tooling for the FTU cluster.

This repository contains three loosely-coupled layers:

1. **Infrastructure** — Jobe sandbox (Docker Swarm) with sqlglot for MySQL/T-SQL support, HAProxy load balancer, frpc tunnels.
2. **Moodle plugins** — `webservice_mcp` (exposes Moodle web services over MCP/JSON-RPC 2.0) and `local_moopsext` (custom external functions for course ops and quiz import).
3. **AI tooling** — `mqc` Python CLI that converts teacher materials (docx/pdf/images) into live Moodle quizzes via the Xavier LLM cluster, orchestrated through a Claude Code agent.

## Architecture

```
Students → ftds.online (DigitalOcean VPS, frps)
              ├── ftds.online       → frpc tunnel → Swarm Leader → KVM VM (Moodle/Apache)
              │                                                      │
              │                                                      ├── webservice_mcp plugin
              │                                                      └── local_moopsext plugin
              │
              └── jobe.ftds.online  → frpc tunnel (Docker) → HAProxy LB → Jobe instances (per swarm node)

Teacher (Claude Code) ──→ mqc CLI ──→ Xavier LLM (<registry-host>:8888) ──→ Pydantic ──→ Moodle XML
                                                                                        │
                                                                                        ▼
                                                                       webservice_mcp (JSON-RPC 2.0)
                                                                                        │
                                                                                        ▼
                                                                          live quiz in course
```

- **Jobe** — code execution sandbox with sqlglot (MySQL/T-SQL → SQLite transpiler), runs globally across all swarm nodes
- **HAProxy** — load balancer with health checks (`inter 10s`, `fall 5`, `rise 2`)
- **frpc tunnel** — Docker swarm service exposing the LB to Moodle via `jobe.ftds.online`
- **webservice_mcp** — third-party Moodle plugin exposing external functions over JSON-RPC 2.0
- **local_moopsext** — our custom plugin with 8 external functions for clone/timeline/import/enrol/groups/announcements
- **Xavier** — Jetson AGX running `Qwen3.5-35B-A3B`, OpenAI-compatible API behind a cluster nginx proxy

> **Tailnet addressability (added 2026-04-21):** all the LAN hosts referenced above (`<registry-host>`, `<llm-host>`, etc.) are also reachable via MagicDNS on the FTU Headscale tailnet (`https://tailnet.example.com`):
> - `<registry-host>` → `<host>.tailnet` (server `x`)
> - `<llm-host>` → `<llm>.tailnet` (Xavier LLM)
> - `<worker-host>` → `<worker>.tailnet`
>
> LAN IPs still work unchanged. Use the tailnet name when you're running off-LAN (home, CI) and want DNS-resilient addressing; use the LAN IP when you're inside b411 or on the WG hub for fastest throughput. `ftds.online` DNS sits on Cloudflare (moved from Squarespace). Public ingress for `jobe.ftds.online` is now a Cloudflare Tunnel, not frp — the DigitalOcean droplet is retired. See `jobe/README.md`.

> **Important:** The `[jobe]` tunnel MUST only exist in the Docker swarm `coderunner_tunnel` service
> (which can resolve `lb` on the overlay network). Do NOT add a `[jobe]` section to the native
> frpc config at `/etc/frp/frpc.toml` on the swarm leader — it causes a "router config conflict".

## Quick Start

### 1. Infrastructure (Jobe + tunnel)

```bash
# Build custom Jobe image with sqlglot
docker build -t ${REGISTRY:-<registry-host>:5000}/jobe-sqlglot:latest ./jobe
docker push ${REGISTRY:-<registry-host>:5000}/jobe-sqlglot:latest

# Deploy Swarm stack
docker stack deploy -c docker-compose.yml coderunner

# Exclude a node from Jobe scheduling (e.g. embedded devices)
docker node update --label-add jobe.exclude=true <node-id>
```

### 2. Moodle plugins

**`webservice_mcp`** (third-party — from the zip in the repo root):
```bash
# Already deployed to /var/www/html/moodle/webservice/mcp on ftds_moodle
# Enabled in: Site admin → Server → Web services → Manage protocols → MCP
```

**`local_moopsext`** (our custom plugin):
```bash
./scripts/deploy_moopsext.sh
# - Uploads local/moopsext/ to /var/www/html/moodle/local/moopsext/
# - Runs Moodle upgrade to register external functions
# - Registers functions with the MCP service (id=3)
# - Runs a smoke test (list_activities on course 8)
```

### 3. MCP token and client config

The Moodle MCP server is callable at:
```
https://ftds.online/webservice/mcp/server.php?wstoken=<TOKEN>
```

Claude Code MCP server config (in `~/.claude.json`):
```json
{
  "mcpServers": {
    "moodle": {
      "type": "http",
      "url": "https://ftds.online/webservice/mcp/server.php?wstoken=9878bcbe8a849d88827bc48e8cfb533f"
    }
  }
}
```

After editing, restart Claude Code to load the new tools.

## Moodle MCP tools

A total of **25 tools** are exposed through the `moodle` MCP server:

### Core Moodle functions (13) — added manually to the MCP service
Standard Moodle external functions for read-only operations:
- `core_course_get_courses`, `get_contents`, `get_categories`, `search_courses`, `get_enrolled_courses_by_timeline_classification`
- `core_enrol_get_enrolled_users`
- `core_user_get_users`, `get_users_by_field`
- `core_webservice_get_site_info`
- `mod_assign_get_assignments`, `get_submissions`
- `mod_quiz_get_quizzes_by_courses`
- `gradereport_user_get_grade_items`

### Quiz attempt functions (4) — for grade/submission export
- `mod_quiz_get_user_attempts`
- `mod_quiz_get_attempt_review`
- `mod_quiz_get_attempt_data`
- `mod_quiz_get_attempt_summary`

### Custom operations (`local_moopsext`, 8)

| Tool | Purpose |
|------|---------|
| `local_moopsext_clone_course` | Clone a course without students/grades/logs, optionally set start date |
| `local_moopsext_list_activities` | List all date-bearing activities (quizzes, assignments, lessons, feedback, choice) with their current schedule |
| `local_moopsext_shift_dates` | Shift all activity dates in a course by ±N days |
| `local_moopsext_set_timeline` | Auto-distribute activities into weekly slots (modes: `section`, `order`, `map`) |
| `local_moopsext_import_quiz_xml` | Import Moodle question XML into a course question bank and optionally create a quiz |
| `local_moopsext_enroll_users` | Bulk enrol users by email / username / user id |
| `local_moopsext_generate_groups` | Auto-create N groups from enrolled students (random or alphabetical) |
| `local_moopsext_broadcast_announcement` | Post an announcement to the news forum of one or many courses |

All functions live under `local/moopsext/classes/external/`. To add a new one, write a PHP class, register it in `db/services.php`, bump `version.php`, and run `./scripts/deploy_moopsext.sh`.

## Course Operations

### Clone a course (CLI)

```bash
./scripts/clone-course.sh <source_id> <shortname> <fullname> [start_date] [category_id]
```

Run without arguments to list available courses. Requires SSH access to `ftds_moodle`.

**Example:**
```bash
# Clone CSDL for semester 2627-1
./scripts/clone-course.sh 8 "TIN313(2627-1)GD1.01" \
  "TIN313(2627-1)GD1.01 - CƠ SỞ DỮ LIỆU - Minh" "2026-09-01"
```

**What gets cloned:** activities, quizzes, questions, resources, files, question bank
**What gets excluded:** students, grades, logs, completion data, comments, badges

### Clone a course (via MCP, from Claude Code)

```
"Clone course 8 for next semester starting 2026-09-07, call it TIN313(2627-1)GD1.01"
```

The `moodle-ops` skill (`.claude/skills/moodle-ops/SKILL.md`) walks Claude through the full workflow: resolve source, call `clone_course`, call `set_timeline`, verify with `list_activities`.

### Export final-exam submissions and grades

```bash
# Export all attempts for final exams to per-student folders + class CSVs
./scripts/deploy_export_grades.sh
```

Produces `final_exams/{TIN313_CSDL,TIN314_Python}_Grades.zip` containing:
- `_All_Students.csv` — full gradebook
- `K60.csv`, `K61.csv`, `K62.FTU.csv`, `K63.FTU.csv` — per-class grade sheets
- `<userid>_<Name>/grades.csv` — per-student grade card

All student names are transliterated from Vietnamese to ASCII for filesystem safety (see `scripts/export_grades.php`).

## Moodle Quiz Converter (`mqc`)

Convert teacher lecture materials (`.docx`, `.pdf`, `.txt`, `.md`, `.png`, `.jpg`) into live Moodle quizzes via the Xavier LLM cluster.

### Pipeline

```
teacher files (docx/pdf/txt/png/jpg)
     │
     ▼
extractors    (python-docx, pypdf, pytesseract OCR)
     │
     ▼
xavier_client → Xavier Qwen3.5-35B-A3B (cluster proxy with bearer auth)
     │
     ▼
Pydantic QuizBundle (self-correcting retry on validation error)
     │
     ▼
xml_builder   (Moodle XML with CDATA, UTF-8 safe for Vietnamese)
     │
     ▼
import_quiz_xml  (via webservice_mcp → local_moopsext)
     │
     ▼
live Moodle quiz
```

### Install

```bash
cd tools/moodle_quiz_converter
python3 -m venv .venv
.venv/bin/pip install -e .
sudo apt-get install tesseract-ocr tesseract-ocr-vie   # for image OCR (optional)
```

### Environment

```bash
# Xavier — cluster nginx proxy (load balanced across Jetson + workers)
export XAVIER_BASE_URL="http://<registry-host>:8888/v1"
export XAVIER_API_KEY="910jqka2345678"
export XAVIER_MODEL="Qwen3.5-35B-A3B"

# Moodle MCP
export MOODLE_MCP_URL="https://ftds.online/webservice/mcp/server.php"
export MOODLE_MCP_TOKEN="9878bcbe8a849d88827bc48e8cfb533f"
```

### Commands

```bash
# Dump extracted text (debug)
mqc extract slides.docx

# Convert files → Moodle XML (local only)
mqc convert slides.docx -o quiz.xml
mqc convert chapter1.pdf chapter2.pdf -o combined.xml --hints "Focus on SQL joins"

# End-to-end: convert + upload + create a live quiz in Moodle
mqc upload slides.docx --course 8 --name "Week 3 Quiz" \
    --open "2026-09-15 08:00" --close "2026-09-21 23:59" --timelimit 1800

# Dry-run upload (prints XML without pushing)
mqc upload slides.docx --course 8 --name "Draft" --dry-run
```

### Supported question types

`multichoice` (single or multi-answer), `truefalse`, `shortanswer`, `numerical`, `essay`, `matching`.

All question types are defined as Pydantic models in `tools/moodle_quiz_converter/src/mqc/models.py` with per-type validators (e.g. single-answer multichoice must have exactly one correct answer; multi-select fractions must sum to 100). If Xavier returns invalid JSON, the client automatically retries once with the error message fed back to the model.

See `tools/moodle_quiz_converter/README.md` for the full CLI reference and the `mqc convert --hints` guide.

## Claude Code integration

### Agents

**`.claude/agents/quiz-converter.md`** — proactive subagent triggered by "convert this docx to a quiz", "upload lecture materials", "use Xavier to process files". Handles the full pipeline with dry-run → confirmation → upload → verification.

### Skills

**`.claude/skills/moodle-ops/SKILL.md`** — orchestration for clone / shift / set_timeline / list_activities / enrol / groups / broadcast workflows. Triggered by phrases like "clone course", "prepare for next semester", "reschedule by N days".

**`.claude/skills/moodle-quiz-converter/SKILL.md`** — delegates to the quiz-converter agent. Triggered by quiz-generation prompts.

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
├── docker-compose.yml                  # Swarm stack (Jobe + HAProxy + tunnel)
├── jobe/
│   ├── Dockerfile                      # Custom Jobe image (base + sqlglot)
│   ├── haproxy.cfg                     # HAProxy load balancer config
│   └── frpc.toml                       # frpc tunnel config (Jobe only)
│
├── webservice_mcp_moodle51_*.zip       # Third-party MCP webservice plugin (source)
├── mcp/                                # Extracted webservice_mcp plugin files (reference)
│
├── local/moopsext/                     # Custom Moodle local plugin
│   ├── version.php
│   ├── db/
│   │   ├── access.php                  # Capability definitions
│   │   └── services.php                # External function registry
│   ├── classes/external/
│   │   ├── clone_course.php
│   │   ├── list_activities.php
│   │   ├── shift_dates.php
│   │   ├── set_timeline.php
│   │   ├── import_quiz_xml.php
│   │   ├── enroll_users.php
│   │   ├── generate_groups.php
│   │   └── broadcast_announcement.php
│   └── lang/en/local_moopsext.php
│
├── tools/moodle_quiz_converter/        # Python package for AI quiz generation
│   ├── pyproject.toml
│   ├── README.md
│   ├── src/mqc/
│   │   ├── __init__.py
│   │   ├── cli.py                      # `mqc` command entry point
│   │   ├── extractors.py               # docx/pdf/txt/image text extraction
│   │   ├── xavier_client.py            # OpenAI client → Xavier
│   │   ├── models.py                   # Pydantic QuizBundle + question types
│   │   ├── xml_builder.py              # Moodle XML builder
│   │   └── moodle_client.py            # Thin MCP webservice client
│   └── tests/test_xml_builder.py
│
├── scripts/
│   ├── clone-course.sh                 # Shell wrapper for course cloning
│   ├── clone-course.php                # Moodle backup/restore PHP script (reference)
│   ├── deploy_moopsext.sh              # Install local_moopsext + register with MCP
│   ├── deploy_export_grades.sh         # Export grades + zip per-class CSVs
│   ├── export_grades.php               # Server-side grade exporter
│   ├── parse_grades_local.py           # Parse grades from downloaded attempt files
│   ├── update_sql_template.php         # CodeRunner template updater (sqlglot)
│   └── join-swarm.bat                  # Windows swarm-join helper
│
├── .claude/
│   ├── agents/quiz-converter.md        # Subagent for quiz conversion
│   └── skills/
│       ├── moodle-ops/SKILL.md         # Course operations skill
│       └── moodle-quiz-converter/SKILL.md
│
├── final_exams/                        # Generated grade zips (output)
└── adventureworks/                     # SQLite DB + CodeRunner quiz materials
```

## sqlglot (MySQL/T-SQL Support)

Students can write SQL in MySQL or SQL Server (T-SQL) syntax. The Jobe image includes
[sqlglot](https://github.com/tobymao/sqlglot) which transpiles to SQLite before execution.

The CodeRunner template uses `sqlglot.transpile(sql, read="tsql", write="sqlite")` to convert
T-SQL syntax (e.g. `TOP 5`, `ISNULL()`, square bracket identifiers) to SQLite equivalents.

| Student writes (T-SQL/MySQL) | Transpiled to (SQLite) |
|---|---|
| `SELECT TOP 5 Name FROM T` | `SELECT Name FROM T LIMIT 5` |
| `ISNULL(Color, 'N/A')` | `COALESCE(Color, 'N/A')` |
| `SELECT [Name] FROM [T]` | `SELECT "Name" FROM "T"` |
| `IFNULL(x, y)` | `COALESCE(x, y)` |
| Standard ANSI SQL | Passes through unchanged |

## Adding a new MCP tool

Any new Moodle operation follows the same recipe:

1. **Write the PHP class** at `local/moopsext/classes/external/<name>.php`:
   - Extend `core_external\external_api`
   - Define `execute_parameters()`, `execute_returns()`, `execute()`
2. **Register** in `local/moopsext/db/services.php` (add entry to `$functions` array)
3. **Bump** `local/moopsext/version.php` (last digit)
4. **Add the function name** to the list in `scripts/deploy_moopsext.sh`
5. **Deploy**: `./scripts/deploy_moopsext.sh` — uploads, runs Moodle upgrade, registers with MCP service, runs smoke test
6. **Restart Claude Code** so the MCP server picks up the new tool list

## Adding a new AI-backed conversion

1. Add a Pydantic model in `tools/moodle_quiz_converter/src/mqc/models.py`
2. Add a renderer function in `xml_builder.py` (if the new type emits different XML)
3. If the LLM needs guidance on when to use it, extend the system prompt in `xavier_client.py`
4. Add a unit test in `tools/moodle_quiz_converter/tests/`
5. Run `cd tools/moodle_quiz_converter && .venv/bin/python -m pytest`

## References

- Moodle External Functions API: https://moodledev.io/docs/apis/subsystems/external/functions
- Moodle Question XML format: https://docs.moodle.org/en/Moodle_XML_format
- Model Context Protocol: https://modelcontextprotocol.io/
- webservice_mcp plugin source: `mcp/` (extracted from the zip in the repo root)
- Xavier LLM cluster: documented in `~/.claude/skills/cluster/SKILL.md`
