<?php
/**
 * Apply lenient grading to the course-46 final (quiz 655) questions.
 *
 * Q1/Q3/Q4 (stdin tests): per-test TemplateGrader that hides input() prompts and compares
 *   output ignoring diacritics, case, spacing and punctuation (numbers by value).
 * Q2 (substring tests): same normalisation applied to both needle and output.
 * Q6: student code runs block by block so one broken line no longer zeros every sub-question.
 *
 * Usage: sudo -u www-data php apply_lenient_655.php <dir-with-templates> [--apply]
 */
define('CLI_SCRIPT', true);
require('/var/www/html/moodle/config.php');

global $DB;

$dir = rtrim($argv[1] ?? '', '/');
$apply = in_array('--apply', $argv, true);
$stdintpl = file_get_contents("$dir/tpl_stdin_lenient.py.twig");
$q2tpl = file_get_contents("$dir/tpl_q2_norm.py.twig");
$q6tpl = file_get_contents("$dir/tpl_q6_blocks.py.twig");
if (!$stdintpl || !$q2tpl || !$q6tpl) {
    die("Missing template files in $dir\n");
}

$optionchanges = [
    1358829 => ['template' => $stdintpl, 'grader' => 'TemplateGrader', 'iscombinatortemplate' => 0],
    1358831 => ['template' => $stdintpl, 'grader' => 'TemplateGrader', 'iscombinatortemplate' => 0],
    1358832 => ['template' => $stdintpl, 'grader' => 'TemplateGrader', 'iscombinatortemplate' => 0],
    1358830 => ['template' => $q2tpl],
    1358835 => ['template' => $q6tpl],
];

$transaction = $DB->start_delegated_transaction();
foreach ($optionchanges as $qid => $fields) {
    $opt = $DB->get_record('question_coderunner_options', ['questionid' => $qid], '*', MUST_EXIST);
    foreach ($fields as $name => $value) {
        $opt->$name = $value;
    }
    echo "Q$qid options: " . implode(', ', array_keys($fields)) . "\n";
    if ($apply) {
        $DB->update_record('question_coderunner_options', $opt);
    }
}

// Q2 tests: 'Lấy Data: Data' in _out  ->  __n('Lấy Data: Data') in __n(_out)
foreach ($DB->get_records('question_coderunner_tests', ['questionid' => 1358830]) as $test) {
    $new = preg_replace("/('(?:[^'\\\\]|\\\\.)*') in _out/u", '__n($1) in __n(_out)', $test->testcode, -1, $count);
    if ($count !== 1) {
        throw new moodle_exception("Q2 test $test->id: expected 1 substring check, found $count");
    }
    echo "Q2 test $test->id: $new\n";
    if ($apply) {
        $DB->set_field('question_coderunner_tests', 'testcode', $new, ['id' => $test->id]);
    }
}

if ($apply) {
    $transaction->allow_commit();
    echo "APPLIED\n";
} else {
    echo "DRY RUN (pass --apply to write)\n";
}
