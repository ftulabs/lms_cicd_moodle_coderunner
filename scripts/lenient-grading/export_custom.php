<?php
// Dump template + tests of the given CodeRunner questions as JSON. Usage: php export_custom.php <qids,comma>
define('CLI_SCRIPT', true);
require('/var/www/html/moodle/config.php');
global $DB;
$out = [];
foreach (array_map('intval', explode(',', $argv[1])) as $qid) {
    $out[$qid] = [
        'template' => $DB->get_field('question_coderunner_options', 'template', ['questionid' => $qid], MUST_EXIST),
        'answer' => $DB->get_field('question_coderunner_options', 'answer', ['questionid' => $qid]),
        'tests' => array_values(array_map(fn($t) => ['id' => (int) $t->id, 'testcode' => $t->testcode, 'expected' => $t->expected],
            $DB->get_records('question_coderunner_tests', ['questionid' => $qid], 'id', 'id, testcode, expected'))),
    ];
}
echo json_encode($out, JSON_UNESCAPED_UNICODE);
