#!/usr/bin/env python3
"""Renderers for local_moopsext (run on the Moodle VM by docx_renderer.php).

    render.py exam <out.docx>        JSON paper on stdin  -> FTU exam paper + answer key (.docx)
    render.py gradesheet <out.xlsx>  JSON sheet on stdin  -> Phòng QLĐT "Bảng điểm tổng hợp" layout (.xlsx)

The exam layout copies "TIN313(2526-2)GD1.01 - Đề thi + Đáp án.docx": the template next to this
file keeps its header table, approval blocks and answer grid (no questions).
"""

import copy
import json
import os
import re
import sys
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "exam_template.docx")
CODE_FONT = "Courier New"
HR = "--------------------------------------Hết--------------------------------------"


# --------------------------------------------------------------------------- helpers


def num_vi(x: float) -> str:
    """0.4 -> '0,4'; 2.0 -> '2'; 0.25 -> '0,25'."""
    s = f"{x:.2f}".rstrip("0").rstrip(".")
    return s.replace(".", ",")


class Blocks(HTMLParser):
    """HTML -> list of blocks: ('p', [(text, bold, italic)]) | ('code', text)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks, self.runs = [], []
        self.bold = self.italic = 0
        self.pre = 0
        self.pretext = []
        self.lists = []

    def _flush(self):
        text = "".join(r[0] for r in self.runs).strip()
        if text:
            self.blocks.append(("p", self.runs))
        self.runs = []

    def handle_starttag(self, tag, attrs):
        if tag in ("b", "strong"):
            self.bold += 1
        elif tag in ("i", "em"):
            self.italic += 1
        elif tag == "pre":
            self._flush()
            self.pre += 1
        elif tag in ("p", "div", "h1", "h2", "h3", "h4", "tr", "table"):
            if not self.pre:
                self._flush()
        elif tag == "br":
            if self.pre:
                self.pretext.append("\n")
            else:
                self._flush()
        elif tag in ("ul", "ol"):
            self._flush()
            self.lists.append([tag, 0])
        elif tag == "li":
            self._flush()
            if self.lists:
                self.lists[-1][1] += 1
                kind, n = self.lists[-1]
                self.runs.append(("   " * (len(self.lists) - 1) + (f"{n}. " if kind == "ol" else "– "), False, False))
        elif tag in ("td", "th") and self.runs:
            self.runs.append((" | ", False, False))

    def handle_endtag(self, tag):
        if tag in ("b", "strong"):
            self.bold = max(0, self.bold - 1)
        elif tag in ("i", "em"):
            self.italic = max(0, self.italic - 1)
        elif tag == "pre":
            self.pre = max(0, self.pre - 1)
            code = "".join(self.pretext).strip("\n")
            if code.strip():
                self.blocks.append(("code", code))
            self.pretext = []
        elif tag in ("p", "div", "li", "h1", "h2", "h3", "h4", "tr", "table"):
            if not self.pre:
                self._flush()
        elif tag in ("ul", "ol") and self.lists:
            self._flush()
            self.lists.pop()

    def handle_data(self, data):
        if self.pre:
            self.pretext.append(data)
        else:
            data = re.sub(r"\s+", " ", data)
            if data.strip() or self.runs:
                self.runs.append((data, bool(self.bold), bool(self.italic)))

    def result(self):
        self._flush()
        return self.blocks


def html_blocks(html: str):
    p = Blocks()
    p.feed(html or "")
    p.close()
    return p.result()


def plain(html: str) -> str:
    out = []
    for kind, val in html_blocks(html):
        out.append(val if kind == "code" else "".join(r[0] for r in val).strip())
    return " ".join(out).strip()


# --------------------------------------------------------------------------- exam docx


def render_exam(data: dict, out: str) -> None:
    import docx
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
    from docx.oxml.ns import qn
    from docx.shared import Pt

    doc = docx.Document(TEMPLATE)
    body = doc.element.body
    tpl = [copy.deepcopy(t) for t in body.iterchildren() if t.tag == qn("w:tbl")]
    sect = body.find(qn("w:sectPr"))
    for child in list(body.iterchildren()):
        if child is not sect:
            body.remove(child)

    h = data["header"]
    items = data["items"]
    theory = [i for i in items if i["qtype"] in ("multichoice", "truefalse")]
    coding = [i for i in items if i["qtype"] not in ("multichoice", "truefalse")]
    numbered = theory + coding  # Câu numbering: theory first, like the reference

    def add_table(xml):
        el = copy.deepcopy(xml)
        sect.addprevious(el)
        return docx.table.Table(el, doc)

    def para(text="", bold=None, italic=None, align=None, size=None, font=None):
        p = doc.add_paragraph()
        if text:
            r = p.add_run(text)
            r.bold, r.italic = bold, italic
            if size:
                r.font.size = Pt(size)
            if font:
                r.font.name = font
                r._element.rPr.rFonts.set(qn("w:eastAsia"), font)
        if align is not None:
            p.alignment = align
        return p

    def set_cell(cell, lines):
        """Rewrite a cell keeping each paragraph's formatting; extra lines copy the last paragraph."""
        ps = cell.paragraphs
        while len(ps) < len(lines):
            ps[-1]._p.addnext(copy.deepcopy(ps[-1]._p))
            ps = cell.paragraphs
        for p, line in zip(ps, lines + [""] * (len(ps) - len(lines))):
            runs = p.runs
            if runs:
                runs[0].text = line
                for r in runs[1:]:
                    r._element.getparent().remove(r._element)
            elif line:
                p.add_run(line).bold = True

    def header(title):
        t = add_table(tpl[0] if title.startswith("ĐỀ") else tpl[2])
        left = [h["truong"], h["khoa"], h["bomon"], "_________________________",
                f"Đề số: {h['de']}" if h["de"] else "", "", ""]
        right = [
            title,
            h["monhoc"],
            "__________________________________",
            f"Giai đoạn {h['giaidoan']}   Học kỳ {h['hocky']}  Năm học: {h['namhoc']}",
            f"Hệ:     {h['he']}           Khóa: {h['khoahoc']}",
            f"Ngày thi: {h['ngaythi']}      Ca thi : {h['cathi']}",
            f"Thời gian làm bài: {h['thoigian']} phút (không kể thời gian phát đề)",
        ]
        set_cell(t.rows[0].cells[0], left)
        set_cell(t.rows[0].cells[1], right)

    def approval(kind):
        t = add_table(tpl[1] if kind == "đề" else tpl[4])
        label = "DUYỆT ĐỀ THI" if kind == "đề" else "DUYỆT ĐÁP ÁN"
        set_cell(t.rows[0].cells[0], [""])
        set_cell(t.rows[0].cells[1], [label, h["approvertitle"], "(ký, ghi rõ họ tên)", "", "", "",
                                      h["approvername"]])

    def question_line(n, item, extra=""):
        p = doc.add_paragraph()
        p.add_run(f"Câu {n} ({num_vi(item['points'])} điểm): ").bold = True
        blocks = html_blocks(item["html"])
        rest = blocks
        if blocks and blocks[0][0] == "p":
            for text, b, i in blocks[0][1]:
                r = p.add_run(text)
                r.bold, r.italic = True, i or None
            rest = blocks[1:]
        if extra:
            p.add_run(" " + extra).italic = True
        return rest

    def emit_blocks(blocks):
        for kind, val in blocks:
            if kind == "code":
                for line in val.split("\n"):
                    para(line.replace(" ", " ") or " ", size=10.5, font=CODE_FONT)
            else:
                p = doc.add_paragraph()
                for text, b, i in val:
                    r = p.add_run(text)
                    r.bold, r.italic = b or None, i or None

    def part_title(roman, name, group):
        pts = sum(i["points"] for i in group)
        each = {round(i["points"], 2) for i in group}
        tail = f" – {len(group)} câu" + (f", mỗi câu {num_vi(each.pop())} điểm" if len(each) == 1 else "")
        para(f"PHẦN {roman}. {name} ({num_vi(pts)} điểm){tail}", bold=True, align=WD_ALIGN_PARAGRAPH.LEFT)

    def parts():
        out, roman = [], iter(["I", "II", "III"])
        if theory:
            out.append((next(roman), "TRẮC NGHIỆM", theory))
        if coding:
            out.append((next(roman), "TỰ LUẬN", coding))
        return out

    # ---- paper
    header("ĐỀ THI KẾT THÚC HỌC PHẦN")
    para()
    if h.get("yeucau"):
        para(f"Yêu cầu chung: {h['yeucau']}", bold=True, italic=True)
    n = 0
    for roman, name, group in parts():
        part_title(roman, name, group)
        for item in group:
            n += 1
            multi = item["qtype"] == "multichoice" and not item.get("single", True)
            rest = question_line(n, item, "(Chọn tất cả các đáp án đúng)" if multi else "")
            emit_blocks(rest)
            for k, opt in enumerate(item.get("options", [])):
                para(f"{chr(65 + k)}. {plain(opt['html'])}")
    para(HR, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    counts = f"{len(theory)} câu trắc nghiệm, {len(coding)} câu tự luận" if theory and coding else ""
    para(f"Ghi chú: - Đề thi gồm có {len(numbered):02d} câu" + (f" ({counts})." if counts else "."), bold=True,
         italic=True)
    para("    - Thí sinh " + ("được" if h.get("tailieu") else "không được") + " sử dụng tài liệu.", italic=True)
    para("    - Cán bộ coi thi không giải thích gì thêm.", italic=True)
    para()
    approval("đề")

    # ---- answer key on a new page
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
    header("ĐÁP ÁN ĐỀ THI KẾT THÚC HỌC PHẦN")
    para()
    n = 0
    for roman, name, group in parts():
        part_title(roman, name, group)
        if name == "TRẮC NGHIỆM":
            letters = []
            for item in group:
                n += 1
                ok = [chr(65 + k) for k, o in enumerate(item["options"]) if o["correct"]]
                letters.append((n, ", ".join(ok)))
            for start in range(0, len(letters), 10):
                chunk = letters[start:start + 10]
                t = add_table(tpl[3])
                set_cell(t.rows[0].cells[0], ["Câu"])
                set_cell(t.rows[1].cells[0], ["Đáp án"])
                for col in range(1, 11):
                    q, a = chunk[col - 1] if col - 1 < len(chunk) else ("", "")
                    set_cell(t.rows[0].cells[col], [str(q)])
                    set_cell(t.rows[1].cells[col], [a])
                para()
        else:
            for item in group:
                n += 1
                question_line(n, item)
                ref = (item.get("reference") or "").strip("\n")
                if ref:
                    for line in ref.split("\n"):
                        para(line.replace(" ", " ") or " ", size=10.5, font=CODE_FONT)
                tests = item.get("tests", [])
                if tests:
                    para("– Chấm theo test case:" if not ref else "– Test case chấm điểm:", italic=True)
                    for t in tests:
                        call = t["code"].strip() or (f"stdin: {t['stdin'].strip()}" if t["stdin"].strip() else "")
                        mark = " (ẩn)" if t["hidden"] else ""
                        para(f"{call}  →  {t['expected'].strip()}{mark}".replace(" ", " "), size=10.5,
                             font=CODE_FONT)
                if not ref:
                    para("– Ngân hàng câu hỏi chưa lưu lời giải mẫu cho câu này.", italic=True)
    para()
    approval("đáp án")
    doc.core_properties.title = f"Đề thi + Đáp án {h['khoahoc']}"
    doc.core_properties.author = "FTU Labs"
    doc.save(out)


# --------------------------------------------------------------------------- grade sheet xlsx

DIGITS = ["Không", "Một", "Hai", "Ba", "Bốn", "Năm", "Sáu", "Bảy", "Tám", "Chín", "Mười"]
DIGITS_LOWER = [d.lower() for d in DIGITS]


def score_words(x) -> str:
    if x is None or x == "":
        return ""
    x = round(float(x) + 1e-9, 1)
    whole, dec = int(x), int(round((x - int(x)) * 10))
    return f"{DIGITS[whole]} phẩy {DIGITS_LOWER[dec]}"


VI_ORDER = "aàáảãạăằắẳẵặâầấẩẫậbcdđeèéẻẽẹêềếểễệfghiìíỉĩịjklmnoòóỏõọôồốổỗộơờớởỡợpqrstuùúủũụưừứửữựvwxyỳýỷỹỵz"
VI_RANK = {c: i for i, c in enumerate(VI_ORDER)}


def vi_key(s: str):
    return [VI_RANK.get(c, 1000 + ord(c)) for c in (s or "").lower()]


def render_gradesheet(data: dict, out: str) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, Side
    from openpyxl.utils import get_column_letter

    h = data["header"]
    rows = sorted(data["rows"], key=lambda r: (vi_key(r["ten"]), vi_key(r["hodem"])))
    wb = Workbook()
    ws = wb.active
    ws.title = "Bảng điểm"
    thin = Side(style="thin")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    bold = Font(name="Times New Roman", bold=True, size=11)
    norm = Font(name="Times New Roman", size=11)
    ital = Font(name="Times New Roman", bold=True, italic=True, size=11)
    center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    widths = [6, 13, 26, 10, 9, 9, 9, 9, 20, 16]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w

    def put(cell, value, font=norm, align=None, border=False):
        c = ws[cell]
        c.value = value
        c.font = font
        if align:
            c.alignment = align
        if border:
            c.border = box
        return c

    put("A1", "TRƯỜNG ĐẠI HỌC NGOẠI THƯƠNG", bold)
    put("A2", "Phòng Quản Lý Đào Tạo", norm)
    put("G1", "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", bold)
    put("G2", "Độc lập - Tự do - Hạnh phúc", bold)
    ws.merge_cells("A4:J4")
    put("A4", "BẢNG ĐIỂM TỔNG HỢP ĐÁNH GIÁ HỌC PHẦN", Font(name="Times New Roman", bold=True, size=14), center)
    ws.merge_cells("A5:J5")
    put("A5", f"Học kỳ {h['hocky']} - Năm học {h['namhoc']}", bold, center)
    put("B7", f"Môn thi: {h['monhoc']}", ital)
    put("B8", f"Tên nhóm thi: {h['nhomthi']}", ital)
    put("H8", f"Tổ thi: {h.get('tothi', '001')}", ital)
    put("B9", f"Ngày thi: {h.get('ngaythi', '')}", ital)
    put("F9", f"Ngày nộp điểm: {h.get('ngaynop', '')}", ital)

    w = data["weights"]
    head = [("A11:A12", "STT"), ("B11:B12", "Mã SV"), ("C11:D12", "Họ và tên"),
            ("E11:E12", f"Điểm CC\n({w['cc']} %)"), ("F11:F12", f"Điểm KTGK\n({w['gk']} %)"),
            ("G11:G12", f"Điểm thi\n({w['thi']} %)"), ("H11:I11", "Điểm học phần"), ("J11:J12", "GHI CHÚ")]
    for rng, label in head:
        ws.merge_cells(rng)
        first = rng.split(":")[0]
        put(first, label, bold, center, True)
        for row in ws[rng]:
            for c in row:
                c.border = box
    put("H12", "Bằng số", bold, center, True)
    put("I12", "Bằng chữ", bold, center, True)
    ws.row_dimensions[11].height = 30
    ws.row_dimensions[12].height = 30

    r = 13
    totals = {"cc": 0.0, "gk": 0.0, "thi": 0.0, "hp": 0.0}
    for i, s in enumerate(rows, 1):
        vals = [i, s["mssv"], s["hodem"], s["ten"], s.get("cc"), s.get("gk"), s.get("thi"), s.get("hp"),
                s.get("hpchu") or score_words(s.get("hp")), s.get("ghichu", "")]
        for col, v in enumerate(vals, 1):
            c = ws.cell(row=r, column=col, value=v if v != "" else None)
            c.font = norm
            c.border = box
            if col in (1, 2, 5, 6, 7, 8):
                c.alignment = Alignment(horizontal="center")
            if col in (5, 6, 7, 8) and isinstance(v, (int, float)):
                c.number_format = "0.0"
        for k in totals:
            if isinstance(s.get(k), (int, float)):
                totals[k] += s[k]
        r += 1
    r += 1
    put(f"B{r}", f"Tổng số sinh viên dự thi: {len(rows)}", ital)
    put(f"E{r}", f"Tổng số điểm CC: {round(totals['cc'], 1):g}", ital)
    put(f"H{r}", f"Tổng số điểm CK: {round(totals['thi'], 1):g}", ital)
    r += 1
    put(f"B{r}", f"Tổng điểm tổng kết HP: {round(totals['hp'], 1):g}", ital)
    put(f"E{r}", f"Tổng số điểm GK: {round(totals['gk'], 1):g}", ital)
    r += 2
    for col, label in (("A", "Cán bộ chấm thi 1"), ("D", "Giáo viên giảng dạy"), ("F", "Khoa/Bộ môn xác nhận"),
                       ("I", "PHÒNG QUẢN LÝ ĐÀO TẠO")):
        put(f"{col}{r}", label, bold)
    put(f"A{r + 4}", "Cán bộ chấm thi 2", bold)
    put(f"D{r + 4}", h.get("giaovien", ""), bold)
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.page_margins.left = ws.page_margins.right = 0.4
    ws.print_title_rows = "11:12"
    wb.save(out)


def main() -> None:
    if len(sys.argv) != 3 or sys.argv[1] not in ("exam", "gradesheet"):
        sys.exit("usage: render.py exam|gradesheet <out>")
    data = json.load(sys.stdin)
    (render_exam if sys.argv[1] == "exam" else render_gradesheet)(data, sys.argv[2])


if __name__ == "__main__":
    main()
