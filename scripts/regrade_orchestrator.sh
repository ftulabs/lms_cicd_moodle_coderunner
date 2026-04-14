#!/bin/bash
# Parallel regrade orchestrator.
# Launches N worker processes in parallel, each regrading one attempt.
#
# Usage: sudo -u www-data bash regrade_orchestrator.sh <quiz_id> [workers] [--only-damaged]
#
set -euo pipefail

QUIZID="${1:?Usage: $0 <quiz_id> [workers] [--only-damaged]}"
WORKERS="${2:-4}"
ONLY_DAMAGED="${3:-}"

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
WORKER="$SCRIPT_DIR/regrade_worker.php"
LOGDIR="/tmp/regrade_${QUIZID}_$$"
mkdir -p "$LOGDIR"

DB_USER="moodleuser"
DB_PASS="MoodlePassword123!"
DB_NAME="moodle"

mysql_q() {
    mysql -u "$DB_USER" -p"$DB_PASS" "$DB_NAME" -N -B -e "$1" 2>/dev/null
}

# Get attempt IDs
if [[ "$ONLY_DAMAGED" == "--only-damaged" ]]; then
    echo "Mode: only damaged attempts (sumgrades = 0)"
    ATTEMPT_IDS=$(mysql_q "SELECT id FROM mdl_quiz_attempts WHERE quiz = $QUIZID AND state = 'finished' AND sumgrades = 0 ORDER BY id")
else
    echo "Mode: all attempts"
    ATTEMPT_IDS=$(mysql_q "SELECT id FROM mdl_quiz_attempts WHERE quiz = $QUIZID AND state = 'finished' ORDER BY id")
fi

TOTAL=$(echo "$ATTEMPT_IDS" | wc -l)
if [[ -z "$ATTEMPT_IDS" || "$TOTAL" -eq 0 ]]; then
    echo "No attempts to regrade."
    exit 0
fi

QUIZ_NAME=$(mysql_q "SELECT name FROM mdl_quiz WHERE id = $QUIZID")
echo "=== Parallel Regrade: $QUIZ_NAME (quiz $QUIZID) ==="
echo "Attempts: $TOTAL | Workers: $WORKERS"
echo "Log dir: $LOGDIR"
echo ""

# Progress counters
DONE=0
ERRORS=0
START_TIME=$(date +%s)

# Process attempts in parallel using xargs
echo "$ATTEMPT_IDS" | xargs -P "$WORKERS" -I {} bash -c '
    RESULT=$(php -d memory_limit=512M '"$WORKER"' {} 2>&1)
    echo "$RESULT" >> '"$LOGDIR"'/results.jsonl

    # Parse status for progress
    STATUS=$(echo "$RESULT" | python3 -c "import sys,json; d=json.loads(sys.stdin.readline()); print(d.get(\"status\",\"error\"))" 2>/dev/null || echo "error")
    if [[ "$STATUS" == "ok" ]]; then
        echo "OK: {}"
    else
        echo "ERR: {} - $RESULT" >> '"$LOGDIR"'/errors.log
        echo "ERR: {}"
    fi
' 2>&1 | while IFS= read -r line; do
    if [[ "$line" == OK:* ]]; then
        DONE=$((DONE + 1))
    elif [[ "$line" == ERR:* ]]; then
        DONE=$((DONE + 1))
        ERRORS=$((ERRORS + 1))
    fi
    # Count lines in results file for accurate progress
    PROCESSED=$(wc -l < "$LOGDIR/results.jsonl" 2>/dev/null || echo 0)
    ELAPSED=$(( $(date +%s) - START_TIME ))
    PCT=$(echo "scale=1; $PROCESSED * 100 / $TOTAL" | bc 2>/dev/null || echo "?")
    RATE=$(echo "scale=2; $PROCESSED / ($ELAPSED + 1)" | bc 2>/dev/null || echo "?")
    ETA=$(echo "scale=0; ($TOTAL - $PROCESSED) / ($RATE + 0.01)" | bc 2>/dev/null || echo "?")
    printf "\r  Progress: %d/%d (%s%%) | Rate: %s/s | ETA: %ss | Elapsed: %ds   " \
        "$PROCESSED" "$TOTAL" "$PCT" "$RATE" "$ETA" "$ELAPSED"
done

echo ""
echo ""

# Summary
PROCESSED=$(wc -l < "$LOGDIR/results.jsonl" 2>/dev/null || echo 0)
OK_COUNT=$(grep -c '"status": "ok"' "$LOGDIR/results.jsonl" 2>/dev/null || echo 0)
ERR_COUNT=$(grep -c '"status": "error"' "$LOGDIR/results.jsonl" 2>/dev/null || echo 0)

echo "=== Results ==="
echo "Processed: $PROCESSED | OK: $OK_COUNT | Errors: $ERR_COUNT"

if [[ -f "$LOGDIR/errors.log" ]]; then
    echo ""
    echo "=== Errors ==="
    cat "$LOGDIR/errors.log"
fi

# Show grade distribution
echo ""
echo "=== Grade Distribution ==="
mysql_q "
SELECT
    COUNT(*) as total,
    SUM(CASE WHEN sumgrades = 0 THEN 1 ELSE 0 END) as zeros,
    SUM(CASE WHEN sumgrades > 0 THEN 1 ELSE 0 END) as nonzero,
    ROUND(AVG(sumgrades / (SELECT sumgrades FROM mdl_quiz WHERE id = $QUIZID) * 10), 2) as avg_grade
FROM mdl_quiz_attempts
WHERE quiz = $QUIZID AND state = 'finished'
"

# Update gradebook
echo ""
echo "Updating gradebook..."
php -d memory_limit=256M -r "
define('CLI_SCRIPT', true);
require('/var/www/html/moodle/config.php');
require_once(\$CFG->dirroot . '/mod/quiz/locallib.php');
\$quiz = \$DB->get_record('quiz', ['id' => $QUIZID]);
quiz_update_all_final_grades(\$quiz);
echo \"Gradebook updated.\n\";
"

echo "Done! Results in: $LOGDIR/results.jsonl"
