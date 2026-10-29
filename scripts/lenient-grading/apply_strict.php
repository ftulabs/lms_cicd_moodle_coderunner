<?php
// Install the updated python3_ftds template and set {"strict": true} on the given questions.
// Usage: sudo -u www-data php apply_strict.php <template-file> <qid,qid,...>
define('CLI_SCRIPT', true);
require('/var/www/html/moodle/config.php');
global $DB;
$tpl = file_get_contents($argv[1]);
if (!$tpl || strpos($tpl, 'QUESTION.parameters.strict') === false) {
    die("bad template file\n");
}
$DB->set_field('question_coderunner_options', 'template', $tpl, ['questionid' => 1405065]);
foreach (array_map('intval', explode(',', $argv[2])) as $qid) {
    $DB->set_field('question_coderunner_options', 'templateparams', '{"strict": true}', ['questionid' => $qid]);
}
purge_all_caches();
echo "ok\n";
