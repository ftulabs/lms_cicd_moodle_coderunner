#!/bin/bash
# Complete parallel regrade pipeline.
# Step 1: Fix intact attempts (DB-only, instant) — remove penalties using rawfraction
# Step 2: Fix damaged attempts (needs Jobe) — parallel workers, one per attempt
#
# Usage: sudo -u www-data bash regrade_all.sh <quiz_id> [jobe_workers]
set -euo pipefail

QUIZID="${1:?Usage: $0 <quiz_id> [jobe_workers]}"
JOBE_WORKERS="${2:-4}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

DB_USER="moodleuser"
DB_PASS="MoodlePassword123!"
DB_NAME="moodle"
mysql_q() { mysql -u "$DB_USER" -p"$DB_PASS" "$DB_NAME" -N -B -e "$1" 2>/dev/null; }

QUIZ_NAME=$(mysql_q "SELECT name FROM mdl_quiz WHERE id = $QUIZID")
echo "=========================================="
echo " Parallel Regrade: $QUIZ_NAME"
echo " Quiz ID: $QUIZID | Jobe workers: $JOBE_WORKERS"
echo "=========================================="
echo ""

# Step 1: Fix intact attempts (penalty removal via DB)
echo "=== Step 1: Remove penalties from intact attempts ==="
php /tmp/regrade_no_penalty.php --quizid=$QUIZID
echo ""

# Step 2: Fix damaged attempts (need Jobe re-execution)
DAMAGED_IDS=$(mysql_q "SELECT id FROM mdl_quiz_attempts WHERE quiz = $QUIZID AND state = 'finished' AND sumgrades = 0 ORDER BY id")
DAMAGED_COUNT=$(echo "$DAMAGED_IDS" | grep -c '[0-9]' || echo 0)

if [[ "$DAMAGED_COUNT" -eq 0 ]]; then
    echo "=== Step 2: No damaged attempts to fix ==="
    echo ""
else
    echo "=== Step 2: Regrade $DAMAGED_COUNT damaged attempts via Jobe (${JOBE_WORKERS} parallel) ==="
    LOGDIR="/tmp/regrade_jobe_${QUIZID}_$$"
    mkdir -p "$LOGDIR"
    START_TIME=$(date +%s)

    echo "$DAMAGED_IDS" | xargs -P "$JOBE_WORKERS" -I {} bash -c '
        RESULT=$(php -d memory_limit=256M /tmp/regrade_direct_jobe.php {} 2>&1)
        echo "$RESULT" >> '"$LOGDIR"'/results.jsonl
        STATUS=$(echo "$RESULT" | python3 -c "import sys,json; print(json.loads(sys.stdin.readline()).get(\"status\",\"error\"))" 2>/dev/null || echo "parse_error")
        if [[ "$STATUS" != "ok" ]]; then
            echo "ERR {} : $RESULT" >> '"$LOGDIR"'/errors.log
        fi
    ' 2>&1 &
    XARGS_PID=$!

    # Monitor progress
    while kill -0 $XARGS_PID 2>/dev/null; do
        sleep 3
        PROCESSED=$(wc -l < "$LOGDIR/results.jsonl" 2>/dev/null || echo 0)
        ELAPSED=$(( $(date +%s) - START_TIME ))
        PCT=$(echo "scale=1; $PROCESSED * 100 / $DAMAGED_COUNT" | bc 2>/dev/null || echo "?")
        RATE=$(echo "scale=2; $PROCESSED / ($ELAPSED + 1)" | bc 2>/dev/null || echo "?")
        printf "\r  Progress: %d/%d (%s%%) | Rate: %s/s | Elapsed: %ds   " \
            "$PROCESSED" "$DAMAGED_COUNT" "$PCT" "$RATE" "$ELAPSED"
    done
    wait $XARGS_PID 2>/dev/null || true

    PROCESSED=$(wc -l < "$LOGDIR/results.jsonl" 2>/dev/null || echo 0)
    ELAPSED=$(( $(date +%s) - START_TIME ))
    echo ""
    echo "  Completed: $PROCESSED/$DAMAGED_COUNT in ${ELAPSED}s"

    if [[ -f "$LOGDIR/errors.log" ]]; then
        ERR_COUNT=$(wc -l < "$LOGDIR/errors.log")
        echo "  Errors: $ERR_COUNT (see $LOGDIR/errors.log)"
    fi
    echo ""
fi

# Final summary
echo "=== Final Grade Distribution ==="
mysql_q "
SELECT
    COUNT(*) as total,
    SUM(CASE WHEN sumgrades = 0 THEN 1 ELSE 0 END) as zeros,
    SUM(CASE WHEN sumgrades > 0 THEN 1 ELSE 0 END) as nonzero,
    ROUND(AVG(sumgrades / (SELECT sumgrades FROM mdl_quiz WHERE id = $QUIZID) * 10), 2) as avg_grade_10
FROM mdl_quiz_attempts
WHERE quiz = $QUIZID AND state = 'finished'
" | while IFS=$'\t' read total zeros nonzero avg; do
    echo "  Total: $total | Zeros: $zeros | Non-zero: $nonzero | Avg: $avg/10"
done

# Update gradebook
echo ""
echo "Updating gradebook..."
php -d memory_limit=256M -r "
define('CLI_SCRIPT', true);
require('/var/www/html/moodle/config.php');
require_once(\$CFG->dirroot . '/mod/quiz/locallib.php');
\$quiz = \$DB->get_record('quiz', ['id' => $QUIZID]);
quiz_update_all_final_grades(\$quiz);
echo \"Done.\n\";
"

echo ""
echo "=========================================="
echo " Regrade complete!"
echo "=========================================="
