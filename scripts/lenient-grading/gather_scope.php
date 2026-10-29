<?php
// List plain python3 CodeRunner questions (no own template) used by quizzes in the given courses,
// and write validation items: each question's own answer + up to 5 distinct student answers.
// Usage: sudo -u www-data php gather_scope.php <courseids,comma> <outdir>
define('CLI_SCRIPT', true);
require('/var/www/html/moodle/config.php');
global $DB;

$outdir = rtrim($argv[2], '/');
if (str_starts_with($argv[1], 'q:')) {
    // Explicit question ids instead of courses.
    [$insql, $params] = $DB->get_in_or_equal(array_map('intval', explode(',', substr($argv[1], 2))));
    $sql = "SELECT co.questionid, co.answer FROM {question_coderunner_options} co WHERE co.questionid $insql";
} else {
[$insql, $params] = $DB->get_in_or_equal(array_map('intval', explode(',', $argv[1])));
$sql = "SELECT DISTINCT v.questionid, co.answer
          FROM {quiz} qz
          JOIN {quiz_slots} s ON s.quizid = qz.id
          JOIN {question_references} r ON r.itemid = s.id AND r.component = 'mod_quiz' AND r.questionarea = 'slot'
          JOIN {question_versions} v ON v.questionbankentryid = r.questionbankentryid
          JOIN {question_coderunner_options} co ON co.questionid = v.questionid
         WHERE qz.course $insql
           AND v.version = (SELECT MAX(v2.version) FROM {question_versions} v2
                             WHERE v2.questionbankentryid = r.questionbankentryid)
           AND co.coderunnertype = 'python3' AND co.template IS NULL AND co.prototypetype = 0";
}
$questions = $DB->get_records_sql($sql, $params);
file_put_contents("$outdir/scope_qids.txt", implode("\n", array_keys($questions)) . "\n");

$items = [];
foreach ($questions as $q) {
    if (trim((string) $q->answer) !== '') {
        $items[] = ['key' => "ref-$q->questionid", 'qid' => (int) $q->questionid, 'answer' => $q->answer];
    }
    $answers = $DB->get_fieldset_sql(
        "SELECT d.value FROM {question_attempts} qa
           JOIN {question_attempt_steps} st ON st.questionattemptid = qa.id
           JOIN {question_attempt_step_data} d ON d.attemptstepid = st.id AND d.name = 'answer'
          WHERE qa.questionid = ? AND st.sequencenumber = (SELECT MAX(st2.sequencenumber)
                 FROM {question_attempt_steps} st2 JOIN {question_attempt_step_data} d2 ON d2.attemptstepid = st2.id
                WHERE st2.questionattemptid = qa.id AND d2.name = 'answer')
          ORDER BY qa.id DESC", [$q->questionid], 0, 40);
    $seen = [];
    foreach ($answers as $a) {
        if (count($seen) >= 5 || trim($a) === '' || isset($seen[md5($a)])) {
            continue;
        }
        $seen[md5($a)] = true;
        $items[] = ['key' => "s$q->questionid-" . count($seen), 'qid' => (int) $q->questionid, 'answer' => $a];
    }
}
foreach (array_chunk($items, 15) as $i => $chunk) {
    file_put_contents(sprintf('%s/c%04d.json', $outdir, $i), json_encode($chunk));
}
echo count($questions) . " questions, " . count($items) . " items\n";
