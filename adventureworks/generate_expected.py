from pathlib import Path
import xml.etree.ElementTree as ET
import subprocess
import re

DB = str(Path(__file__).parent / "AdventureWorksLT2019.db")
INPUT_XML = str(Path(__file__).parent / "backup_fixed.xml")
OUTPUT_XML = str(Path(__file__).parent / "backup_final.xml")

def run_sql(sql):
    commands = f".mode column\n.headers on\n{sql.strip()}\n-- Test 1\n"
    result = subprocess.run(["sqlite3", DB], input=commands, capture_output=True, text=True)
    return result.stdout

with open(INPUT_XML, "r", encoding="utf-8") as f:
    content = f.read()

tree = ET.parse(INPUT_XML)
root = tree.getroot()

questions = root.findall("question[@type='coderunner']")
print(f"Found {len(questions)} questions\n")

ok, skipped = 0, 0
for q in questions:
    name = q.find("name/text").text
    answer_el = q.find("answer")
    if answer_el is None or not (answer_el.text or "").strip():
        print(f"  SKIP (no answer): {name}")
        skipped += 1
        continue

    output = run_sql(answer_el.text)
    expected_el = q.find("testcases/testcase/expected/text")
    if expected_el is not None:
        expected_el.text = output
        print(f"  OK: {name}")
        ok += 1
    else:
        print(f"  SKIP (no expected tag): {name}")
        skipped += 1

ET.indent(tree, space="  ")
tree.write(OUTPUT_XML, encoding="UTF-8", xml_declaration=True)
print(f"\nDone: {ok} updated, {skipped} skipped → {OUTPUT_XML}")
