#!/usr/bin/env python3
"""Merge final exam grades with xlsx roster order and midterm participation data.

For each course:
- Uses xlsx roster as the authoritative sort order (Vietnamese alphabetical by first name)
- Extracts student ID from email in CSV (e.g. k61.0000000001@ftu.edu.vn -> 0000000001)
- Matches students by student ID
- Adds Phat_Bieu (participation count) from xlsx
- Outputs new CSV: _All_Students_Merged.csv
- Students in xlsx but not in exam CSV get blank exam scores
- Students in exam CSV but not in xlsx are appended at the end
"""
from __future__ import annotations

import csv
import re
import unicodedata
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent / "final_exams"


def extract_student_id(email: str) -> str:
    """k61.0000000001@ftu.edu.vn -> 0000000001"""
    m = re.search(r"\.(\d{7,})@", email)
    return m.group(1) if m else ""


def parse_xlsx_roster(path: Path, pb_col: int = 9) -> list[dict]:
    """Parse xlsx to get ordered list of {student_id, full_name, first_name, phat_bieu}.

    pb_col: column index for participation count
        TIN313: 9 (col J, numeric count)
        TIN314: 28 (col AC, TPB summary)
    """
    wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb.active
    students = []
    for row in ws.iter_rows(min_row=12, max_row=ws.max_row, values_only=True):
        sid = str(row[2]).strip() if row[2] else ""
        if not (sid.isdigit() and len(sid) >= 7):
            continue
        # Name: col D (index 3) = last+middle, col F (index 5) = first
        last_middle = str(row[3]).strip() if row[3] else ""
        first = str(row[5]).strip() if row[5] else ""
        full_name = f"{last_middle} {first}".strip()
        # Participation count
        pb = row[pb_col] if pb_col < len(row) else None
        if pb is None or pb == "" or pb == "x":
            pb_val = 0
        else:
            try:
                pb_val = int(float(pb))
            except (ValueError, TypeError):
                pb_val = 0
        students.append({
            "student_id": sid,
            "full_name": full_name,
            "first_name": first,
            "phat_bieu": pb_val,
        })
    return students


def merge_course(
    csv_path: Path,
    xlsx_path: Path,
    coding_col: str,
    pb_col: int = 9,
    out_name: str = "_All_Students_Merged.csv",
) -> None:
    # Read existing CSV, index by student ID
    csv_by_id: dict[str, dict] = {}
    with csv_path.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        csv_fields = list(reader.fieldnames or [])
        for row in reader:
            sid = extract_student_id(row.get("Username", ""))
            if sid:
                csv_by_id[sid] = row

    # Parse xlsx roster (authoritative order)
    roster = parse_xlsx_roster(xlsx_path, pb_col=pb_col)

    # Output fields
    out_fields = [
        "STT", "Student_ID", "Class", "Full_Name", "First_Name",
        "Final_Theory", coding_col, "Exam_Grade", "Exam_Contribution",
        "Phat_Bieu",
    ]

    out_rows: list[dict] = []
    matched_ids: set[str] = set()

    for i, stu in enumerate(roster, 1):
        sid = stu["student_id"]
        csv_row = csv_by_id.get(sid)
        matched_ids.add(sid)

        if csv_row:
            theory = float(csv_row.get("Final_Theory") or 0)
            coding = float(csv_row.get(coding_col) or 0)
            exam_grade = round(theory * 0.2 + coding * 0.8, 2)
            out_rows.append({
                "STT": str(i),
                "Student_ID": sid,
                "Class": csv_row.get("Class", ""),
                "Full_Name": stu["full_name"],
                "First_Name": stu["first_name"],
                "Final_Theory": csv_row.get("Final_Theory", ""),
                coding_col: csv_row.get(coding_col, ""),
                "Exam_Grade": f"{exam_grade:.2f}",
                "Exam_Contribution": f"{round(exam_grade * 0.5, 2):.2f}",
                "Phat_Bieu": str(stu["phat_bieu"]),
            })
        else:
            # Student in roster but didn't take exam
            out_rows.append({
                "STT": str(i),
                "Student_ID": sid,
                "Class": "",
                "Full_Name": stu["full_name"],
                "First_Name": stu["first_name"],
                "Final_Theory": "",
                coding_col: "",
                "Exam_Grade": "",
                "Exam_Contribution": "",
                "Phat_Bieu": str(stu["phat_bieu"]),
            })

    # Append students in CSV but not in xlsx (extras)
    extras = 0
    stt = len(roster)
    for sid, csv_row in csv_by_id.items():
        if sid not in matched_ids:
            stt += 1
            extras += 1
            theory = float(csv_row.get("Final_Theory") or 0)
            coding = float(csv_row.get(coding_col) or 0)
            exam_grade = round(theory * 0.2 + coding * 0.8, 2)
            out_rows.append({
                "STT": str(stt),
                "Student_ID": sid,
                "Class": csv_row.get("Class", ""),
                "Full_Name": csv_row.get("Full Name", ""),
                "First_Name": csv_row.get("First_Name", ""),
                "Final_Theory": csv_row.get("Final_Theory", ""),
                coding_col: csv_row.get(coding_col, ""),
                "Exam_Grade": f"{exam_grade:.2f}",
                "Exam_Contribution": f"{round(exam_grade * 0.5, 2):.2f}",
                "Phat_Bieu": "0",
            })

    out_path = csv_path.parent / out_name
    with out_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=out_fields, quoting=csv.QUOTE_MINIMAL)
        writer.writeheader()
        writer.writerows(out_rows)

    matched = len(matched_ids & set(csv_by_id.keys()))
    no_exam = len(roster) - matched
    print(f"{out_path.relative_to(ROOT)}: {len(out_rows)} rows "
          f"(matched={matched}, no_exam={no_exam}, extras={extras})")


def main() -> None:
    merge_course(
        csv_path=ROOT / "TIN313_CSDL_Grades" / "_All_Students.csv",
        xlsx_path=ROOT / "tin313_contribution.xlsx",
        coding_col="Final_SQL",
        pb_col=9,  # col J: direct count
    )
    merge_course(
        csv_path=ROOT / "TIN314_Python_Grades" / "_All_Students.csv",
        xlsx_path=ROOT / "Tin314_phat_bieu.xlsx",
        coding_col="Final_CodingA",
        pb_col=28,  # col AC: TPB summary
    )


if __name__ == "__main__":
    main()
