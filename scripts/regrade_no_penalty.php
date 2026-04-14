<?php
/**
 * Regrade quiz attempts by removing penalties directly in the DB.
 *
 * Since penalty regime is already set to '0, ...' and the rawfraction
 * values are already stored in each step, we just need to:
 * 1. Set each grading step's fraction = rawfraction (remove penalty)
 * 2. Recalculate each attempt's sumgrades
 * 3. Update the gradebook
 *
 * This bypasses the question engine entirely — no Jobe calls needed.
 * It's fast and memory-efficient.
 *
 * For damaged attempts (where the CLI regrade corrupted steps), we also
 * need to restore the grading state from the rawfraction data.
 *
 * Usage:
 *   sudo -u www-data php regrade_no_penalty.php --quizid=110
 *   sudo -u www-data php regrade_no_penalty.php --quizid=106
 *   sudo -u www-data php regrade_no_penalty.php --quizid=110 --dry-run
 */
define('CLI_SCRIPT', true);
require('/var/www/html/moodle/config.php');
require_once($CFG->dirroot . '/mod/quiz/locallib.php');

global $DB;

$options = getopt('', ['quizid:', 'dry-run']);
$quizid = (int) ($options['quizid'] ?? 0);
$dryrun = isset($options['dry-run']);

if (!$quizid) {
    die("Usage: php regrade_no_penalty.php --quizid=110 [--dry-run]\n");
}

$quiz = $DB->get_record('quiz', ['id' => $quizid], '*', MUST_EXIST);
echo "=== Regrade (remove penalties): {$quiz->name} (quiz {$quizid}) ===\n";
echo "Mode: " . ($dryrun ? "DRY RUN" : "LIVE") . "\n";
echo "Quiz sumgrades: {$quiz->sumgrades}, grade: {$quiz->grade}\n\n";

// Get all finished attempts
$attempts = $DB->get_records('quiz_attempts', [
    'quiz' => $quizid,
    'state' => 'finished',
], 'id ASC');

echo "Found " . count($attempts) . " attempts\n\n";

$updated = 0;
$unchanged = 0;
$errors = 0;
$details = [];

