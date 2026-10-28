#!/usr/bin/env bash
# Install the local_moopsext plugin on the Moodle server and register its
# external functions with the MCP web service.
#
# Prerequisites: SSH access to ftds_moodle (via ProxyJump ftds)

set -euo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MOODLE_HOST="ftds_moodle"
MOODLE_ROOT="/var/www/html/moodle"
MCP_SERVICE_ID="${MCP_SERVICE_ID:-3}"

echo "=== Step 1/4: Upload plugin files ==="
ssh "$MOODLE_HOST" "rm -rf /tmp/moopsext && mkdir -p /tmp/moopsext"
scp -r -q "$REPO/local/moopsext/." "$MOODLE_HOST:/tmp/moopsext/"
ssh "$MOODLE_HOST" "sudo rm -rf $MOODLE_ROOT/local/moopsext \
    && sudo cp -r /tmp/moopsext $MOODLE_ROOT/local/moopsext \
    && sudo chown -R www-data:www-data $MOODLE_ROOT/local/moopsext \
    && rm -rf /tmp/moopsext"

echo "=== Step 2/4: Run Moodle upgrade ==="
ssh "$MOODLE_HOST" "sudo -u www-data php $MOODLE_ROOT/admin/cli/upgrade.php --non-interactive" | grep -iE 'moopsext|error' || true

echo "=== Step 3/4: Register functions with MCP service ==="
ssh "$MOODLE_HOST" "sudo -u www-data php -r \"
define('CLI_SCRIPT', true);
require('$MOODLE_ROOT/config.php');
global \\\$DB;

\\\$functions = [
    'local_moopsext_clone_course',
    'local_moopsext_shift_dates',
    'local_moopsext_list_activities',
    'local_moopsext_set_timeline',
    'local_moopsext_import_quiz_xml',
    'local_moopsext_enroll_users',
    'local_moopsext_generate_groups',
    'local_moopsext_broadcast_announcement',
];

foreach (\\\$functions as \\\$fname) {
    if (!\\\$DB->record_exists('external_functions', ['name' => \\\$fname])) {
        echo 'NOT FOUND in external_functions: ' . \\\$fname . PHP_EOL;
        continue;
    }
    if (\\\$DB->record_exists('external_services_functions', ['externalserviceid' => $MCP_SERVICE_ID, 'functionname' => \\\$fname])) {
        echo 'Already registered: ' . \\\$fname . PHP_EOL;
        continue;
    }
    \\\$sf = new stdClass();
    \\\$sf->externalserviceid = $MCP_SERVICE_ID;
    \\\$sf->functionname = \\\$fname;
    \\\$DB->insert_record('external_services_functions', \\\$sf);
    echo 'Registered: ' . \\\$fname . PHP_EOL;
}
\""

echo "=== Step 4/4: Smoke test (list_activities on course 8) ==="
TOKEN="$(ssh "$MOODLE_HOST" "sudo -u www-data php -r \"
define('CLI_SCRIPT', true);
require('$MOODLE_ROOT/config.php');
global \\\$DB;
\\\$t = \\\$DB->get_record('external_tokens', ['externalserviceid' => $MCP_SERVICE_ID], 'token', IGNORE_MULTIPLE);
echo \\\$t->token;
\"")"

curl -s -X POST "https://ftds.online/webservice/mcp/server.php?wstoken=$TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","method":"tools/call","params":{"name":"local_moopsext_list_activities","arguments":{"courseid":8}},"id":1}' \
  | python3 -c "
import json, sys
r = json.load(sys.stdin)
if 'error' in r:
    print('ERROR:', r['error'])
    sys.exit(1)
data = json.loads(r['result']['content'][0]['text'])['result']
print(f\"Course: [{data['courseid']}] {data['shortname']}\")
print(f\"Activities with dates: {len(data['activities'])}\")
for a in data['activities'][:5]:
    print(f\"  {a['modname']:8} {a['name'][:50]:50} {a['timeopen_iso']} → {a['timeclose_iso']}\")
if len(data['activities']) > 5:
    print(f\"  ... and {len(data['activities']) - 5} more\")
"

echo ""
echo "=== Deploy complete ==="
