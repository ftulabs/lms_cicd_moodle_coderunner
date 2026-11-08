<?php
// This file is part of Moodle - http://moodle.org/
//
// Moodle is free software: you can redistribute it and/or modify
// it under the terms of the GNU General Public License as published by
// the Free Software Foundation, either version 3 of the License, or
// (at your option) any later version.

/**
 * Output hook: show manual-grading marks with at most 2 decimals.
 *
 * Moodle pre-fills the manual mark box with the raw current mark (e.g. 0.1666667 for 1/3 of 0.5).
 * The box now shows it rounded to 2 decimals. An untouched box submits its original value, so saving
 * a comment never changes a grade by itself; a typed mark is rounded to 2 decimals before saving.
 * A typed formula such as (2/3)*0.5 is calculated (digits, + - * / ( ) only) when the box loses focus.
 *
 * @package    local_regradetracker
 * @copyright  2026 FTU Labs
 * @license    http://www.gnu.org/copyleft/gpl.html GNU GPL v3 or later
 */

namespace local_regradetracker;

use core\hook\output\before_footer_html_generation;

/**
 * Hook callbacks.
 */
class hook_callbacks {

    /** Pages with manual mark boxes: the single-question comment page and the grading report. */
    const PAGETYPES = ['mod-quiz-comment', 'mod-quiz-report'];

    /** Rounds the mark boxes; see the file comment. */
    const SCRIPT = <<<'JS'
(function() {
    var SELECTOR = 'input[type="text"][name$="_-mark"]';
    function round2(value) {
        var n = parseFloat(String(value).replace(',', '.'));
        return isNaN(n) ? null : String(Math.round((n + Number.EPSILON) * 100) / 100);
    }
    function calculate(box) {
        var text = box.value.replace(/,/g, '.').trim();
        if (!/[-+*\/()]/.test(text.replace(/^-/, '')) || !/^[\d.\s+\-*\/()]+$/.test(text)) {
            return;
        }
        try {
            var result = Function('"use strict"; return (' + text + ');')();
            if (typeof result === 'number' && isFinite(result)) {
                box.value = round2(result);
            }
        } catch (err) {
            // Leave the text as typed; Moodle reports the invalid mark.
        }
    }
    document.addEventListener('change', function(e) {
        if (e.target.matches && e.target.matches(SELECTOR)) {
            calculate(e.target);
        }
    }, true);
    document.querySelectorAll(SELECTOR).forEach(function(box) {
        var shown = round2(box.value);
        if (box.value !== '' && shown !== null && shown !== box.value) {
            box.setAttribute('data-rgt-orig', box.value);
            box.setAttribute('data-rgt-shown', shown);
            box.value = shown;
        }
    });
    document.addEventListener('submit', function(e) {
        e.target.querySelectorAll(SELECTOR).forEach(function(box) {
            calculate(box);
            var orig = box.getAttribute('data-rgt-orig');
            if (orig !== null && box.value === box.getAttribute('data-rgt-shown')) {
                box.value = orig;
            } else if (/[.,]\d{3,}/.test(box.value) && round2(box.value) !== null) {
                box.value = round2(box.value);
            }
        });
    }, true);
})();
JS;

    /**
     * Add the rounding script to manual-grading pages.
     *
     * @param before_footer_html_generation $hook
     */
    public static function before_footer(before_footer_html_generation $hook): void {
        global $PAGE;
        if (in_array($PAGE->pagetype, self::PAGETYPES, true)) {
            $hook->add_html('<script>' . self::SCRIPT . '</script>');
        }
    }
}
