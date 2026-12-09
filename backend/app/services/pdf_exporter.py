import io
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional
from fpdf import FPDF
from fpdf.enums import XPos, YPos
from sqlalchemy.orm import Session

try:
    from pythainlp.tokenize import word_tokenize
except Exception:
    word_tokenize = None

from ..config import settings
from ..models import Course, Room, ScheduleBlock, ScheduleRun, StudentGroup, SystemSetting, Teacher
from .feasibility import get_or_create_settings


CATEGORY_PDF_COLORS = {
    "สมรรถนะแกนกลาง": (239, 246, 255),
    "สมรรถนะวิชาชีพพื้นฐาน": (240, 253, 244),
    "สมรรถนะวิชาชีพเฉพาะ": (254, 243, 199),
    "กิจกรรมเสริมหลักสูตร": (243, 232, 255),
}

THAI_LEADING_VOWELS = set("เแโใไ")
THAI_COMBINING_OR_FOLLOW = set("ัิีึืุู็่้๊๋์ำะาๆฯ")


def _tokenize_thai_safe(text: str) -> List[str]:
    """Tokenize text at Thai word boundaries while never splitting leading vowels or combining marks."""
    if word_tokenize is not None:
        raw_tokens = word_tokenize(text, engine="newmm", keep_whitespace=True)
    else:
        raw_tokens = text.split(" ")

    merged: List[str] = []
    for tok in raw_tokens:
        if not tok:
            continue
        if merged:
            prev = merged[-1]
            # Never break after a Thai leading vowel (เ แ โ ใ ไ) or before a combining mark/trailing vowel
            if prev[-1] in THAI_LEADING_VOWELS or tok[0] in THAI_COMBINING_OR_FOLLOW:
                merged[-1] = prev + tok
                continue
            # Keep '(' attached to short prefixes like 'ห้อง:' or keep ')' attached to previous word
            if tok in (")", ",", "."):
                merged[-1] = prev + tok
                continue
        merged.append(tok)
    return merged


def _wrap_text_thai(pdf: FPDF, text: str, max_w: float) -> List[str]:
    """Wrap multi-line text onto lines <= max_w using Thai word boundaries."""
    all_lines: List[str] = []
    for paragraph in text.split("\n"):
        if not paragraph:
            all_lines.append("")
            continue
        tokens = _tokenize_thai_safe(paragraph)
        current = ""
        for tok in tokens:
            candidate = current + tok
            if not current:
                current = tok
            elif pdf.get_string_width(candidate) <= max_w:
                current = candidate
            else:
                all_lines.append(current.rstrip())
                current = tok.lstrip()
        if current:
            all_lines.append(current.rstrip())
    return all_lines


def _find_thai_font_paths() -> Dict[str, Optional[Path]]:
    """Locate bundled Thai TTF fonts in backend/fonts/ or OS fallback fonts."""
    fonts_dir = settings.FONTS_DIR
    candidates_reg = [
        fonts_dir / "NotoSansThai-Regular.ttf",
        fonts_dir / "Sarabun-Regular.ttf",
        Path("C:/Windows/Fonts/tahoma.ttf"),
        Path("C:/Windows/Fonts/leelawui.ttf"),
        Path("/usr/share/fonts/truetype/noto/NotoSansThai-Regular.ttf"),
        Path("/usr/share/fonts/truetype/tlwg/Garuda.ttf"),
    ]
    candidates_bold = [
        fonts_dir / "NotoSansThai-Bold.ttf",
        fonts_dir / "Sarabun-Bold.ttf",
        Path("C:/Windows/Fonts/tahomabd.ttf"),
        Path("C:/Windows/Fonts/leelauib.ttf"),
        Path("/usr/share/fonts/truetype/noto/NotoSansThai-Bold.ttf"),
        Path("/usr/share/fonts/truetype/tlwg/Garuda-Bold.ttf"),
    ]
    reg = next((p for p in candidates_reg if p.exists()), None)
    bold = next((p for p in candidates_bold if p.exists()), reg)
    return {"regular": reg, "bold": bold}


class TimetablePDF(FPDF):
    def __init__(self):
        super().__init__(orientation="L", unit="mm", format="A4")
        self.set_auto_page_break(auto=False)
        fonts = _find_thai_font_paths()
        self.has_thai = fonts["regular"] is not None
        if self.has_thai:
            self.add_font("ThaiFont", "", str(fonts["regular"]))
            if fonts["bold"]:
                self.add_font("ThaiFont", "B", str(fonts["bold"]))
            try:
                self.set_text_shaping(use_shaping_engine=True)
            except Exception:
                pass
            self.font_family_name = "ThaiFont"
        else:
            self.font_family_name = "Helvetica"


