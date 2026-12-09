import io
import zipfile
from typing import Dict
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy.orm import Session

from ..models import (
    Course,
    CourseRoom,
    Room,
    ScheduleBlock,
    ScheduleRun,
    StudentGroup,
    StudyPlan,
    SystemSetting,
    Teacher,
    TeacherCourse,
    TeacherUnavailable,
)
from .csv_importer import CSV_SPECS, TEACHER_NAME_COL


def generate_template_csv(file_key: str) -> bytes:
    """Return an empty CSV template with exact headers encoded as utf-8-sig."""
    spec = CSV_SPECS[file_key]
    df = pd.DataFrame(columns=spec["columns"])
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    return buf.getvalue().encode("utf-8-sig")


def generate_all_templates_zip() -> bytes:
    """Bundle all 7+2 CSV templates into a single ZIP archive."""
    mem = io.BytesIO()
    with zipfile.ZipFile(mem, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for key, spec in CSV_SPECS.items():
            zf.writestr(spec["filename"], generate_template_csv(key))
    mem.seek(0)
    return mem.read()


def export_db_table_csv(db: Session, file_key: str) -> bytes:
    """Export current DB records for a specific table back to CSV (utf-8-sig)."""
    rows = []
    cols = CSV_SPECS[file_key]["columns"]

    if file_key == "teachers":
        for t in db.query(Teacher).order_by(Teacher.teacher_id).all():
            rows.append(
                {
                    "รหัสครู": t.teacher_id,
                    TEACHER_NAME_COL: t.full_name,
                    "แผนกวิชา": t.department,
                    "กลุ่มวิชาหลัก / วิชาเฉพาะ": t.main_group,
                    "จำนวนวิชาที่สอนได้": t.teachable_count,
                }
            )
    elif file_key == "teacher_courses":
        for tc in db.query(TeacherCourse).order_by(TeacherCourse.id).all():
            rows.append(
                {
                    "รหัสครู": tc.teacher_id,
                    TEACHER_NAME_COL: tc.teacher_name,
                    "แผนกวิชา": tc.department,
                    "คีย์รายวิชา": tc.course_key,
                    "รหัสวิชาตามแผน": tc.plan_course_code,
                    "รายวิชา": tc.course_name,
                    "แผนที่สอนได้": ", ".join(tc.eligible_plans or []),
                    "รหัสวิชาเดิมในไฟล์ต้นทาง": tc.legacy_code,
                }
            )
    elif file_key == "courses":
        for c in db.query(Course).order_by(Course.course_key).all():
            rows.append(
                {
                    "คีย์รายวิชา": c.course_key,
                    "รหัสวิชาตามแผน": c.plan_course_code,
                    "รายวิชา": c.course_name,
                    "หมวดวิชา": c.category,
                    "ทฤษฎี (ชม./สัปดาห์)": c.theory_hours,
                    "ปฏิบัติ (ชม./สัปดาห์)": c.practice_hours,
                    "หน่วยกิต": c.credits,
                    "แผ่นงานต้นทาง": ", ".join(c.source_sheets or []),
                    "รหัสวิชาเดิมในไฟล์ต้นทาง": c.legacy_code,
                }
            )
    elif file_key == "study_plans":
        for p in db.query(StudyPlan).order_by(StudyPlan.id).all():
            rows.append(
                {
                    "แผ่นงานแผนการเรียน": p.plan_sheet,
                    "สาขาวิชา": p.major,
                    "ชั้นปี ปวช.": p.vocational_year,
                    "ภาคเรียน": p.semester,
                    "ปีการศึกษา": p.academic_year,
                    "คีย์รายวิชา": p.course_key,
                    "รหัสวิชาตามแผน": p.plan_course_code,
                    "รายวิชา": p.course_name,
                    "หมวดวิชา": p.category,
                    "ทฤษฎี (ชม./สัปดาห์)": p.theory_hours,
                    "ปฏิบัติ (ชม./สัปดาห์)": p.practice_hours,
                    "หน่วยกิต": p.credits,
                }
            )
    elif file_key == "student_groups":
        for g in db.query(StudentGroup).order_by(StudentGroup.group_id).all():
            rows.append(
                {
                    "รหัสกลุ่มเรียน": g.group_id,
                    "สาขาวิชา": g.major,
                    "ชั้นปี ปวช.": g.vocational_year,
                    "กลุ่มที่": g.group_no,
                    "จำนวนผู้เรียน (คน)": g.student_count,
                    "แผ่นงานแผนการเรียน": g.plan_sheet,
                    "รหัสพื้นที่กิจกรรม": g.activity_room_id,
                }
            )
    elif file_key == "rooms":
        for r in db.query(Room).order_by(Room.room_id).all():
            rows.append(
                {
                    "รหัสห้อง": r.room_id,
                    "ชื่อห้องหรือพื้นที่": r.room_name,
                    "แผนกผู้ดูแล": r.caretaker_dept,
                    "อาคารหรือพื้นที่": r.building,
                    "ประเภทห้อง": r.room_type,
                    "ความจุ (คน)": r.capacity,
                    "อุปกรณ์และลักษณะห้อง": r.equipment,
                }
            )
    elif file_key == "course_rooms":
        for cr in db.query(CourseRoom).order_by(CourseRoom.id).all():
            rows.append(
                {
                    "คีย์รายวิชา": cr.course_key,
                    "รหัสวิชาตามแผน": cr.plan_course_code,
                    "รายวิชา": cr.course_name,
                    "รหัสห้อง": cr.room_id,
                    "ชื่อห้องหรือพื้นที่": cr.room_name,
                    "รหัสวิชาเดิมในไฟล์ต้นทาง": cr.legacy_code,
                }
            )
    elif file_key == "teacher_settings":
        for t in db.query(Teacher).order_by(Teacher.teacher_id).all():
            rows.append({"รหัสครู": t.teacher_id, "ชั่วโมงสอนสูงสุดต่อสัปดาห์": t.max_weekly_hours})
    elif file_key == "teacher_unavailable":
        for u in db.query(TeacherUnavailable).order_by(TeacherUnavailable.id).all():
            rows.append(
                {
                    "รหัสครู": u.teacher_id,
                    "วัน": u.day_of_week,
                    "เวลาเริ่ม": u.start_time,
                    "เวลาสิ้นสุด": u.end_time,
                }
            )

    df = pd.DataFrame(rows, columns=cols)
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    return buf.getvalue().encode("utf-8-sig")


def export_all_db_zip(db: Session) -> bytes:
    mem = io.BytesIO()
    with zipfile.ZipFile(mem, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for key, spec in CSV_SPECS.items():
            zf.writestr(spec["filename"], export_db_table_csv(db, key))
    mem.seek(0)
    return mem.read()


def export_schedule_csv(db: Session, run_id: int) -> bytes:
    blocks = (
        db.query(ScheduleBlock)
        .filter(ScheduleBlock.run_id == run_id)
        .order_by(ScheduleBlock.group_id, ScheduleBlock.day_index, ScheduleBlock.start_hour)
        .all()
    )
    setting = db.query(SystemSetting).first()
    days = setting.days if setting else ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์"]

    teachers: Dict[str, Teacher] = {t.teacher_id: t for t in db.query(Teacher).all()}
    courses: Dict[str, Course] = {c.course_key: c for c in db.query(Course).all()}
    rooms: Dict[str, Room] = {r.room_id: r for r in db.query(Room).all()}

    rows = []
    for b in blocks:
        c = courses.get(b.course_key)
        t = teachers.get(b.teacher_id)
        r = rooms.get(b.room_id)
        day_name = days[b.day_index] if 0 <= b.day_index < len(days) else str(b.day_index)
        rows.append(
            {
                "รหัสกลุ่มเรียน": b.group_id,
                "วัน": day_name,
                "เวลาเริ่ม": f"{b.start_hour:02d}:00",
                "เวลาสิ้นสุด": f"{b.start_hour + b.duration:02d}:00",
                "จำนวนชั่วโมง": b.duration,
                "ประเภทบล็อก": b.block_type,
                "คีย์รายวิชา": b.course_key,
                "รหัสวิชาตามแผน": c.plan_course_code if c else "",
                "รายวิชา": c.course_name if c else "",
                "หมวดวิชา": b.category,
                "รหัสครู": b.teacher_id,
                TEACHER_NAME_COL: t.full_name if t else "",
                "รหัสห้อง": b.room_id,
                "ชื่อห้องหรือพื้นที่": r.room_name if r else "",
                "อาคารหรือพื้นที่": r.building if r else "",
            }
        )

    df = pd.DataFrame(rows)
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    return buf.getvalue().encode("utf-8-sig")


def export_schedule_excel(db: Session, run_id: int) -> bytes:
    run = db.query(ScheduleRun).filter(ScheduleRun.id == run_id).first()
    blocks = (
        db.query(ScheduleBlock)
        .filter(ScheduleBlock.run_id == run_id)
        .order_by(ScheduleBlock.group_id, ScheduleBlock.day_index, ScheduleBlock.start_hour)
        .all()
    )
    setting = db.query(SystemSetting).first()
    days = setting.days if setting else ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์"]

    teachers = {t.teacher_id: t for t in db.query(Teacher).all()}
    courses = {c.course_key: c for c in db.query(Course).all()}
    rooms = {r.room_id: r for r in db.query(Room).all()}

    wb = Workbook()
    ws = wb.active
    ws.title = "ตารางสอนรวม"

    headers = [
        "รหัสกลุ่มเรียน",
        "วัน",
        "เวลาเริ่ม",
        "เวลาสิ้นสุด",
        "ชั่วโมง",
        "ประเภท",
        "รหัสวิชา",
        "ชื่อรายวิชา",
        "หมวดวิชา",
        "ครูผู้สอน",
        "ห้องเรียน",
        "อาคาร",
    ]
    ws.append(headers)

    header_fill = PatternFill(start_color="111111", end_color="111111", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for b in blocks:
        c = courses.get(b.course_key)
        t = teachers.get(b.teacher_id)
        r = rooms.get(b.room_id)
        day_name = days[b.day_index] if 0 <= b.day_index < len(days) else str(b.day_index)
        ws.append(
            [
                b.group_id,
                day_name,
                f"{b.start_hour:02d}:00",
                f"{b.start_hour + b.duration:02d}:00",
                b.duration,
                b.block_type,
                c.plan_course_code if c else b.course_key,
                c.course_name if c else "",
                b.category,
                t.full_name if t else b.teacher_id,
                r.room_name if r else b.room_id,
                r.building if r else "",
            ]
        )

    for col in ws.columns:
        max_len = max(len(str(cell.value or "")) for cell in col)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 40)

    out = io.BytesIO()
    wb.save(out)
    out.seek(0)
    return out.read()
