<?php
// Recompute a quiz's final grades and push them to the gradebook after a CLI regrade.
define('CLI_SCRIPT', true);
require('/var/www/html/moodle/config.php');
require_once($CFG->dirroot . '/mod/quiz/lib.php');

$quizobj = \mod_quiz\quiz_settings::create((int) $argv[1]);
$quizobj->get_grade_calculator()->recompute_all_final_grades();
quiz_update_grades($quizobj->get_quiz());
echo "recomputed\n";
