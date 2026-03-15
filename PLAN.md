# Moodle CodeRunner — Plan

## Current Issues & Fixes

### 1. Jobe Sandbox Error (FIXED — needs manual sudo step)

**Symptom:** "Error from the sandbox [jobesandbox]: Unexpected error while executing your code"

**Root cause:** Two frpc clients both claim `jobe.ftds.online` on the frps server at 152.42.194.3:7777:
- Native systemd frpc (`/etc/frp/frpc.toml`) — has `[jobe]` section pointing to `lb:80`, but can't resolve `lb` (Docker overlay hostname)
- Docker swarm frpc (`coderunner_tunnel`) — CAN resolve `lb` on overlay, but gets "router config conflict"

**Fix:** Remove `[jobe]` section from native frpc config on swarm leader:
```bash
# SSH to swarm leader
ssh ftds

# Edit /etc/frp/frpc.toml — remove the [jobe] section entirely
sudo nano /etc/frp/frpc.toml

# Restart native frpc
sudo systemctl restart frpc

# Then force-restart the Docker tunnel to pick up the freed route
docker service update --force coderunner_tunnel
```

The new `/etc/frp/frpc.toml` is already prepared at `/tmp/frpc.toml` on the swarm leader:
```bash
sudo cp /tmp/frpc.toml /etc/frp/frpc.toml && sudo systemctl restart frpc
docker service update --force coderunner_tunnel
```

**Status:** [ ] Waiting for manual sudo execution on swarm leader

### 2. sqlglot for MySQL/T-SQL Support (READY TO DEPLOY)

**Goal:** Let students write SQL in MySQL or T-SQL syntax (TOP N, ISNULL, [brackets], etc.)
while the backend executes on SQLite.

**Approach:**
- Custom Jobe Docker image (`jobe/Dockerfile`) with sqlglot pre-installed
- Updated CodeRunner template transpiles student SQL via `sqlglot.transpile(sql, read="tsql", write="sqlite")`

**Deployment steps:**
```bash
# 1. Build & push custom image (on swarm leader)
cd /path/to/moodle-coderunner
docker build -t <registry-host>:5000/jobe-sqlglot:latest ./jobe
docker push <registry-host>:5000/jobe-sqlglot:latest

# 2. Redeploy stack
docker stack deploy -c docker-compose.yml coderunner

# 3. Update Moodle template (on Moodle VM)
ssh ftds_moodle
cd /var/www/html/moodle
php /path/to/scripts/update_sql_template.php
```

**Status:** [ ] Ready for build & deploy

## What sqlglot Handles

| Student writes (T-SQL/MySQL) | Transpiled to (SQLite) |
|---|---|
| `SELECT TOP 5 Name FROM T` | `SELECT Name FROM T LIMIT 5` |
| `ISNULL(Color, 'N/A')` | `COALESCE(Color, 'N/A')` |
| `SELECT [Name] FROM [T]` | `SELECT "Name" FROM "T"` |
| `IFNULL(x, y)` | `COALESCE(x, y)` |
| Standard ANSI SQL | Passes through unchanged |
