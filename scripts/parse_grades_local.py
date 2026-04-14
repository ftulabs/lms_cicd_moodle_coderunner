#!/usr/bin/env python3
"""
Parse grades from exported quiz attempt .txt files and produce:
  - Per-class CSV
  - All-students CSV
  - Per-student grades.csv inside each student folder
"""
import csv, os, re, sys
from pathlib import Path
from collections import defaultdict

WORK = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("./moodle-coderunner/final_exams/work")
OUT  = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("./moodle-coderunner/final_exams")

# Quiz metadata: raw sumgrades (denominator) and target grade (scale)
# From the API data captured earlier
COURSES = {
    "TIN313_CSDL": {
        "quizzes": {
            "TIN313_CSDL_Final_Theory": {"raw_max": 15, "scale": 10},
            "TIN313_CSDL_Final_SQL":    {"raw_max": 95, "scale": 10},
        },
    },
    "TIN314_Python": {
        "quizzes": {
            "TIN314_Python_Final_Theory":  {"raw_max": 10, "scale": 10},
            "TIN314_Python_Final_CodingA": {"raw_max": 5,  "scale": 10},
        },
    },
}

BOM = "\ufeff"

def parse_attempt(filepath):
    """Parse a single attempt .txt file."""
    info = {}
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if line.startswith("Student: "):
                info["fullname"] = line[9:]
            elif line.startswith("Username: "):
                info["username"] = line[10:]
            elif line.startswith("User ID: "):
                info["userid"] = line[9:]
            elif line.startswith("Sum grades: "):
                info["sumgrades"] = float(line[12:])
            elif line.startswith("Started: "):
                info["started"] = line[9:]
            elif line.startswith("Finished: "):
                info["finished"] = line[10:]
            elif line.startswith("="*10):
                break
    return info

def extract_class(fullname):
    m = re.match(r"(K\d+(?:\.FTU)?)\b", fullname, re.I)
    return m.group(1).upper() if m else "Other"

def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        f.write(BOM)
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)

for course_name, cinfo in COURSES.items():
    course_dir = WORK / course_name
    if not course_dir.is_dir():
        print(f"SKIP {course_name}: directory not found")
        continue

    quiz_labels = list(cinfo["quizzes"].keys())
    # Friendly short labels for CSV headers
    short_labels = [q.split("_")[-1] if "_" in q else q for q in quiz_labels]
    # e.g. ["Final_Theory", "Final_SQL"]
    short_labels = [re.sub(r"^.*?Final_?", "Final_", q) for q in quiz_labels]

    # {userid: {fullname, username, class, folder, grades: {quiz_label: scaled}}}
    students = {}

    for student_folder in sorted(course_dir.iterdir()):
        if not student_folder.is_dir():
            continue

        for txt_file in student_folder.glob("*.txt"):
            # Determine which quiz from filename
            # e.g. "TIN313_CSDL_Final_SQL_attempt1.txt"
            fname = txt_file.stem  # without .txt
            quiz_key = None
            for ql in quiz_labels:
                if fname.startswith(ql):
                    quiz_key = ql
                    break
            if not quiz_key:
                continue

            info = parse_attempt(txt_file)
            if not info.get("userid"):
                continue

            uid = info["userid"]
            if uid not in students:
                students[uid] = {
                    "userid":   uid,
                    "username": info.get("username", ""),
                    "fullname": info.get("fullname", ""),
                    "class":    extract_class(info.get("fullname", "")),
                    "folder":   student_folder.name,
                    "grades":   {},
                }

            # Scale: (raw / raw_max) * scale
            qmeta = cinfo["quizzes"][quiz_key]
            raw = info.get("sumgrades", 0)
            scaled = round((raw / qmeta["raw_max"]) * qmeta["scale"], 2) if qmeta["raw_max"] > 0 else 0

            # Keep best attempt
            prev = students[uid]["grades"].get(quiz_key, -1)
            if scaled > prev:
                students[uid]["grades"][quiz_key] = scaled

    if not students:
        print(f"SKIP {course_name}: no students found")
        continue

    # ── Per-student grades.csv ──
    for s in students.values():
        sdir = course_dir / s["folder"]
        sdir.mkdir(parents=True, exist_ok=True)
        write_csv(
            sdir / "grades.csv",
            ["Quiz", "Grade (out of 10)"],
            [[ql, s["grades"].get(ql, "N/A")] for ql in quiz_labels],
        )

    # ── Group by class ──
    classes = defaultdict(list)
    for s in students.values():
        classes[s["class"]].append(s)

    grade_dir = OUT / (course_name + "_grades")
    grade_dir.mkdir(parents=True, exist_ok=True)

    header = ["User ID", "Username", "Full Name"] + short_labels
    for cls in sorted(classes.keys()):
        cls_students = sorted(classes[cls], key=lambda x: x["fullname"])
        rows = []
        for s in cls_students:
            row = [s["userid"], s["username"], s["fullname"]]
            for ql in quiz_labels:
                row.append(s["grades"].get(ql, ""))
            rows.append(row)
        write_csv(grade_dir / f"{cls}.csv", header, rows)
        print(f"{course_name}/{cls}.csv: {len(cls_students)} students")

    # ── All students CSV ──
    all_header = ["User ID", "Username", "Class", "Full Name"] + short_labels
    all_students = sorted(students.values(), key=lambda x: (x["class"], x["fullname"]))
    rows = []
    for s in all_students:
        row = [s["userid"], s["username"], s["class"], s["fullname"]]
        for ql in quiz_labels:
            row.append(s["grades"].get(ql, ""))
        rows.append(row)
    write_csv(grade_dir / "_All_Students.csv", all_header, rows)
    print(f"{course_name}/_All_Students.csv: {len(all_students)} students")
    print()

print("Done.")
