import io
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional
from fpdf import FPDF
from fpdf.enums import MethodReturnValue, XPos, YPos
from sqlalchemy.orm import Session

from ..config import settings
from ..models import Course, Room, ScheduleBlock, ScheduleRun, StudentGroup, SystemSetting, Teacher
from .feasibility import get_or_create_settings


CATEGORY_PDF_COLORS = {
    "สมรรถนะแกนกลาง": (239, 246, 255),
    "สมรรถนะวิชาชีพพื้นฐาน": (240, 253, 244),
    "สมรรถนะวิชาชีพเฉพาะ": (254, 243, 199),
    "กิจกรรมเสริมหลักสูตร": (243, 232, 255),
}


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
                # Fallback if uharfbuzz shaping engine is unavailable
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

    # Header
    pdf.set_font(fn, "B", 14)
    pdf.set_xy(10, 8)
    pdf.cell(277, 7, title, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font(fn, "", 10)
    pdf.set_xy(10, 15)
    pdf.cell(277, 5, subtitle, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # Grid geometry (A4 Landscape: 297 x 210 mm)
    left_x = 10.0
    top_y = 23.0
    day_col_w = 24.0
    hours = list(range(start_hour, end_hour))
    num_cols = len(hours)
    hour_col_w = (277.0 - day_col_w) / max(1, num_cols)
    header_h = 10.0
    row_h = (195.0 - top_y - header_h) / max(1, len(days))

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
            box_h = max(8.0, row_h - 2.4)
            candidate_sizes = [7.5, 6.8, 6.2, 5.6, 5.0] if b.duration == 1 else [8.5, 7.8, 7.0, 6.2, 5.4]

            chosen_size = candidate_sizes[-1]
            chosen_lh = chosen_size * 0.48
            chosen_lines: List[str] = []

            for fsize in candidate_sizes:
                lh = round(fsize * 0.48, 2)
                pdf.set_font(fn, "", fsize)
                lines = pdf.multi_cell(
                    box_w,
                    lh,
                    text,
                    border=0,
                    align="L",
                    dry_run=True,
                    output=MethodReturnValue.LINES,
                )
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
                pdf.set_xy(bx + 1.0, ry + 1.2 + l_idx * chosen_lh)
                pdf.cell(box_w, chosen_lh, line_txt, border=0, align="L")

    # Footer
    pdf.set_font(fn, "", 8)
    pdf.set_xy(10, 198)
    pdf.cell(277, 5, "สร้างโดยระบบจัดตารางสอนอัตโนมัติ | เอกสาร A4 แนวนอน", align="R")


def export_schedule_pdf(
    db: Session,
    run_id: int,
    view_type: str = "group",
    target_id: Optional[str] = None,
) -> bytes:
    """
    Generate A4 Landscape PDF with embedded Thai fonts.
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
            _draw_grid_page(
                pdf,
                f"ตารางเรียนกลุ่ม {gid} — {g.major} ปวช.{g.vocational_year} (กลุ่ม {g.group_no})",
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
