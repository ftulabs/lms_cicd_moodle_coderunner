#!/bin/bash
# Convert AdventureWorksLT2019.bak to AdventureWorksLT2019.db
# Requires: Docker, Python 3, pip

set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BAK_FILE="${SCRIPT_DIR}/AdventureWorksLT2019.bak"
OUTPUT_DB="${SCRIPT_DIR}/AdventureWorksLT2019.db"
CONTAINER_NAME="mssql-adventureworks"
SA_PASSWORD="YourStrong@Passw0rd"
# URL-encode @ for connection string (otherwise breaks parsing)
SA_PASSWORD_ENC=$(python3 -c "import urllib.parse; print(urllib.parse.quote('${SA_PASSWORD}', safe=''))")

if [[ ! -f "$BAK_FILE" ]]; then
  echo "Error: $BAK_FILE not found"
  exit 1
fi

echo "=== Step 1: Start SQL Server in Docker ==="
docker rm -f "$CONTAINER_NAME" 2>/dev/null || true
docker run -e "ACCEPT_EULA=Y" -e "MSSQL_SA_PASSWORD=${SA_PASSWORD}" \
  -p 1433:1433 --name "$CONTAINER_NAME" -d \
  -v "${SCRIPT_DIR}:/bak" \
  mcr.microsoft.com/mssql/server:2019-latest

echo "Waiting for SQL Server to be ready (30s)..."
sleep 30

# sqlcmd path varies: mssql-tools18 (newer) or mssql-tools (older)
SQLCMD="/opt/mssql-tools18/bin/sqlcmd"
docker exec "$CONTAINER_NAME" test -x $SQLCMD 2>/dev/null || SQLCMD="/opt/mssql-tools/bin/sqlcmd"

echo "=== Step 2: Restore database from .bak ==="
# AdventureWorks LT 2019 uses logical names AdventureWorksLT2019_Data and AdventureWorksLT2019_Log
restore_sql="
RESTORE DATABASE AdventureWorksLT2019 FROM DISK = N'/bak/AdventureWorksLT2019.bak'
WITH MOVE 'AdventureWorksLT2019_Data' TO '/var/opt/mssql/data/AdventureWorksLT2019.mdf',
     MOVE 'AdventureWorksLT2019_Log' TO '/var/opt/mssql/data/AdventureWorksLT2019.ldf',
     REPLACE, NOUNLOAD;
"
if ! docker exec "$CONTAINER_NAME" $SQLCMD -S localhost -U sa -P "$SA_PASSWORD" -C -Q "$restore_sql" 2>/dev/null; then
  # Try without -C (older sqlcmd)
  docker exec "$CONTAINER_NAME" $SQLCMD -S localhost -U sa -P "$SA_PASSWORD" -Q "$restore_sql"
fi

echo "=== Step 3: Convert to SQLite ==="
# Use venv to avoid externally-managed-environment error
VENV_DIR="${SCRIPT_DIR}/.venv"
if [[ ! -d "$VENV_DIR" ]]; then
  python3 -m venv "$VENV_DIR"
  "$VENV_DIR/bin/pip" install pymssql sqlalchemy --quiet
fi
# Custom script handles SalesLT schema (db-to-sqlite only gets dbo)
export MSSQL_PASSWORD="$SA_PASSWORD"
export OUTPUT_DB="$OUTPUT_DB"
"$VENV_DIR/bin/python" "${SCRIPT_DIR}/mssql_to_sqlite.py"

echo "=== Step 4: Cleanup ==="
docker stop "$CONTAINER_NAME" 2>/dev/null || true
docker rm "$CONTAINER_NAME" 2>/dev/null || true

echo ""
echo "Done! Output: $OUTPUT_DB"
ls -la "$OUTPUT_DB"
