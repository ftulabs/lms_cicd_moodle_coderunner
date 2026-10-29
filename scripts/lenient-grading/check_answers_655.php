<?php
/**
 * Grade answers against the CURRENT question definitions in memory (nothing is saved).
 *
 * Input: JSON file [{"key": "...", "qid": 123, "answer": "..."}, ...]
 * Output: one JSON line per item: {"key", "fraction", "error"}
 *
 * Usage: sudo -u www-data php check_answers_655.php <items.json>
 */
define('CLI_SCRIPT', true);
require('/var/www/html/moodle/config.php');
require_once($CFG->libdir . '/questionlib.php');

$items = json_decode(file_get_contents($argv[1]), true);
foreach ($items as $item) {
    try {
        $question = question_bank::load_question($item['qid']);
        $quba = question_engine::make_questions_usage_by_activity('core_question_preview', context_system::instance());
        $quba->set_preferred_behaviour('deferredfeedback');
        $slot = $quba->add_question($question, 1);
        $quba->start_question($slot);
        $quba->process_action($slot, ['answer' => $item['answer'], 'language' => 'python3']);
        $quba->finish_all_questions();
        echo json_encode(['key' => $item['key'], 'fraction' => $quba->get_question_fraction($slot)]) . "\n";
    } catch (Throwable $e) {
        echo json_encode(['key' => $item['key'], 'fraction' => null, 'error' => $e->getMessage()]) . "\n";
    }
}
