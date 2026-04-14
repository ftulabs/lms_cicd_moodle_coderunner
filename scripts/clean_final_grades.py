#!/usr/bin/env python3
"""Clean final exam _All_Students.csv files.

- Normalize Class: strip ".FTU" suffix, keep only K6%
- Normalize Full Name: remove leading "K6% " or "K6%.FTU " prefix
- Remove rows with Username == "admin"
- Add Exam_Grade = Theory*0.2 + Coding*0.8
- Add Exam_Contribution = Exam_Grade * 0.5  (exam is 50% of final grade)
- Add First_Name (last token of Full Name, Vietnamese convention)
- Sort rows by First_Name (accent-insensitive, case-insensitive)
"""
from __future__ import annotations

import csv
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "final_exams"
TARGETS = [
    (ROOT / "TIN313_CSDL_Grades" / "_All_Students.csv", "Final_SQL"),
    (ROOT / "TIN314_Python_Grades" / "_All_Students.csv", "Final_CodingA"),
]

CLASS_RE = re.compile(r"^(K6\d)(?:\.FTU)?$", re.IGNORECASE)
NAME_PREFIX_RE = re.compile(r"^K6\d(?:\.FTU)?\s+", re.IGNORECASE)


def strip_accents(text: str) -> str:
    # NFD decomposes; drop combining marks; also normalize Vietnamese đ/Đ
    nfd = unicodedata.normalize("NFD", text)
    no_marks = "".join(c for c in nfd if unicodedata.category(c) != "Mn")
    return no_marks.replace("đ", "d").replace("Đ", "D")


def to_float(value: str) -> float:
    value = (value or "").strip()
    if not value:
        return 0.0
    try:
        return float(value)
    except ValueError:
        return 0.0


def clean(path: Path, coding_col: str) -> None:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    for col in ("First_Name", "Exam_Grade", "Exam_Contribution"):
        if col not in fieldnames:
            fieldnames.append(col)

    cleaned: list[dict[str, str]] = []
    dropped = 0
    for row in rows:
        if (row.get("Username") or "").strip().lower() == "admin":
            dropped += 1
            continue

        cls = (row.get("Class") or "").strip()
        m = CLASS_RE.match(cls)
        if m:
            row["Class"] = m.group(1).upper()

        full_name = (row.get("Full Name") or "").strip()
        full_name = NAME_PREFIX_RE.sub("", full_name).strip()
        row["Full Name"] = full_name
        tokens = full_name.split()
        row["First_Name"] = tokens[-1] if tokens else ""

        theory = to_float(row.get("Final_Theory", ""))
        coding = to_float(row.get(coding_col, ""))
        exam_grade = round(theory * 0.2 + coding * 0.8, 2)
        row["Exam_Grade"] = f"{exam_grade:.2f}"
        row["Exam_Contribution"] = f"{round(exam_grade * 0.5, 2):.2f}"

        cleaned.append(row)

    cleaned.sort(key=lambda r: strip_accents(r.get("First_Name", "")).lower())

    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, quoting=csv.QUOTE_MINIMAL)
        writer.writeheader()
        writer.writerows(cleaned)

    print(f"{path.relative_to(ROOT.parent)}: kept {len(cleaned)} rows, dropped {dropped} admin row(s)")


def main() -> None:
    for path, coding_col in TARGETS:
        if not path.exists():
            print(f"skip (missing): {path}")
            continue
        clean(path, coding_col)


if __name__ == "__main__":
    main()
