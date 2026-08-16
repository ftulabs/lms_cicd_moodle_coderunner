<?php
/**
 * Export final exam grades from Moodle quizzes.
 *
 * Outputs:
 *   {outdir}/{CourseName}/{ClassGroup}.csv        — grades grouped by class
 *   {outdir}/{CourseName}/_All_Students.csv       — combined grade sheet
 *   {outdir}/{CourseName}/{uid}_{Name}/grades.csv — per-student grade card
 *
 * Usage: sudo -u www-data php export_grades.php [outdir]
 */
define('CLI_SCRIPT', true);
require('/var/www/html/moodle/config.php');
global $DB;

$outdir = $argv[1] ?? '/tmp/final_grades';
@exec("rm -rf " . escapeshellarg($outdir));
@mkdir($outdir, 0755, true);

function vn_to_ascii($str) {
    $map = [
        'à'=>'a','á'=>'a','ả'=>'a','ã'=>'a','ạ'=>'a',
        'ă'=>'a','ằ'=>'a','ắ'=>'a','ẳ'=>'a','ẵ'=>'a','ặ'=>'a',
        'â'=>'a','ầ'=>'a','ấ'=>'a','ẩ'=>'a','ẫ'=>'a','ậ'=>'a',
        'đ'=>'d',
        'è'=>'e','é'=>'e','ẻ'=>'e','ẽ'=>'e','ẹ'=>'e',
        'ê'=>'e','ề'=>'e','ế'=>'e','ể'=>'e','ễ'=>'e','ệ'=>'e',
        'ì'=>'i','í'=>'i','ỉ'=>'i','ĩ'=>'i','ị'=>'i',
        'ò'=>'o','ó'=>'o','ỏ'=>'o','õ'=>'o','ọ'=>'o',
        'ô'=>'o','ồ'=>'o','ố'=>'o','ổ'=>'o','ỗ'=>'o','ộ'=>'o',
        'ơ'=>'o','ờ'=>'o','ớ'=>'o','ở'=>'o','ỡ'=>'o','ợ'=>'o',
        'ù'=>'u','ú'=>'u','ủ'=>'u','ũ'=>'u','ụ'=>'u',
        'ư'=>'u','ừ'=>'u','ứ'=>'u','ử'=>'u','ữ'=>'u','ự'=>'u',
        'ỳ'=>'y','ý'=>'y','ỷ'=>'y','ỹ'=>'y','ỵ'=>'y',
        'À'=>'A','Á'=>'A','Ả'=>'A','Ã'=>'A','Ạ'=>'A',
        'Ă'=>'A','Ằ'=>'A','Ắ'=>'A','Ẳ'=>'A','Ẵ'=>'A','Ặ'=>'A',
        'Â'=>'A','Ầ'=>'A','Ấ'=>'A','Ẩ'=>'A','Ẫ'=>'A','Ậ'=>'A',
        'Đ'=>'D',
        'È'=>'E','É'=>'E','Ẻ'=>'E','Ẽ'=>'E','Ẹ'=>'E',
        'Ê'=>'E','Ề'=>'E','Ế'=>'E','Ể'=>'E','Ễ'=>'E','Ệ'=>'E',
        'Ì'=>'I','Í'=>'I','Ỉ'=>'I','Ĩ'=>'I','Ị'=>'I',
        'Ò'=>'O','Ó'=>'O','Ỏ'=>'O','Õ'=>'O','Ọ'=>'O',
        'Ô'=>'O','Ồ'=>'O','Ố'=>'O','Ổ'=>'O','Ỗ'=>'O','Ộ'=>'O',
        'Ơ'=>'O','Ờ'=>'O','Ớ'=>'O','Ở'=>'O','Ỡ'=>'O','Ợ'=>'O',
        'Ù'=>'U','Ú'=>'U','Ủ'=>'U','Ũ'=>'U','Ụ'=>'U',
        'Ư'=>'U','Ừ'=>'U','Ứ'=>'U','Ử'=>'U','Ữ'=>'U','Ự'=>'U',
        'Ỳ'=>'Y','Ý'=>'Y','Ỷ'=>'Y','Ỹ'=>'Y','Ỵ'=>'Y',
    ];
    $str = strtr($str, $map);
    $str = preg_replace('/[^a-zA-Z0-9 _.-]/', '', $str);
    $str = preg_replace('/\s+/', '_', trim($str));
    $str = preg_replace('/_+/', '_', $str);
    return $str;
}

function extract_class($firstname) {
    if (preg_match('/^(K\d+(?:\.FTU)?)\b/i', $firstname, $m)) {
        return strtoupper($m[1]);
    }
    return 'Other';
}

