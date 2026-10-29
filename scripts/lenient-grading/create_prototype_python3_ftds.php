<?php
/**
 * Create (or update) the site-wide CodeRunner prototype "python3_ftds": a copy of the built-in
 * python3 prototype whose per-test TemplateGrader compares output leniently.
 * Lives in system category FTDS_PROTOTYPES so every course can use it.
 *
 * Usage: sudo -u www-data php create_prototype_python3_ftds.php <template-file>
 */
define('CLI_SCRIPT', true);
require('/var/www/html/moodle/config.php');

global $DB;

const TYPE = 'python3_ftds';
const BUILTIN_PYTHON3 = 1344917;

$template = file_get_contents($argv[1] ?? '');
if (!$template) {
    die("Usage: php create_prototype_python3_ftds.php <template-file>\n");
}
$systemcontextid = context_system::instance()->id;
$admin = get_admin();

$existing = $DB->get_record('question_coderunner_options', ['coderunnertype' => TYPE, 'prototypetype' => 2]);
if ($existing) {
    $DB->set_field('question_coderunner_options', 'template', $template, ['id' => $existing->id]);
    echo "Updated template of existing prototype question {$existing->questionid}\n";
    exit(0);
}

$transaction = $DB->start_delegated_transaction();

$top = $DB->get_record('question_categories', ['contextid' => $systemcontextid, 'parent' => 0], '*', MUST_EXIST);
$category = $DB->get_record('question_categories', ['contextid' => $systemcontextid, 'name' => 'FTDS_PROTOTYPES']);
if (!$category) {
    $category = (object) [
        'name' => 'FTDS_PROTOTYPES',
        'contextid' => $systemcontextid,
        'info' => 'FTDS CodeRunner prototypes (lenient output comparison).',
        'infoformat' => FORMAT_HTML,
        'stamp' => make_unique_id_code(),
        'parent' => $top->id,
        'sortorder' => 999,
    ];
    $category->id = $DB->insert_record('question_categories', $category);
}

$now = time();
$question = (object) [
    'parent' => 0,
    'name' => 'PROTOTYPE_python3_ftds',
    'questiontext' => '<p>Python 3, lenient grading: output is compared ignoring Vietnamese diacritics, case, '
        . 'spacing and punctuation (brackets still count); numbers compare by value; input() prompt text is '
        . 'accepted with or without. Each test runs separately with its own stdin; test code runs after the '
        . 'student answer in the same namespace.</p>',
    'questiontextformat' => FORMAT_HTML,
    'generalfeedback' => '',
    'generalfeedbackformat' => FORMAT_HTML,
    'defaultmark' => 1,
    'penalty' => 0,
    'qtype' => 'coderunner',
    'length' => 1,
    'stamp' => make_unique_id_code(),
    'timecreated' => $now,
    'timemodified' => $now,
    'createdby' => $admin->id,
    'modifiedby' => $admin->id,
];
$question->id = $DB->insert_record('question', $question);
$entryid = $DB->insert_record('question_bank_entries', (object) [
    'questioncategoryid' => $category->id,
    'idnumber' => null,
    'ownerid' => $admin->id,
]);
$DB->insert_record('question_versions', (object) [
    'questionbankentryid' => $entryid,
    'version' => 1,
    'questionid' => $question->id,
    'status' => 'ready',
]);

$options = $DB->get_record('question_coderunner_options', ['questionid' => BUILTIN_PYTHON3], '*', MUST_EXIST);
unset($options->id);
$options->questionid = $question->id;
$options->coderunnertype = TYPE;
$options->prototypetype = 2;
$options->template = $template;
$options->iscombinatortemplate = 0;
$options->testsplitterre = '';
$options->grader = 'TemplateGrader';
$options->allornothing = 0;
$options->penaltyregime = '0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0';
$DB->insert_record('question_coderunner_options', $options);

$transaction->allow_commit();
echo "Created prototype question {$question->id} in category {$category->id} (context $systemcontextid)\n";
