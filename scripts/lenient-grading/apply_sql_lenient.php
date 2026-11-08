<?php
// Give quiz 482's SQL questions the lenient per-test template (TemplateGrader).
// Usage: sudo -u www-data php apply_sql_lenient.php <template-file> <quizid>
define('CLI_SCRIPT', true);
require('/var/www/html/moodle/config.php');
global $DB;
$tpl = file_get_contents($argv[1]);
if (!$tpl || strpos($tpl, 'same_table') === false) {
    die("bad template file\n");
}
$qids = $DB->get_fieldset_sql("SELECT DISTINCT qat.questionid FROM {question_attempts} qat
    JOIN {quiz_attempts} qa ON qa.uniqueid = qat.questionusageid
    JOIN {question_coderunner_options} o ON o.questionid = qat.questionid
   WHERE qa.quiz = ? AND o.coderunnertype = 'sql_AdventureWorksLT2019'", [(int)$argv[2]]);
foreach ($qids as $qid) {
    $DB->execute("UPDATE {question_coderunner_options} SET template = ?, grader = 'TemplateGrader',
        iscombinatortemplate = 0 WHERE questionid = ?", [$tpl, $qid]);
}
purge_all_caches();
echo count($qids), " questions updated\n";
