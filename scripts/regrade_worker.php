<?php
/**
 * Regrade a single quiz attempt.
 * Designed to be called as a separate process per attempt to avoid memory buildup.
 *
 * Usage: php regrade_worker.php <attempt_id>
 * Output: JSON line with result to stdout
 */
define('CLI_SCRIPT', true);
ini_set('memory_limit', '512M');

require('/var/www/html/moodle/config.php');
require_once($CFG->dirroot . '/mod/quiz/locallib.php');
require_once($CFG->libdir  . '/questionlib.php');

global $DB;

$attemptid = (int) ($argv[1] ?? 0);
if (!$attemptid) {
    echo json_encode(['error' => 'No attempt ID provided']) . "\n";
    exit(1);
}

try {
    $attempt = $DB->get_record('quiz_attempts', ['id' => $attemptid], '*', MUST_EXIST);
    $quiz = $DB->get_record('quiz', ['id' => $attempt->quiz], '*', MUST_EXIST);

    $oldsumgrades = $attempt->sumgrades;

    // Load question usage and regrade all slots
    $quba = question_engine::load_questions_usage_by_activity($attempt->uniqueid);

    foreach ($quba->get_slots() as $slot) {
        $quba->regrade_question($slot, true);
    }

    // Save
    question_engine::save_questions_usage_by_activity($quba);

    $newsumgrades = $quba->get_total_mark();
    $DB->set_field('quiz_attempts', 'sumgrades', $newsumgrades, ['id' => $attemptid]);

    $oldscaled = $quiz->sumgrades > 0 ? round($oldsumgrades / $quiz->sumgrades * $quiz->grade, 2) : 0;
    $newscaled = $quiz->sumgrades > 0 ? round($newsumgrades / $quiz->sumgrades * $quiz->grade, 2) : 0;

    echo json_encode([
        'attempt_id' => $attemptid,
        'userid' => $attempt->userid,
        'old_grade' => $oldscaled,
        'new_grade' => $newscaled,
        'status' => 'ok',
    ]) . "\n";

} catch (Throwable $e) {
    echo json_encode([
        'attempt_id' => $attemptid,
        'error' => $e->getMessage(),
        'status' => 'error',
    ]) . "\n";
    exit(1);
}
