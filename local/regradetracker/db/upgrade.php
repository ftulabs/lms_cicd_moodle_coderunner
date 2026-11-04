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
 * @package    local_regradetracker
 * @copyright  2026 FTU Labs
 * @license    http://www.gnu.org/copyleft/gpl.html GNU GPL v3 or later
 */

/**
 * Upgrade local_regradetracker.
 *
 * @param int $oldversion
 * @return bool
 */
function xmldb_local_regradetracker_upgrade($oldversion) {
    if ($oldversion < 2026110500) {
        // Fix regrade rows that went stale through manual grading before the observer existed.
        \local_regradetracker\observer::sync_regrade_rows();
        upgrade_plugin_savepoint(true, 2026110500, 'local', 'regradetracker');
    }
    return true;
}