// Site-specific; see courses.example.json.
$cfgPath = __DIR__ . '/courses.json';
if (!file_exists($cfgPath)) {
    fwrite(STDERR, "missing courses.json -- copy courses.example.json and edit it\n");
    exit(1);
}
$courses = array_map(function ($c) {
    return [
        'id'      => $c['moodle_id'],
        'name'    => $c['key'],
        'quizzes' => array_combine(
            array_map('intval', array_keys($c['quiz_ids'])),
            array_values($c['quiz_ids'])
        ),
    ];
}, json_decode(file_get_contents($cfgPath), true)['courses']);

foreach ($courses as $course) {
    $students = [];
    $quizLabels = array_values($course['quizzes']);

    foreach ($course['quizzes'] as $quizid => $quizlabel) {
        $attempts = $DB->get_records_sql(
            "SELECT qa.userid, qa.sumgrades, qa.attempt, qa.timestart, qa.timefinish,
                    u.username, u.firstname, u.lastname,
                    q.sumgrades AS quiz_sumgrades, q.grade AS quiz_grade
             FROM {quiz_attempts} qa
             JOIN {user} u ON u.id = qa.userid
             JOIN {quiz} q ON q.id = qa.quiz
             WHERE qa.quiz = ? AND qa.state = 'finished'
             ORDER BY u.lastname, u.firstname",
            [$quizid]
        );

        foreach ($attempts as $att) {
            $uid = $att->userid;
            if (!isset($students[$uid])) {
                $students[$uid] = [
                    'userid'   => $uid,
                    'username' => $att->username,
                    'fullname' => $att->firstname . ' ' . $att->lastname,
                    'class'    => extract_class($att->firstname),
                    'safename' => vn_to_ascii($att->firstname . ' ' . $att->lastname),
                    'grades'   => [],
                ];
            }

            // Scale raw sumgrades to quiz grade (e.g. 10-point scale)
            $scaled = ($att->quiz_sumgrades > 0)
                ? round(($att->sumgrades / $att->quiz_sumgrades) * $att->quiz_grade, 2)
                : 0;

            // Keep best attempt per quiz
            if (!isset($students[$uid]['grades'][$quizlabel]) ||
                $scaled > $students[$uid]['grades'][$quizlabel]) {
                $students[$uid]['grades'][$quizlabel] = $scaled;
            }
        }
    }

    // ── Per-student grade card ──
    foreach ($students as $s) {
        $sdir = $outdir . '/' . $course['name'] . '/' . $s['userid'] . '_' . $s['safename'];
        @mkdir($sdir, 0755, true);

        $fp = fopen($sdir . '/grades.csv', 'w');
        fwrite($fp, "\xEF\xBB\xBF");
        fputcsv($fp, ['Quiz', 'Grade']);
        foreach ($quizLabels as $ql) {
            fputcsv($fp, [$ql, $s['grades'][$ql] ?? 'N/A']);
        }
        fclose($fp);
    }

    // ── Group by class ──
    $classes = [];
    foreach ($students as $s) {
        $classes[$s['class']][] = $s;
    }
    ksort($classes);

    // ── Per-class CSV ──
    foreach ($classes as $className => $classStudents) {
        usort($classStudents, fn($a, $b) => strcmp($a['fullname'], $b['fullname']));

        $fname = $outdir . '/' . $course['name'] . '/' . $className . '.csv';
        $fp = fopen($fname, 'w');
        fwrite($fp, "\xEF\xBB\xBF");
        fputcsv($fp, array_merge(['User ID', 'Username', 'Full Name'], $quizLabels));
        foreach ($classStudents as $s) {
            $row = [$s['userid'], $s['username'], $s['fullname']];
            foreach ($quizLabels as $ql) { $row[] = $s['grades'][$ql] ?? ''; }
            fputcsv($fp, $row);
        }
        fclose($fp);
        echo $course['name'] . "/$className.csv: " . count($classStudents) . " students\n";
    }

    // ── Combined CSV ──
    $allStudents = [];
    foreach ($classes as $cs) { $allStudents = array_merge($allStudents, $cs); }
    usort($allStudents, fn($a, $b) =>
        strcmp($a['class'], $b['class']) ?: strcmp($a['fullname'], $b['fullname'])
    );

    $allFile = $outdir . '/' . $course['name'] . '/_All_Students.csv';
    $fp = fopen($allFile, 'w');
    fwrite($fp, "\xEF\xBB\xBF");
    fputcsv($fp, array_merge(['User ID', 'Username', 'Class', 'Full Name'], $quizLabels));
    foreach ($allStudents as $s) {
        $row = [$s['userid'], $s['username'], $s['class'], $s['fullname']];
        foreach ($quizLabels as $ql) { $row[] = $s['grades'][$ql] ?? ''; }
        fputcsv($fp, $row);
    }
    fclose($fp);
    echo $course['name'] . "/_All_Students.csv: " . count($allStudents) . " students\n\n";
}

echo "Export complete to: {$outdir}\n";
