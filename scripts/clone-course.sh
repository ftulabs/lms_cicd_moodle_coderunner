#!/usr/bin/env bash
# Clone a Moodle course for a new semester — one command.
#
# Usage:
#   ./clone-course.sh <source_id> <shortname> <fullname> [start_date] [category_id]
#
# Examples:
#   # Clone "CƠ SỞ DỮ LIỆU" (id=8) for semester 2627-1
#   ./clone-course.sh 8 "TIN313(2627-1)GD1.01" "TIN313(2627-1)GD1.01 - CƠ SỞ DỮ LIỆU - Minh" "2026-09-01"
#
#   # Clone "LẬP TRÌNH PYTHON" (id=12) for semester 2627-1
#   ./clone-course.sh 12 "TIN314(2627-1)GD1.01" "TIN314(2627-1)GD1.01 - LẬP TRÌNH PYTHON - Minh" "2026-09-01"
#
# What gets cloned:  activities, quizzes, questions, resources, files
# What gets excluded: students, grades, logs, completion data
#
# Prerequisites:
#   - SSH access to the Moodle server (ftds_moodle in ~/.ssh/config, via ProxyJump ftds)
#   - clone-course.php deployed to /var/www/html/moodle/admin/cli/

set -euo pipefail

MOODLE_HOST="ftds_moodle"
MOODLE_CLI="/var/www/html/moodle/admin/cli"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# ── Args ──

if [ $# -lt 3 ]; then
    echo "Usage: $0 <source_id> <shortname> <fullname> [start_date] [category_id]"
    echo ""
    echo "Available courses:"
    ssh "$MOODLE_HOST" "sudo -u www-data php -r \"
        define('CLI_SCRIPT',true);
        require('$MOODLE_CLI/../../config.php');
        global \\\$DB;
        \\\$courses = \\\$DB->get_records('course', null, 'id', 'id,shortname,fullname');
        foreach(\\\$courses as \\\$c) {
            if (\\\$c->id == 1) continue;
            echo '  ' . str_pad(\\\$c->id, 4) . \\\$c->shortname . ' — ' . \\\$c->fullname . PHP_EOL;
        }
    \"" 2>/dev/null
    exit 1
fi

SOURCE_ID="$1"
SHORTNAME="$2"
FULLNAME="$3"
START_DATE="${4:-$(date +%Y-%m-%d)}"
CATEGORY_ID="${5:-1}"

# ── Deploy script if needed ──

echo "Deploying clone script to Moodle server..."
scp -q "$SCRIPT_DIR/clone-course.php" "$MOODLE_HOST:$MOODLE_CLI/clone-course.php"
ssh "$MOODLE_HOST" "chown www-data:www-data $MOODLE_CLI/clone-course.php"

# ── Run ──

echo ""
echo "Cloning course $SOURCE_ID → $SHORTNAME ($START_DATE)"
echo "────────────────────────────────────────────────────"

ssh "$MOODLE_HOST" "sudo -u www-data php $MOODLE_CLI/clone-course.php \
    --source='$SOURCE_ID' \
    --shortname='$SHORTNAME' \
    --fullname='$FULLNAME' \
    --categoryid='$CATEGORY_ID' \
    --startdate='$START_DATE' \
    --visible=1" 2>&1 | grep -v 'Permission denied'

echo ""
echo "Done!"
