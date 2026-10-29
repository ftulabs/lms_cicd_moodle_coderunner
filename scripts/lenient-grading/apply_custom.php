<?php
// Apply converted templates/testcodes from convert_custom.py. Usage: php apply_custom.php <custom_new.json>
define('CLI_SCRIPT', true);
require('/var/www/html/moodle/config.php');
global $DB;

$data = json_decode(file_get_contents($argv[1]), true);
$transaction = $DB->start_delegated_transaction();
foreach ($data as $qid => $q) {
    $DB->set_field('question_coderunner_options', 'template', $q['template'], ['questionid' => $qid]);
    foreach ($q['tests'] as $testid => $code) {
        $DB->set_field('question_coderunner_tests', 'testcode', $code, ['id' => $testid, 'questionid' => $qid]);
    }
    echo "$qid: template + " . count($q['tests']) . " tests\n";
}
$transaction->allow_commit();
