<?php
/**
 * Parallel regrade for CodeRunner quiz attempts.
 *
 * Uses Moodle's question engine so templates, files, and grading
 * are handled exactly as the web UI does.
 *
 * Two modes:
 *   Orchestrator: splits attempts into batches and launches worker processes
 *   Worker:       regrades a specific list of attempt IDs
 *
 * Usage:
 *   sudo -u www-data php parallel_regrade.php --quizid=110 --workers=4 [--only-damaged]
 *   sudo -u www-data php parallel_regrade.php --quizid=106 --workers=4
 */
define('CLI_SCRIPT', true);
require('/var/www/html/moodle/config.php');
require_once($CFG->dirroot . '/mod/quiz/locallib.php');
require_once($CFG->dirroot . '/mod/quiz/attemptlib.php');
require_once($CFG->libdir  . '/questionlib.php');

global $DB;

// ── Parse CLI args ──
$options = getopt('', ['quizid:', 'workers:', 'only-damaged', 'worker-id:', 'attempt-ids:', 'progressdir:']);

// Worker mode: regrade a specific batch
if (isset($options['worker-id']) && isset($options['attempt-ids'])) {
    $quizid = (int) $options['quizid'];
    $workerid = (int) $options['worker-id'];
    $attemptids = array_map('intval', explode(',', $options['attempt-ids']));
    $progressdir = $options['progressdir'];
    $quiz = $DB->get_record('quiz', ['id' => $quizid], '*', MUST_EXIST);

    regrade_worker($attemptids, $quiz, $workerid, $progressdir);
    exit(0);
}

// Orchestrator mode
$quizid   = (int) ($options['quizid']  ?? 0);
$workers  = (int) ($options['workers'] ?? 4);
$onlydamaged = isset($options['only-damaged']);

if (!$quizid) {
    die("Usage: php parallel_regrade.php --quizid=110 --workers=4 [--only-damaged]\n");
}

$quiz = $DB->get_record('quiz', ['id' => $quizid], '*', MUST_EXIST);
echo "=== Parallel Regrade: {$quiz->name} (quiz {$quiz->id}) ===\n";
echo "Workers: $workers\n";

// ── Get attempts ──
$where = "quiz = ? AND state = 'finished'";
$params = [$quizid];
if ($onlydamaged) {
    $where .= " AND sumgrades = 0";
    echo "Mode: Only damaged attempts (sumgrades = 0)\n";
}
$attempts = $DB->get_records_select('quiz_attempts', $where, $params, 'id ASC');
$total = count($attempts);
echo "Found $total attempts to regrade\n\n";

if ($total === 0) {
    die("Nothing to do.\n");
}

// ── Split into worker batches ──
$attemptlist = array_values($attempts);
$batches = [];
for ($i = 0; $i < $workers; $i++) {
    $batches[$i] = [];
}
foreach ($attemptlist as $idx => $att) {
    $batches[$idx % $workers][] = $att->id;
}

// ── Progress tracking ──
$progressdir = sys_get_temp_dir() . "/regrade_{$quizid}_" . getmypid();
@mkdir($progressdir, 0755, true);
$starttime = time();
$script = __FILE__;

// ── Launch worker processes ──
$procs = [];
for ($w = 0; $w < $workers; $w++) {
    if (empty($batches[$w])) continue;

    $ids = implode(',', $batches[$w]);
    $cmd = "sudo -u www-data php $script"
         . " --quizid=$quizid"
         . " --worker-id=$w"
         . " --attempt-ids=$ids"
         . " --progressdir=$progressdir"
         . " 2>&1 &";

    // Use proc_open for proper background process management
    $descriptors = [
        0 => ['pipe', 'r'],
        1 => ['file', "$progressdir/worker_{$w}.stdout", 'w'],
        2 => ['file', "$progressdir/worker_{$w}.stderr", 'w'],
    ];
    $proc = proc_open(
        "php $script --quizid=$quizid --worker-id=$w --attempt-ids=$ids --progressdir=$progressdir",
        $descriptors,
        $pipes
    );
    if (is_resource($proc)) {
        fclose($pipes[0]);
        $procs[$w] = $proc;
        echo "Worker $w launched — " . count($batches[$w]) . " attempts\n";
    } else {
        echo "ERROR: Failed to launch worker $w\n";
    }
}

