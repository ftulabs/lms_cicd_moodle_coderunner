#!/usr/bin/env python3
"""Patch v2: use proc_open for reliable background parallel regrade."""

filepath = "/var/www/html/moodle/mod/quiz/report/overview/report.php"

with open(filepath, "r") as f:
    content = f.read()

old = '''        // Parallel regrade via CLI workers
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
        @rmdir($logdir);'''

new = '''        // Parallel regrade via CLI workers using proc_open
        $progressbar = new \\progress_bar('quiz_overview_regrade', 500, true);
        $attemptids = array_map(function($a) { return $a->id; }, $attempts);
        $logdir = sys_get_temp_dir() . '/regrade_web_' . $quiz->id . '_' . getmypid();
        @mkdir($logdir, 0755, true);
        $resultsfile = $logdir . '/results.jsonl';
        touch($resultsfile);

        // Write attempt IDs to a temp file
        $idsfile = $logdir . '/ids.txt';
        file_put_contents($idsfile, implode("\\n", $attemptids));

        // Launch parallel workers via proc_open (non-blocking)
        $cmd = sprintf(
            'cat %s | xargs -P %d -I {} php -d memory_limit=256M %s {} >> %s 2>&1',
            escapeshellarg($idsfile), $workers, escapeshellarg($workerscript), escapeshellarg($resultsfile)
        );
        $proc = proc_open($cmd, [
            0 => ['pipe', 'r'],
            1 => ['file', '/dev/null', 'w'],
            2 => ['file', '/dev/null', 'w'],
        ], $pipes);
        fclose($pipes[0]);

        // Poll progress until process finishes
        $done = 0;
        while (true) {
            $status = proc_get_status($proc);
            clearstatcache(true, $resultsfile);
            $lines = file_exists($resultsfile) ? count(file($resultsfile, FILE_SKIP_EMPTY_LINES)) : 0;
            $done = min($lines, $total);
            $progressbar->update($done, $total,
                "Parallel regrade: {$done}/{$total} attempts ({$workers} workers)");
            if (!$status['running']) {
                break;
            }
            usleep(500000); // 0.5s
        }
        // Final count
        clearstatcache(true, $resultsfile);
        $done = file_exists($resultsfile) ? count(file($resultsfile, FILE_SKIP_EMPTY_LINES)) : 0;
        $progressbar->update($done, $total, "Parallel regrade complete: {$done} attempts processed");
        proc_close($proc);

        // Cleanup
        @unlink($idsfile);
        @unlink($resultsfile);
        @rmdir($logdir);'''

if old in content:
    content = content.replace(old, new)
    with open(filepath, "w") as f:
        f.write(content)
    print("PATCHED v2 successfully")
else:
    print("ERROR: old pattern not found")
