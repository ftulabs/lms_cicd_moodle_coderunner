# Moodle CodeRunner — Project Plan

Status legend: `[x]` done · `[ ]` pending · `[~]` in progress

## Recently shipped (2026-04)

### [x] MCP server for Moodle
- Installed the `webservice_mcp` third-party plugin at `/var/www/html/moodle/webservice/mcp`
- Enabled MCP protocol + REST protocol
- Created `mcp_service` external service (id=3) with a permanent admin token
- Added 13 core Moodle read functions to the service
- Added 4 `mod_quiz_*` functions for attempt/grade export
- Verified tools visible to Claude Code at `https://ftds.online/webservice/mcp/server.php`

### [x] Grade export tooling
- Per-student attempt export including CodeRunner source code
- Vietnamese name transliteration (NFC → ASCII) for filesystem safety
- Per-class CSVs grouped by batch prefix (K60, K61, K62.FTU, K63.FTU)
- `scripts/export_grades.php` + `scripts/deploy_export_grades.sh` + `scripts/parse_grades_local.py`
- Output lives at `final_exams/{course}_Grades.zip`

### [x] `local_moopsext` plugin (custom Moodle external functions)
Installed at `/var/www/html/moodle/local/moopsext/` with 8 functions registered on the MCP service:

| Function | Purpose |
|---|---|
| `clone_course` | Wraps backup/restore + metadata update (ports the CLI logic into an external function) |
| `list_activities` | List quizzes/assignments/lessons/feedback/choice with dates |
| `shift_dates` | Shift all activity dates by ±N days + update calendar events |
| `set_timeline` | Distribute activities into weekly slots (section / order / map modes) |
| `import_quiz_xml` | Import Moodle question XML + optionally auto-create a quiz |
| `enroll_users` | Bulk enrol by email / username / id |
| `generate_groups` | Auto-create N groups from enrolled students |
| `broadcast_announcement` | Post to news forum of one or multiple courses |

Deployment: `./scripts/deploy_moopsext.sh` (uploads, runs `admin/cli/upgrade.php`, registers with MCP service, runs a smoke test on course 8).

### [x] AI quiz converter (`mqc` CLI)
Python package at `tools/moodle_quiz_converter/`:
- **Extractors**: `python-docx`, `pypdf`, `pytesseract` (image OCR with `vie+eng`)
- **Xavier client**: OpenAI-compatible HTTP client pointing at `http://<registry-host>:8888/v1` (Qwen3.5-35B-A3B)
- **Pydantic models**: 6 question types (`multichoice`, `truefalse`, `shortanswer`, `numerical`, `essay`, `matching`) with per-type validators
- **Self-correcting validation**: on Pydantic error, feeds the error back to Xavier for one retry
- **XML builder**: Moodle-spec XML with CDATA (UTF-8 safe for Vietnamese)
- **Moodle client**: calls `local_moopsext_import_quiz_xml` over MCP
- **CLI**: `mqc extract | convert | upload`

Unit tests (`tests/test_xml_builder.py`) cover XML generation, validator rules, and Vietnamese text round-trip — all green.

Live verification: sample SQL lecture text → Xavier → 7 validated questions → XML → imported as a live quiz on a test course (sumgrades=7, confirmed).

### [x] Claude Code integration
- `.claude/agents/quiz-converter.md` — proactive subagent handling dry-run + confirmation + upload + verification
- `.claude/skills/moodle-ops/SKILL.md` — orchestration for course operations (clone, shift, timeline, list, enrol, groups, broadcast)
- `.claude/skills/moodle-quiz-converter/SKILL.md` — delegates to the quiz-converter agent

## Standing infrastructure items

### [x] Jobe sandbox (Docker Swarm + sqlglot)

**Goal:** Let students write SQL in MySQL or T-SQL syntax (TOP N, ISNULL, [brackets], etc.)
while the backend executes on SQLite.

**Implementation:**
- Custom Jobe Docker image (`jobe/Dockerfile`) with sqlglot pre-installed
- CodeRunner template transpiles student SQL via `sqlglot.transpile(sql, read="tsql", write="sqlite")`
- HAProxy LB + frpc tunnel exposing `jobe.ftds.online`

### [x] frpc tunnel conflict resolution

**Symptom:** "Error from the sandbox [jobesandbox]: Unexpected error while executing your code"

**Root cause:** Two frpc clients both claimed `jobe.ftds.online` on the frps server:
- Native systemd frpc (`/etc/frp/frpc.toml`) — had `[jobe]` section pointing to `lb:80` but couldn't resolve `lb` (Docker overlay hostname)
- Docker swarm frpc (`coderunner_tunnel`) — could resolve `lb` on overlay, but got "router config conflict"

**Fix:** Remove `[jobe]` section from the native frpc config on the swarm leader. Only the Docker swarm service should own the `jobe.ftds.online` route.

### [x] Migrate frp tunnels on DigitalOcean → Cloudflare Tunnel

The DigitalOcean droplet is retired. `jobe.ftds.online` now goes CF edge →
`cloudflared` (swarm service `tunnel`, on `jobe_net`) → `lb` → jobe. Config in
`jobe/cloudflared.yml`; credentials stay out of git as the external swarm secret
`cloudflared_creds`.

Pinned to `protocol: http2`. The QUIC default (UDP 7844) flaps on the FTU LAN and
produces a steady drip of `failed to dial to edge with quic: timeout`.

**Do NOT** route Headscale (`tailnet.example.com`) through CF Tunnel — the edge
strips `Upgrade: tailscale-control-protocol` and the noise handshake dies. That
endpoint stays a direct A record (DNS-only/grey cloud).

## Backlog

### [ ] Add more `local_moopsext` functions
Ideas that follow the same recipe (write class → register → deploy):
- `archive_course` — backup + gradebook export + zip (supersedes manual clone+delete)
- `copy_questions` — selectively migrate questions between category IDs
- `quiz_stats` — aggregate attempt stats for a quiz (avg, median, distribution) without pulling raw rows
- `activity_completion_report` — per-student activity completion matrix for a course
- `bulk_reset_attempts` — clear quiz attempts for a user list (e.g. after a server-side issue)

### [ ] Expand `mqc` with more input sources
- `.pptx` support via `python-pptx`
- Scanned-PDF OCR fallback (detect low-text pages, run tesseract per page)
- Vision model route for image-heavy worksheets (would require a multimodal model — Xavier is text-only today)

### [ ] Quiz-generation hints library
Small library of domain-specific hint presets so the agent can pick the right style per course:
- `--preset sql` — emphasise correct SQL syntax, mix shortanswer + multichoice
- `--preset python` — code completion questions, emphasise edge cases
- `--preset db-theory` — matching + multichoice for definitions

### [ ] Observability
- Log every MCP call to a rotating file on the Moodle server for debugging
- Add a `--verbose` flag to `mqc` that dumps the raw Xavier response alongside the XML

## Operational notes

- The Moodle MCP service (id=3) has `restrictedusers=1` and `downloadfiles=1`. Adding new authorized users goes through the Moodle admin UI.
- When adding a new external function, bump `local/moopsext/version.php` before running the deploy script — otherwise the upgrade step is a no-op and the new function won't appear in the database.
- The cluster SSH jump host at `ftds.online:420` may occasionally refuse connections after long idle periods; reconnect with `ssh ftds` or wait a few seconds and retry.
- Xavier's cluster proxy (`<registry-host>:8888`) does weighted round-robin between the Jetson (weight=5) and smaller workers (weight=2). For the quiz converter we prefer the Jetson path because Qwen3.5-35B produces cleaner structured JSON than the 2B worker model.
