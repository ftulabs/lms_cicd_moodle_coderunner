# Lenient CodeRunner grading (2026-10-29)

Graders were hand-fixing answers that were right but missed Vietnamese diacritics, had extra
spaces/punctuation, or printed `input()` prompts. These scripts make that the default.

## Prototype `python3_ftds`

`templates/tpl_python3_ftds.py.twig` — per-test TemplateGrader, installed as a system prototype
(question 1405065, category FTDS_PROTOTYPES) by `create_prototype_python3_ftds.php`.

- Output compared as tokens: diacritics (đ→d), case, spacing, punctuation ignored; brackets kept;
  numbers by value.
- Output with or without `input()` prompt text is accepted.
- Test code runs after the answer in the same namespace (`__student_answer__` available).
- When testcode is non-empty, the test code's own output alone is also accepted (matches the old
  combinator behaviour where stray top-level prints only hit test 1).
- Question parameter `{"discard_answer_output": true}` grades only the test code's output.
- Question parameter `{"strict": true}` compares exactly (trailing whitespace ignored), for tasks where
  case/spacing is the point (Final A/B/C C1 clean_shipments / clean_invoices / booking_revenue).
  `apply_strict.php <tpl> <qids>` installs the template and sets it; `export_c1.php` exports stored
  answers + raw fractions to check a change against the original grades.

New questions: set CodeRunner type to `python3_ftds`.

## Scripts (run on the Moodle VM as `sudo -u www-data php ...`, pass absolute paths)

| Script | Purpose |
|---|---|
| `gather_scope.php <courseids\|q:ids> <outdir>` | List plain python3 questions in courses + validation items (model + student answers) |
| `check_answers_655.php <items.json>` | Grade items in-memory against the live question definitions (old vs new comparison) |
| `export_custom.php` / `convert_custom.py` / `apply_custom.php` | Export custom-template exam questions, rewrite them (block-by-block exec, try-wrapped tests, normalised checks), apply |
| `apply_lenient_655.php <tpl-dir> [--apply]` | Per-question templates for course-46 final (quiz 655); uses `tpl_stdin_lenient`, `tpl_q2_norm`, `tpl_q6_blocks` |
| `recompute_quiz.php <quizid>` | Recompute attempt sumgrades + gradebook after a regrade |

Regrade itself: `local/regrade_direct_jobe.php` (see `scripts/regrade_direct_jobe.php`), one attempt
per process via `xargs -P`. Manual (mangr) overrides survive regrade.

Always back up `mdl_question_coderunner_options` + `mdl_question_answers`/tests before applying
(prod backups: `/var/backups/moodle/python3_ftds_switch_*`, `quiz65x_*`).

## Regrade tracker

`local/regradetracker` — quiz "More" menu → Regrade tracker: students × questions grid showing
Manual (hand-graded, who/when) / Reviewed (marked checked) / Pending, pending + per-question filters,
CSV export. Install by copying to `moodle/local/` and running `admin/cli/upgrade.php`.

Since 0.2.0 the plugin also observes `question_manually_graded` and sets
`quiz_overview_regrades.newfraction` to the slot's current fraction. Without it the overview report
keeps showing the regrade-time score ("old / new" total) after a TA hand-grades a regraded question,
even though the real attempt total and gradebook are correct. The 0.2.0 upgrade step fixes existing rows.

## SQL (TIN313) lenient grading

`templates/tpl_sql_lenient.py.twig` — per-test TemplateGrader for `sql_AdventureWorksLT2019` questions:
result tables compared cell by cell (column widths and `----` lines ignored), numbers only need the
same integer part. Applied to the TIN313I GD1.1 final (quiz 482, 53 questions) with
`apply_sql_lenient.php <tpl> 482`; regrade raised 11 students, lowered none.

## Manual mark box (plugin 0.3.0)

Output hook on `mod-quiz-comment` / `mod-quiz-report`: pre-filled marks are shown rounded to 2 decimals;
an untouched box submits its original value, a typed mark is rounded to 2 decimals.

## Manual grading shown as a regrade (plugin 0.4.0)

A hand-graded mark change creates a `quiz_overview_regrades` row (old = mark before the first manual
grade), so the overview report crosses out the old mark and shows "Done". The 0.4.0 upgrade backfilled
rows for manual grades since 2026-08-01. The mark box also calculates formulas like `(2/3)*0.5`.

## Regrade source in the overview report (plugin 0.5.0)

The Regrade column shows Done (auto) / Done (manual) / Done (auto + manual), read from the step history
(`classes/regrade_source.php`): manual = slot has a mangr step; auto = the row's old mark differs from the
mark just before the first manual grade, or there is no manual grade. Hover shows the meaning.
