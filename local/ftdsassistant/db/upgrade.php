<?php
// This file is part of Moodle - http://moodle.org/
//
// Moodle is free software: you can redistribute it and/or modify
// it under the terms of the GNU General Public License as published by
// the Free Software Foundation, either version 3 of the License, or
// (at your option) any later version.

/**
 * Upgrade steps.
 *
 * @package    local_ftdsassistant
 * @copyright  2026 FTU Labs
 * @license    http://www.gnu.org/copyleft/gpl.html GNU GPL v3 or later
 */

/**
 * Upgrade the plugin.
 *
 * @param int $oldversion
 * @return bool
 */
function xmldb_local_ftdsassistant_upgrade($oldversion): bool {
    global $DB;
    $dbman = $DB->get_manager();

    if ($oldversion < 2026120300) {
        // Attachments, and the full FTU Assistant (every tool) instead of the course-only preset.
        $table = new xmldb_table('local_ftdsassistant_turn');
        $field = new xmldb_field('files', XMLDB_TYPE_TEXT, null, null, null, null, null, 'errormsg');
        if (!$dbman->field_exists($table, $field)) {
            $dbman->add_field($table, $field);
        }
        if (get_config('local_ftdsassistant', 'model') === 'moodle-course-assistant') {
            set_config('model', 'ftu-all-tools', 'local_ftdsassistant');
        }
        if (get_config('local_ftdsassistant', 'toolids') === 'moodle_course_creator') {
            set_config('toolids', 'edusoft_assistant', 'local_ftdsassistant');
        }
        upgrade_plugin_savepoint(true, 2026120300, 'local', 'ftdsassistant');
    }
    return true;
}
