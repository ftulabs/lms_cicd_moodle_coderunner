<?php
// Test-site check for browser-exam mode (exam_rules + quiz_settings). Never run on production.
define('CLI_SCRIPT', true);
require(__DIR__ . '/../../../config.php');
require_once($CFG->dirroot . '/mod/quiz/locallib.php');
use local_moopsext\local\exam_rules;
\core\session\manager::set_user(get_admin());
$fails = 0;
function check(bool $ok, string $what): void { global $fails; echo ($ok ? 'PASS ' : 'FAIL ') . "$what\n"; $fails += $ok ? 0 : 1; }

$cm = get_coursemodule_from_id('quiz', (int)$argv[1], 0, false, MUST_EXIST);
$quizid = (int)$cm->instance;
$DB->set_field('quiz', 'questionsperpage', 1, ['id' => $quizid]);
quiz_repaginate_questions($quizid, 1);
$DB->delete_records('quizaccess_examlock', ['quizid' => $quizid]);

// 1. Default apply = browser exam.
$log = exam_rules::apply($quizid, 'pw123');
$lock = $DB->get_record('quizaccess_examlock', ['quizid' => $quizid]);
check($lock && $lock->enabled == 1 && $lock->browsercheck == 1, 'apply() default turns on monitoring + browser Check');
check((int)$DB->get_field('quiz', 'questionsperpage', ['id' => $quizid]) === 0, 'all questions on one page');
check($DB->count_records_select('quiz_slots', 'quizid = ? AND page <> 1', [$quizid]) === 0, 'slots repaginated to page 1');
check($DB->get_field('quiz', 'preferredbehaviour', ['id' => $quizid]) === 'deferredfeedback', 'deferred feedback kept');
check(strpos($log[0], 'browser exam on') !== false && strpos($log[0], 'SEB off') !== false, 'log line: ' . $log[0]);

// 2. SEB explicitly requested -> browser exam off.
exam_rules::apply($quizid, 'pw123', 'quit1', true);
check(!$DB->record_exists('quizaccess_examlock', ['quizid' => $quizid]), 'seb=true turns browser exam off');
$seb = $DB->get_record('quizaccess_seb_quizsettings', ['quizid' => $quizid]);
check($seb && (int)$seb->requiresafeexambrowser > 0, 'seb=true turns SEB on');

// 3. quiz_settings browserexam=1 switches SEB -> browser exam.
$teacher = $DB->get_record_sql("SELECT u.* FROM {user} u JOIN {role_assignments} ra ON ra.userid = u.id
    JOIN {context} c ON c.id = ra.contextid AND c.contextlevel = 50 AND c.instanceid = ?
    JOIN {role} r ON r.id = ra.roleid AND r.shortname = 'editingteacher'", [$cm->course], IGNORE_MULTIPLE);
$prev = \local_moopsext\external\quiz_settings::execute($teacher->email, 0, $cm->id, '__keep__', -1, -1, '__keep__', -1, '', -1, true, 1);
check($prev['status'] === 'preview' && strpos($prev['summary'], 'browser exam: off -> on') !== false, 'quiz_settings preview: ' . str_replace("\n", ' / ', $prev['summary']));
check(!$DB->record_exists('quizaccess_examlock', ['quizid' => $quizid]), 'preview changes nothing');
$done = \local_moopsext\external\quiz_settings::execute($teacher->email, 0, $cm->id, '__keep__', -1, -1, '__keep__', -1, '', -1, false, 1);
check($done['status'] === 'done' && $DB->record_exists('quizaccess_examlock', ['quizid' => $quizid, 'browsercheck' => 1]), 'quiz_settings browserexam=1 applied');
$seb = $DB->get_record('quizaccess_seb_quizsettings', ['quizid' => $quizid]);
check((int)$seb->requiresafeexambrowser === 0, 'SEB switched off');
$err = '';
try { \local_moopsext\external\quiz_settings::execute($teacher->email, 0, $cm->id, '__keep__', -1, 1, '__keep__', -1, '', -1, true, 1); }
catch (Throwable $e) { $err = $e->getMessage(); }
check(strpos($err, 'either') !== false, 'refuses seb=1 and browserexam=1 together');

// 4. The copier carries the setting.
$target = $DB->get_record('course', ['id' => $cm->course]);
$newcmid = \local_moopsext\local\quiz_copier::copy($cm->id, $target, 0);
$newquiz = (int)get_coursemodule_from_id('quiz', $newcmid)->instance;
check($DB->record_exists('quizaccess_examlock', ['quizid' => $newquiz, 'browsercheck' => 1]), 'quiz_copier copies browser exam');
course_delete_module($newcmid);

$DB->set_field('quiz', 'preferredbehaviour', 'deferredfeedback', ['id' => $quizid]);
echo $fails ? "FAILURES: $fails\n" : "ALL PASS\n";