foreach ($attempts as $attempt) {
    try {
        // Get all question_attempts for this quiz attempt
        $qas = $DB->get_records_sql(
            "SELECT qat.id, qat.slot, qat.maxmark, qat.minfraction, qat.maxfraction
             FROM {question_attempts} qat
             WHERE qat.questionusageid = ?
             ORDER BY qat.slot",
            [$attempt->uniqueid]
        );

        $newsumgrades = 0;
        $attemptchanged = false;

        foreach ($qas as $qa) {
            // Find the last grading step that has a rawfraction
            // This could be 'gradedright', 'gradedwrong', 'gradedpartial',
            // 'invalid' (from bad regrade), or 'gaveup'
            $steps = $DB->get_records_sql(
                "SELECT qas.id, qas.sequencenumber, qas.state, qas.fraction,
                        (SELECT qasd.value FROM {question_attempt_step_data} qasd
                         WHERE qasd.attemptstepid = qas.id AND qasd.name = '-_rawfraction'
                        ) AS rawfraction
                 FROM {question_attempt_steps} qas
                 WHERE qas.questionattemptid = ?
                 ORDER BY qas.sequencenumber DESC",
                [$qa->id]
            );

            // Find the best rawfraction across all steps
            // (a student might have gotten it right on try N but wrong on try N+1,
            //  or the last try is the one that counts)
            $bestraw = null;
            $laststep_with_raw = null;
            $finalstep = null;

            foreach ($steps as $step) {
                if ($finalstep === null) {
                    $finalstep = $step;
                }
                if ($step->rawfraction !== null) {
                    // In interactive mode with penalties, the LAST rawfraction is what counts
                    // (it's the fraction for the last submission)
                    if ($laststep_with_raw === null) {
                        $laststep_with_raw = $step;
                    }
                    // Track best rawfraction (highest)
                    $raw = (float) $step->rawfraction;
                    if ($bestraw === null || $raw > $bestraw) {
                        $bestraw = $raw;
                    }
                }
            }

            if ($bestraw === null) {
                // No rawfraction found — student never submitted an answer
                // Use whatever fraction the final step has (likely 0)
                $fraction = $finalstep ? (float) ($finalstep->fraction ?? 0) : 0;
            } else {
                // Use the BEST rawfraction (no penalty = best attempt counts)
                $fraction = $bestraw;
            }

            // Clamp fraction to [minfraction, maxfraction]
            $fraction = max((float) $qa->minfraction, min((float) $qa->maxfraction, $fraction));

            // Calculate mark for this question
            $mark = $fraction * (float) $qa->maxmark;
            $newsumgrades += $mark;

            // Check if the final step's fraction needs updating
            if ($finalstep && abs((float) ($finalstep->fraction ?? 0) - $fraction) > 0.0001) {
                $attemptchanged = true;
                if (!$dryrun) {
                    // Update the final step's fraction
                    $DB->set_field('question_attempt_steps', 'fraction', $fraction, ['id' => $finalstep->id]);

                    // Also fix the state if it was corrupted
                    if (in_array($finalstep->state, ['invalid', 'gaveup']) && $fraction > 0) {
                        $newstate = ($fraction >= 0.999) ? 'gradedright' : 'gradedpartial';
                        $DB->set_field('question_attempt_steps', 'state', $newstate, ['id' => $finalstep->id]);
                    }
                }
            }
        }

        $newsumgrades = round($newsumgrades, 5);
        $oldsumgrades = (float) $attempt->sumgrades;
        $oldscaled = $quiz->sumgrades > 0 ? round($oldsumgrades / $quiz->sumgrades * $quiz->grade, 2) : 0;
        $newscaled = $quiz->sumgrades > 0 ? round($newsumgrades / $quiz->sumgrades * $quiz->grade, 2) : 0;

        if (abs($newsumgrades - $oldsumgrades) > 0.001) {
            if (!$dryrun) {
                $DB->set_field('quiz_attempts', 'sumgrades', $newsumgrades, ['id' => $attempt->id]);
            }
            $updated++;
            $diff = round($newscaled - $oldscaled, 2);
            $details[] = sprintf(
                "  Attempt %d (user %d): %.2f -> %.2f (+%.2f)",
                $attempt->id, $attempt->userid, $oldscaled, $newscaled, $diff
            );
        } else {
            $unchanged++;
        }

    } catch (Throwable $e) {
        $errors++;
        echo "ERROR attempt {$attempt->id}: {$e->getMessage()}\n";
    }
}

echo "=== Results ===\n";
echo "Updated: $updated | Unchanged: $unchanged | Errors: $errors\n\n";

if ($details) {
    echo "=== Grade Changes (top 20) ===\n";
    // Sort by change amount descending
    usort($details, function($a, $b) {
        preg_match('/\+(\d+\.\d+)/', $a, $ma);
        preg_match('/\+(\d+\.\d+)/', $b, $mb);
        return ($mb[1] ?? 0) <=> ($ma[1] ?? 0);
    });
    foreach (array_slice($details, 0, 20) as $d) {
        echo "$d\n";
    }
    if (count($details) > 20) {
        echo "  ... and " . (count($details) - 20) . " more\n";
    }
}

// Final stats
$stats = $DB->get_record_sql(
    "SELECT COUNT(*) as total,
            SUM(CASE WHEN sumgrades = 0 THEN 1 ELSE 0 END) as zeros,
            SUM(CASE WHEN sumgrades > 0 THEN 1 ELSE 0 END) as nonzero,
            ROUND(AVG(sumgrades / ? * ?), 2) as avg_grade
     FROM {quiz_attempts}
     WHERE quiz = ? AND state = 'finished'",
    [$quiz->sumgrades, $quiz->grade, $quizid]
);

echo "\n=== Final State ===\n";
echo "Total: {$stats->total} | Zero: {$stats->zeros} | Non-zero: {$stats->nonzero}\n";
echo "Average grade: {$stats->avg_grade}/10\n";

if (!$dryrun) {
    echo "\nUpdating gradebook...\n";
    quiz_update_all_final_grades($quiz);
    echo "Gradebook updated.\n";
}

echo "\nDone!\n";
