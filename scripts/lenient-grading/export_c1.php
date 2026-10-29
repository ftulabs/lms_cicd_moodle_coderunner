<?php
// Export each attempt's last checked answer + its raw fraction for the given questions.
// Usage: sudo -u www-data php export_c1.php <qid,qid,...> <out.json>
define('CLI_SCRIPT', true);
require('/var/www/html/moodle/config.php');
global $DB;
[$insql, $params] = $DB->get_in_or_equal(array_map('intval', explode(',', $argv[1])));
$rows = $DB->get_records_sql("
    SELECT qa.id, qa.questionid,
           (SELECT d.value FROM {question_attempt_steps} s JOIN {question_attempt_step_data} d ON d.attemptstepid = s.id
             WHERE s.questionattemptid = qa.id AND d.name = '-_rawfraction' ORDER BY s.sequencenumber DESC LIMIT 1) AS raw,
           (SELECT s.id FROM {question_attempt_steps} s JOIN {question_attempt_step_data} d ON d.attemptstepid = s.id
             WHERE s.questionattemptid = qa.id AND d.name = '-_rawfraction' ORDER BY s.sequencenumber DESC LIMIT 1) AS rawstep
      FROM {question_attempts} qa WHERE qa.questionid $insql", $params);
$items = [];
foreach ($rows as $r) {
    if ($r->rawstep === null) {
        continue;
    }
    // The answer graded at that step is the latest 'answer' at or before it.
    $ans = $DB->get_field_sql("
        SELECT d.value FROM {question_attempt_steps} s JOIN {question_attempt_step_data} d ON d.attemptstepid = s.id
         WHERE s.questionattemptid = ? AND d.name = 'answer'
           AND s.sequencenumber <= (SELECT sequencenumber FROM {question_attempt_steps} WHERE id = ?)
         ORDER BY s.sequencenumber DESC LIMIT 1", [$r->id, $r->rawstep]);
    if ($ans === false) {
        continue;
    }
    $items[] = ['key' => "qa{$r->id}", 'qid' => (int)$r->questionid, 'answer' => $ans, 'stored' => (float)$r->raw];
}
file_put_contents($argv[2], json_encode($items));
echo count($items), " items\n";
