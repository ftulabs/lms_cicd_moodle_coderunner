#!/usr/bin/env python3
"""Patch Moodle's quiz overview report to use parallel CLI regrade."""
import sys

filepath = "/var/www/html/moodle/mod/quiz/report/overview/report.php"

with open(filepath, "r") as f:
    content = f.read()

# The target: replace regrade_batch_of_attempts body
MARKER = "protected function regrade_batch_of_attempts($quiz, array $attempts,"

if MARKER not in content:
    print("ERROR: Cannot find regrade_batch_of_attempts method")
    sys.exit(1)

# Find the method start and its closing brace
start = content.index(MARKER)
# Find the opening brace of this method
brace_start = content.index("{", start)
# Count braces to find the end
depth = 0
pos = brace_start
while pos < len(content):
    if content[pos] == "{":
        depth += 1
    elif content[pos] == "}":
        depth -= 1
        if depth == 0:
            break
    pos += 1
method_end = pos + 1

old_method = content[start:method_end]
print(f"Found method at offset {start}, length {len(old_method)}")

new_method = '''protected function regrade_batch_of_attempts($quiz, array $attempts,
            bool $dryrun, \\core\\dml\\sql_join $groupstudentsjoins) {
        global $OUTPUT, $CFG;
        $this->clear_regrade_table($quiz, $groupstudentsjoins);

        $total = count($attempts);
        $workerscript = '/tmp/regrade_direct_jobe.php';
        $workers = 4;

        // Fall back to sequential if worker script missing or dry run
        if ($dryrun || !file_exists($workerscript)) {
            $this->regrade_batch_sequential($quiz, $attempts, $dryrun, $groupstudentsjoins);
            return;
        }

        // Parallel regrade via CLI workers
        $progressbar = new \\progress_bar('quiz_overview_regrade', 500, true);
        $attemptids = array_map(function($a) { return $a->id; }, $attempts);
        $logdir = sys_get_temp_dir() . '/regrade_web_' . $quiz->id . '_' . getmypid();
        @mkdir($logdir, 0755, true);
        $resultsfile = $logdir . '/results.jsonl';
        touch($resultsfile);

        // Write attempt IDs to a temp file
        $idsfile = $logdir . '/ids.txt';
        file_put_contents($idsfile, implode("\\n", $attemptids));

        // Launch parallel workers in background
        $cmd = sprintf(
            'cat %s | xargs -P %d -I {} php -d memory_limit=256M %s {} >> %s 2>&1 &',
            escapeshellarg($idsfile), $workers, escapeshellarg($workerscript), escapeshellarg($resultsfile)
        );
        exec($cmd);

        // Poll progress until all done
        $done = 0;
        while ($done < $total) {
            usleep(500000); // 0.5s
            clearstatcache(true, $resultsfile);
            $lines = file_exists($resultsfile) ? count(file($resultsfile, FILE_SKIP_EMPTY_LINES)) : 0;
            $done = min($lines, $total);
            $progressbar->update($done, $total,
                "Parallel regrade: {$done}/{$total} attempts ({$workers} workers)");
        }
        $progressbar->update($total, $total, "Parallel regrade complete: {$total} attempts");

        // Cleanup
        @unlink($idsfile);
        @unlink($resultsfile);
        @rmdir($logdir);

        if (!$dryrun) {
            $this->update_overall_grades($quiz);
        }
    }

    /** Original sequential regrade (fallback for dry-run or missing worker script). */
    protected function regrade_batch_sequential($quiz, array $attempts,
            bool $dryrun, \\core\\dml\\sql_join $groupstudentsjoins) {
        global $OUTPUT;
        $progressbar = new \\progress_bar('quiz_overview_regrade', 500, true);
        $a = [
            'count' => count($attempts),
            'done'  => 0,
        ];
        foreach ($attempts as $attempt) {
            $a['done']++;
            $a['attemptnum'] = $attempt->attempt;
            $a['name'] = fullname($attempt);
            $a['attemptid'] = $attempt->id;
            if (!isset($attempt->regradeonlyslots)) {
                $attempt->regradeonlyslots = null;
            }
            $progressbar->update($a['done'], $a['count'],
                    get_string('regradingattemptxofywithdetails', 'quiz_overview', $a));
            $messages = $this->regrade_attempt($attempt, $dryrun, $attempt->regradeonlyslots);
            if ($messages) {
                $items = [];
                foreach ($messages as $slot => $message) {
                    $items[] = get_string('regradingattemptissue', 'quiz_overview',
                            ['slot' => $slot, 'reason' => $message]);
                }
                echo $OUTPUT->notification(
                        html_writer::tag('p', get_string('regradingattemptxofyproblem', 'quiz_overview', $a)) .
                        html_writer::alist($items), \\core\\output\\notification::NOTIFY_WARNING);
            }
        }
        $progressbar->update($a['done'], $a['count'],
                get_string('regradedsuccessfullyxofy', 'quiz_overview', $a));

        if (!$dryrun) {
            $this->update_overall_grades($quiz);
        }
    }'''

content = content[:start] + new_method + content[method_end:]

with open(filepath, "w") as f:
    f.write(content)

print("PATCHED successfully")
