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

### [x] Claude Code integration
- `.claude/skills/moodle-ops/SKILL.md` — orchestration for course operations (clone, shift, timeline, list, enrol, groups, broadcast)

## Standing infrastructure items

### [x] Jobe sandbox (Docker Swarm + sqlglot)

**Goal:** Let students write SQL in MySQL or T-SQL syntax (TOP N, ISNULL, [brackets], etc.)
while the backend executes on SQLite.

**Implementation:**
- Custom Jobe Docker image (`jobe/Dockerfile`) with sqlglot pre-installed
- CodeRunner template transpiles student SQL via `sqlglot.transpile(sql, read="tsql", write="sqlite")`
- HAProxy LB + Cloudflare Tunnel exposing `jobe.ftds.online`

### [x] Tunnel hostname conflict

**Symptom:** "Error from the sandbox [jobesandbox]: Unexpected error while executing your code"

**Root cause:** two tunnel clients both claimed `jobe.ftds.online`:
- A host-level client — pointed at `lb:80` but could not resolve `lb`, which only exists on the Docker overlay
- The swarm service (`coderunner_tunnel`) — could resolve `lb`, but lost the hostname to the other client

**Fix:** Remove the `[jobe]` section from any host-level tunnel client. Only the Docker swarm service should own `jobe.ftds.online` route.

### [x] Public ingress moved to Cloudflare Tunnel

The previous frp relay and its VPS are gone. `jobe.ftds.online` now goes
CF edge -> `cloudflared` (swarm service `tunnel`, on `jobe_net`) -> `lb` -> jobe.
Config in `jobe/cloudflared.yml`; credentials stay out of git as the external
swarm secret `cloudflared_creds`.

Pinned to `protocol: http2`. The QUIC default (UDP 7844) flaps on links that
throttle UDP and produces a steady drip of `failed to dial to edge with quic`.

**Do NOT** route a tailnet control plane through this tunnel — the edge strips
`Upgrade: tailscale-control-protocol` and the handshake dies. That endpoint
stays a direct A record.

## Backlog

### [ ] Add more `local_moopsext` functions
Ideas that follow the same recipe (write class → register → deploy):
- `archive_course` — backup + gradebook export + zip (supersedes manual clone+delete)
- `copy_questions` — selectively migrate questions between category IDs
- `quiz_stats` — aggregate attempt stats for a quiz (avg, median, distribution) without pulling raw rows
- `activity_completion_report` — per-student activity completion matrix for a course
- `bulk_reset_attempts` — clear quiz attempts for a user list (e.g. after a server-side issue)

### [ ] Observability
- Log every MCP call to a rotating file on the Moodle server for debugging

## Operational notes

- The Moodle MCP service (id=3) has `restrictedusers=1` and `downloadfiles=1`. Adding new authorized users goes through the Moodle admin UI.
- When adding a new external function, bump `local/moopsext/version.php` before running the deploy script — otherwise the upgrade step is a no-op and the new function won't appear in the database.
- The LLM proxy does weighted round-robin across backends. Prefer the largest model for the quiz converter: it produces cleaner structured JSON.