echo "\nAll workers launched. Monitoring progress...\n\n";

// ── Monitor progress ──
$alldone = false;
while (!$alldone) {
    sleep(2);
    $alldone = true;
    $totaldone = 0;
    $totalerrs = 0;

    foreach ($procs as $w => $proc) {
        $pfile = "$progressdir/worker_{$w}.progress";
        if (file_exists($pfile)) {
            $data = json_decode(file_get_contents($pfile), true);
            $totaldone += ($data['done'] ?? 0);
            $totalerrs += ($data['errors'] ?? 0);
            if (empty($data['finished'])) {
                $alldone = false;
            }
        } else {
            // Progress file not yet created
            $status = proc_get_status($proc);
            if ($status['running']) {
                $alldone = false;
            }
        }
    }

    $elapsed = time() - $starttime;
    $pct = $total > 0 ? round($totaldone / $total * 100, 1) : 0;
    $rate = $elapsed > 0 ? round($totaldone / $elapsed, 2) : 0;
    $eta = $rate > 0 ? round(($total - $totaldone) / $rate) : '?';
    echo "\r  Progress: $totaldone/$total ({$pct}%) | Errors: $totalerrs | "
       . "Rate: {$rate}/s | ETA: {$eta}s | Elapsed: {$elapsed}s   ";
}

// Close all proc handles
foreach ($procs as $proc) {
    proc_close($proc);
}

echo "\n\n";

// Print error summary
$errorfiles = glob("$progressdir/worker_*.errors");
if ($errorfiles) {
    echo "=== ERRORS ===\n";
    foreach ($errorfiles as $ef) {
        echo file_get_contents($ef);
    }
}

// Show final state
$stats = $DB->get_record_sql(
    "SELECT COUNT(*) as total,
            SUM(CASE WHEN sumgrades = 0 THEN 1 ELSE 0 END) as zeros,
            SUM(CASE WHEN sumgrades > 0 THEN 1 ELSE 0 END) as nonzero,
            ROUND(AVG(sumgrades / ? * 10), 2) as avg_grade
     FROM {quiz_attempts}
     WHERE quiz = ? AND state = 'finished'",
    [$quiz->sumgrades, $quiz->id]
);

echo "=== Final State ===\n";
echo "Total: {$stats->total} | Zero: {$stats->zeros} | Non-zero: {$stats->nonzero}\n";
echo "Average grade (10-scale): {$stats->avg_grade}\n";

// Update gradebook
echo "Updating gradebook...\n";
quiz_update_all_final_grades($quiz);
echo "Done!\n";

// Cleanup
array_map('unlink', glob("$progressdir/*"));
@rmdir($progressdir);


// ─────────────────────────────────────────────────
// Worker function: runs in a separate PHP process
// ─────────────────────────────────────────────────
function regrade_worker($attemptids, $quiz, $workerid, $progressdir) {
    global $DB;

    $done = 0;
    $errors = 0;
    $total = count($attemptids);
    $pfile = "$progressdir/worker_{$workerid}.progress";

    foreach ($attemptids as $attid) {
        try {
            $attempt = $DB->get_record('quiz_attempts', ['id' => $attid], '*', MUST_EXIST);

            // Load the question usage
            $quba = \question_engine::load_questions_usage_by_activity($attempt->uniqueid);

            // Regrade each question slot
            foreach ($quba->get_slots() as $slot) {
                $quba->regrade_question($slot, true);
            }

            // Save
            \question_engine::save_questions_usage_by_activity($quba);

            // Update sumgrades
            $newsum = $quba->get_total_mark();
            $DB->set_field('quiz_attempts', 'sumgrades', $newsum, ['id' => $attid]);

            $done++;
        } catch (\Throwable $e) {
            $errors++;
            $msg = "Worker $workerid: attempt $attid (user {$attempt->userid}): "
                 . $e->getMessage() . "\n";
            file_put_contents("$progressdir/worker_{$workerid}.errors", $msg, FILE_APPEND);
            $done++; // Count as processed even if errored
        }

        file_put_contents($pfile, json_encode([
            'done' => $done, 'errors' => $errors, 'total' => $total,
        ]));
    }

    file_put_contents($pfile, json_encode([
        'done' => $done, 'errors' => $errors, 'total' => $total, 'finished' => true,
    ]));
}