def _draw_grid_page(
    pdf: TimetablePDF,
    title: str,
    subtitle: str,
    blocks: List[ScheduleBlock],
    days: List[str],
    start_hour: int,
    end_hour: int,
    lunch_start: int,
    lunch_end: int,
    courses: Dict[str, Course],
    teachers: Dict[str, Teacher],
    rooms: Dict[str, Room],
    view_type: str,
):
    pdf.add_page()
    fn = pdf.font_family_name

    # Grid geometry (A4 Landscape: 297 x 210 mm, wider usable area 285 mm)
    left_x = 6.0
    total_w = 285.0
    top_y = 22.0
    day_col_w = 19.0
    hours = list(range(start_hour, end_hour))
    num_cols = len(hours)
    hour_col_w = (total_w - day_col_w) / max(1, num_cols)
    header_h = 10.0
    row_h = (197.0 - top_y - header_h) / max(1, len(days))

    # Header
    pdf.set_font(fn, "B", 14)
    pdf.set_xy(left_x, 7)
    pdf.cell(total_w, 7, title, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font(fn, "", 10)
    pdf.set_xy(left_x, 14)
    pdf.cell(total_w, 5, subtitle, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # Draw table header (Hours)
    pdf.set_fill_color(20, 20, 20)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font(fn, "B", 9)
    pdf.set_xy(left_x, top_y)
    pdf.cell(day_col_w, header_h, "วัน / เวลา", border=1, align="C", fill=True)

    for idx, h in enumerate(hours):
        cx = left_x + day_col_w + idx * hour_col_w
        pdf.set_xy(cx, top_y)
        is_lunch = lunch_start <= h < lunch_end
        if is_lunch:
            pdf.set_fill_color(80, 80, 80)
            label = f"{h:02d}:00\n(พัก)"
        else:
            pdf.set_fill_color(20, 20, 20)
            label = f"{h:02d}:00-{h+1:02d}:00"
        pdf.multi_cell(hour_col_w, header_h / 2 if is_lunch else header_h, label, border=1, align="C", fill=True)

    # Group blocks by day
    blocks_by_day: Dict[int, List[ScheduleBlock]] = defaultdict(list)
    for b in blocks:
        blocks_by_day[b.day_index].append(b)

    pdf.set_text_color(15, 15, 15)
    for d_idx, d_name in enumerate(days):
        ry = top_y + header_h + d_idx * row_h

        # Day label cell
        pdf.set_fill_color(245, 245, 245)
        pdf.set_font(fn, "B", 10)
        pdf.set_xy(left_x, ry)
        pdf.cell(day_col_w, row_h, d_name, border=1, align="C", fill=True)

        # Draw background empty cells & lunch column
        for idx, h in enumerate(hours):
            cx = left_x + day_col_w + idx * hour_col_w
            if lunch_start <= h < lunch_end:
                pdf.set_fill_color(230, 230, 230)
                pdf.rect(cx, ry, hour_col_w, row_h, style="DF")
            else:
                pdf.set_fill_color(255, 255, 255)
                pdf.rect(cx, ry, hour_col_w, row_h, style="DF")

        # Draw scheduled blocks on top
        for b in blocks_by_day.get(d_idx, []):
            if b.start_hour < start_hour or b.start_hour + b.duration > end_hour:
                continue
            bx = left_x + day_col_w + (b.start_hour - start_hour) * hour_col_w
            bw = b.duration * hour_col_w

            rgb = CATEGORY_PDF_COLORS.get(b.category, (245, 245, 245))
            pdf.set_fill_color(*rgb)
            pdf.rect(bx, ry, bw, row_h, style="DF")

            c = courses.get(b.course_key)
            t = teachers.get(b.teacher_id)
            r = rooms.get(b.room_id)
            c_title = f"{c.plan_course_code} {c.course_name}" if c else b.course_key
            t_name = t.full_name if t else b.teacher_id
            r_name = f"{r.room_id} ({r.building})" if r else b.room_id

            if view_type == "group":
                text = f"{c_title}\nครู: {t_name}\nห้อง: {r_name}"
            elif view_type == "teacher":
                text = f"{c_title}\nกลุ่ม: {b.group_id}\nห้อง: {r_name}"
            else:
                text = f"{c_title}\nกลุ่ม: {b.group_id}\nครู: {t_name}"

            box_w = max(8.0, bw - 2.0)
            box_h = max(8.0, row_h - 2.2)
            candidate_sizes = [7.5, 6.8, 6.2, 5.6, 5.0] if b.duration == 1 else [8.5, 7.8, 7.2, 6.5, 5.8]

            chosen_size = candidate_sizes[-1]
            chosen_lh = chosen_size * 0.46
            chosen_lines: List[str] = []

            for fsize in candidate_sizes:
                lh = round(fsize * 0.46, 2)
                pdf.set_font(fn, "", fsize)
                lines = _wrap_text_thai(pdf, text, box_w)
                if len(lines) * lh <= box_h:
                    chosen_size = fsize
                    chosen_lh = lh
                    chosen_lines = lines
                    break
                chosen_lines = lines

            max_lines = max(1, int(box_h // chosen_lh))
            if len(chosen_lines) > max_lines:
                chosen_lines = chosen_lines[:max_lines]
                if len(chosen_lines[-1]) > 1:
                    chosen_lines[-1] = chosen_lines[-1][:-1] + "…"

            pdf.set_font(fn, "", chosen_size)
            for l_idx, line_txt in enumerate(chosen_lines):
                pdf.set_xy(bx + 1.0, ry + 1.1 + l_idx * chosen_lh)
                pdf.cell(box_w, chosen_lh, line_txt, border=0, align="L")

    # Footer
    pdf.set_font(fn, "", 8)
    pdf.set_xy(left_x, 199)
    pdf.cell(total_w, 5, "สร้างโดยระบบจัดตารางสอนอัตโนมัติ | เอกสาร A4 แนวนอน", align="R")


def export_schedule_pdf(
    db: Session,
    run_id: int,
    view_type: str = "group",
    target_id: Optional[str] = None,
) -> bytes:
    """
    Generate A4 Landscape PDF with embedded Thai fonts and Thai word-boundary wrapping.
    view_type: 'group' | 'teacher' | 'room' | 'all'
    """
    run = db.query(ScheduleRun).filter(ScheduleRun.id == run_id).first()
    setting: SystemSetting = get_or_create_settings(db)
    days = setting.days or ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์"]

    courses = {c.course_key: c for c in db.query(Course).all()}
    teachers = {t.teacher_id: t for t in db.query(Teacher).all()}
    rooms = {r.room_id: r for r in db.query(Room).all()}
    groups = {g.group_id: g for g in db.query(StudentGroup).all()}
    all_blocks = db.query(ScheduleBlock).filter(ScheduleBlock.run_id == run_id).all()

    pdf = TimetablePDF()
    term_info = f"ภาคเรียนที่ {run.semester}/{run.academic_year}" if run else ""

    def render_groups(only_id: Optional[str] = None):
        by_g: Dict[str, List[ScheduleBlock]] = defaultdict(list)
        for b in all_blocks:
            by_g[b.group_id].append(b)
        for gid in sorted(groups.keys()):
            if only_id and gid != only_id:
                continue
            g = groups[gid]
            level_lbl = g.vocational_year if ("ปวช" in g.vocational_year or "ปวส" in g.vocational_year) else f"ปวช.{g.vocational_year}"
            _draw_grid_page(
                pdf,
                f"ตารางเรียนกลุ่ม {gid} — {g.major} {level_lbl} (กลุ่ม {g.group_no})",
                f"{term_info} | จำนวนผู้เรียน {g.student_count} คน | แผน: {g.plan_sheet}",
                by_g.get(gid, []),
                days,
                setting.start_hour,
                setting.end_hour,
                setting.lunch_start_hour,
                setting.lunch_end_hour,
                courses,
                teachers,
                rooms,
                "group",
            )

    def render_teachers(only_id: Optional[str] = None):
        by_t: Dict[str, List[ScheduleBlock]] = defaultdict(list)
        for b in all_blocks:
            by_t[b.teacher_id].append(b)
        for tid in sorted(teachers.keys()):
            if only_id and tid != only_id:
                continue
            t = teachers[tid]
            blks = by_t.get(tid, [])
            if not blks and not only_id:
                continue
            _draw_grid_page(
                pdf,
                f"ตารางสอนครู: {t.full_name} ({tid})",
                f"{term_info} | แผนกวิชา: {t.department} | ชั่วโมงสอนสูงสุด {t.max_weekly_hours} ชม./สัปดาห์",
                blks,
                days,
                setting.start_hour,
                setting.end_hour,
                setting.lunch_start_hour,
                setting.lunch_end_hour,
                courses,
                teachers,
                rooms,
                "teacher",
            )

    def render_rooms(only_id: Optional[str] = None):
        by_r: Dict[str, List[ScheduleBlock]] = defaultdict(list)
        for b in all_blocks:
            by_r[b.room_id].append(b)
        for rid in sorted(rooms.keys()):
            if only_id and rid != only_id:
                continue
            r = rooms[rid]
            blks = by_r.get(rid, [])
            if not blks and not only_id:
                continue
            _draw_grid_page(
                pdf,
                f"ตารางการใช้ห้อง: {r.room_name} ({rid})",
                f"{term_info} | อาคาร/พื้นที่: {r.building} | ประเภท: {r.room_type} | ความจุ: {r.capacity} คน",
                blks,
                days,
                setting.start_hour,
                setting.end_hour,
                setting.lunch_start_hour,
                setting.lunch_end_hour,
                courses,
                teachers,
                rooms,
                "room",
            )

    if view_type == "group":
        render_groups(target_id)
    elif view_type == "teacher":
        render_teachers(target_id)
    elif view_type == "room":
        render_rooms(target_id)
    else:
        render_groups()
        render_teachers()
        render_rooms()

    if pdf.page == 0:
        pdf.add_page()
        pdf.set_font(pdf.font_family_name, "", 12)
        pdf.cell(0, 10, "ไม่พบข้อมูลตารางสอนสำหรับเงื่อนไขที่เลือก")

    out = bytes(pdf.output())
    return out
