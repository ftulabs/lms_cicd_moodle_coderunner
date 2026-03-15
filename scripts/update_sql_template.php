#!/usr/bin/env php
<?php
/**
 * Update the sql_AdventureWorksLT2019 CodeRunner prototype template
 * to use sqlglot for MySQL/T-SQL → SQLite transpilation.
 *
 * Run on the Moodle server:
 *   cd /var/www/html/moodle && php /path/to/update_sql_template.php
 */

define('CLI_SCRIPT', true);
require('config.php');

// The new template with sqlglot transpilation
$new_template = <<<'TEMPLATE'
import subprocess, os, shutil, re

student_answer = """{{ STUDENT_ANSWER | e('py') }}""".rstrip()
column_widths = []
{% for width in QUESTION.parameters.columnwidths %}
column_widths.append({{width}})
{% endfor %}

if not student_answer.endswith(';'):
    student_answer = student_answer + ';'

# Transpile MySQL/T-SQL → SQLite via sqlglot
try:
    import sqlglot
    # Try T-SQL first (covers TOP N, ISNULL, square brackets, etc.)
    transpiled = sqlglot.transpile(student_answer, read="tsql", write="sqlite")
    student_answer = '\n'.join(transpiled)
except Exception:
    # If transpilation fails, fall through to raw SQL (original behavior)
    pass

db_files = [fname for fname in os.listdir() if fname.endswith('.db')]
if len(db_files) == 0:
    raise Exception("No DB files found!")
elif len(db_files) == 1:
    db_working = db_files[0][:-3]
else:
    raise Exception("Multiple DB files not implemented yet, sorry!")

SEPARATOR = "#<ab@17943918#@>#"
controls = [".mode column", ".headers on"]
if column_widths:
    controls.append(".width " + ' '.join(str(width) for width in column_widths))
prelude = '\n'.join(controls) + '\n'

{% for TEST in TESTCASES %}
shutil.copyfile(db_files[0], db_working)
testcode = """{{ TEST.testcode | e('py') }}"""
extra = """{{ TEST.extra | e('py') }}"""
code_to_run = '\n'.join([prelude, extra, student_answer, testcode])
with open('commands', 'w') as sqlite_commands:
    sqlite_commands.write(code_to_run)

with open('commands') as cmd_input:
    text_input = cmd_input.read()
    try:
        output = subprocess.check_output(['sqlite3', db_working], input=text_input,
                 universal_newlines=True)
        print(output)
    except Exception as e:
        raise Exception("sqlite3 error: " + str(e))

{% if not loop.last %}
print(SEPARATOR)
{% endif %}
{% endfor %}
TEMPLATE;

// Find and update ALL sql-related prototype records
$records = $DB->get_records_sql(
    "SELECT id, coderunnertype, prototypetype, template
     FROM {question_coderunner_options}
     WHERE coderunnertype LIKE 'sql%' AND prototypetype > 0"
);

if (empty($records)) {
    echo "ERROR: No sql prototypes found\n";
    exit(1);
}

$count = 0;
foreach ($records as $record) {
    $DB->set_field('question_coderunner_options', 'template', $new_template, ['id' => $record->id]);
    $count++;
    echo "Updated prototype id={$record->id} type={$record->coderunnertype} (proto={$record->prototypetype})\n";
}

echo "Done. Updated {$count} prototype(s).\n";
echo "Students can now write T-SQL (SELECT TOP 5, ISNULL, [brackets], etc.) and it will be transpiled to SQLite.\n";
