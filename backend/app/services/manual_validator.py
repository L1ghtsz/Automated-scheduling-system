from collections import defaultdict
from typing import Dict, List, Optional
from sqlalchemy.orm import Session

from ..models import (
    Course,
    CourseRoom,
    Room,
    ScheduleBlock,
    StudentGroup,
    SystemSetting,
    Teacher,
    TeacherCourse,
    TeacherUnavailable,
)
from ..schemas import ValidationIssue
from .feasibility import _is_teacher_unavailable_at, get_or_create_settings
from .plan_matching import teacher_matches_group_plan


def validate_block_move(
    db: Session,
    block_id: int,
    new_day_index: int,
    new_start_hour: int,
    new_room_id: Optional[str] = None,
    new_teacher_id: Optional[str] = None,
) -> List[ValidationIssue]:
    """
    Validate a manual Drag & Drop move of a schedule block against all Hard Constraints (1-6).
    Returns a list of ValidationIssue errors (empty if move is valid).
    """
    issues: List[ValidationIssue] = []
    block = db.query(ScheduleBlock).filter(ScheduleBlock.id == block_id).first()
    if not block:
        return [ValidationIssue(file="schedule", message="ไม่พบบล็อกตารางสอนที่ต้องการย้าย", remedy="รีเฟรชหน้าเว็บแล้วลองใหม่")]

    setting: SystemSetting = get_or_create_settings(db)
    days = setting.days or ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์"]
    target_room_id = new_room_id or block.room_id
    target_teacher_id = new_teacher_id or block.teacher_id
    end_hour = new_start_hour + block.duration

    if not (0 <= new_day_index < len(days)):
        issues.append(
            ValidationIssue(
                file="schedule",
                message=f"วันไม่ถูกต้อง (index={new_day_index})",
                remedy="เลือกวันภายในสัปดาห์ที่เปิดสอน",
            )
        )
        return issues

    day_name = days[new_day_index]

    # Hard Constraint 4: Within daily bounds & must NOT cross lunch break
    if new_start_hour < setting.start_hour or end_hour > setting.end_hour:
        issues.append(
            ValidationIssue(
                file="schedule",
                message=f"ช่วงเวลา {new_start_hour:02d}:00-{end_hour:02d}:00 อยู่นอกเวลาทำการ ({setting.start_hour:02d}:00-{setting.end_hour:02d}:00)",
                remedy="ลากไปวางในช่วงเวลาเรียนที่กำหนด",
            )
        )
    if new_start_hour < setting.lunch_end_hour and end_hour > setting.lunch_start_hour:
        issues.append(
            ValidationIssue(
                file="schedule",
                message=f"บล็อกเรียน {new_start_hour:02d}:00-{end_hour:02d}:00 คร่อมช่วงพักเที่ยง ({setting.lunch_start_hour:02d}:00-{setting.lunch_end_hour:02d}:00)",
                remedy="ย้ายบล็อกให้อยู่ก่อนพักเที่ยงหรือหลังพักเที่ยงทั้งหมด",
            )
        )

    # Hard Constraint 5: Activity course locked to Wednesday 14:00-16:00 and group's activity room
    group = db.query(StudentGroup).filter(StudentGroup.group_id == block.group_id).first()
    act_day_idx = days.index(setting.activity_day) if setting.activity_day in days else min(2, len(days) - 1)
    if block.block_type == "activity":
        if new_day_index != act_day_idx or new_start_hour != setting.activity_start_hour:
            issues.append(
                ValidationIssue(
                    file="schedule",
                    message=f"วิชากิจกรรมเสริมหลักสูตรต้องจัดเฉพาะวัน{setting.activity_day} {setting.activity_start_hour:02d}:00-{setting.activity_end_hour:02d}:00 เท่านั้น",
                    remedy=f"คงวิชากิจกรรมไว้ในวัน{setting.activity_day} {setting.activity_start_hour:02d}:00-{setting.activity_end_hour:02d}:00",
                )
            )
        if group and target_room_id != group.activity_room_id:
            issues.append(
                ValidationIssue(
                    file="schedule",
                    message=f"วิชากิจกรรมของกลุ่ม {block.group_id} ต้องใช้พื้นที่กิจกรรม '{group.activity_room_id}' เท่านั้น",
                    remedy="ใช้รหัสพื้นที่กิจกรรมประจำกลุ่ม",
                )
            )
    else:
        # Regular class cannot overlap group's Wednesday activity slot
        if new_day_index == act_day_idx and max(new_start_hour, setting.activity_start_hour) < min(end_hour, setting.activity_end_hour):
            # Check if group actually has an activity block
            has_act = (
                db.query(ScheduleBlock)
                .filter(
                    ScheduleBlock.run_id == block.run_id,
                    ScheduleBlock.group_id == block.group_id,
                    ScheduleBlock.block_type == "activity",
                )
                .first()
            )
            if has_act:
                issues.append(
                    ValidationIssue(
                        file="schedule",
                        message=f"ทับช่วงกิจกรรมเสริมหลักสูตร (วัน{setting.activity_day} {setting.activity_start_hour:02d}:00-{setting.activity_end_hour:02d}:00)",
                        remedy="เลือกคาบเรียนอื่นที่ไม่ตรงกับเวลากิจกรรมวันพุธ",
                    )
                )

    # Hard Constraint 2: Teacher eligibility & consistency for same (group, course)
    course = db.query(Course).filter(Course.course_key == block.course_key).first()
    if group and new_teacher_id and new_teacher_id != block.teacher_id:
        tcs = (
            db.query(TeacherCourse)
            .filter(TeacherCourse.teacher_id == target_teacher_id, TeacherCourse.course_key == block.course_key)
            .all()
        )
        eligible = any(
            teacher_matches_group_plan(
                tc.eligible_plans or [],
                group.plan_sheet,
                group_id=group.group_id,
                major=group.major,
                vocational_year=group.vocational_year,
            )
            for tc in tcs
        )
        if not eligible:
            issues.append(
                ValidationIssue(
                    file="teacher_courses",
                    message=f"ครู '{target_teacher_id}' ไม่มีสิทธิ์สอนวิชา '{block.course_key}' ในแผน '{group.plan_sheet}'",
                    remedy="เลือกครูที่มีรายชื่อใน teacher_courses และตรงแผนของกลุ่ม",
                )
            )

    # Hard Constraint 3: Room eligibility & capacity
    room = db.query(Room).filter(Room.room_id == target_room_id).first()
    if not room:
        issues.append(
            ValidationIssue(file="rooms", message=f"ไม่พบห้อง '{target_room_id}' ในระบบ", remedy="เลือกห้องที่มีอยู่ในระบบ")
        )
    else:
        if block.block_type != "activity":
            cr = (
                db.query(CourseRoom)
                .filter(CourseRoom.course_key == block.course_key, CourseRoom.room_id == target_room_id)
                .first()
            )
            if not cr:
                issues.append(
                    ValidationIssue(
                        file="course_rooms",
                        message=f"ห้อง '{target_room_id}' ไม่อยู่ในรายการห้องที่ใช้ได้ของวิชา '{course.course_name if course else block.course_key}'",
                        remedy="เลือกห้องที่กำหนดไว้ใน course_rooms",
                    )
                )
        if group and room.capacity < group.student_count:
            issues.append(
                ValidationIssue(
                    file="rooms",
                    message=f"ห้อง '{room.room_name}' ความจุ {room.capacity} คน น้อยกว่าจำนวนผู้เรียนกลุ่ม {group.group_id} ({group.student_count} คน)",
                    remedy="เลือกห้องที่มีความจุเพียงพอ",
                )
            )

    # Hard Constraint 1: Overlap checks against all other blocks in the same run
    other_blocks = (
        db.query(ScheduleBlock)
        .filter(
            ScheduleBlock.run_id == block.run_id,
            ScheduleBlock.id != block.id,
            ScheduleBlock.day_index == new_day_index,
        )
        .all()
    )
    for ob in other_blocks:
        ob_end = ob.start_hour + ob.duration
        if max(new_start_hour, ob.start_hour) >= min(end_hour, ob_end):
            continue  # No time overlap

        if ob.group_id == block.group_id:
            issues.append(
                ValidationIssue(
                    file="schedule",
                    message=f"คาบซ้อนทับกลุ่มเรียน: กลุ่ม '{block.group_id}' มีเรียนวิชา '{ob.course_key}' เวลา {ob.start_hour:02d}:00-{ob_end:02d}:00 วัน{day_name} แล้ว",
                    remedy="เลือกวันหรือช่วงเวลาอื่นที่กลุ่มเรียนว่าง",
                )
            )

        if ob.teacher_id == target_teacher_id:
            # Check activity merge allowance
            both_act_same_plan = False
            if block.block_type == "activity" and ob.block_type == "activity" and setting.allow_merge_activity_groups and group:
                ob_group = db.query(StudentGroup).filter(StudentGroup.group_id == ob.group_id).first()
                if ob_group and ob_group.plan_sheet == group.plan_sheet:
                    both_act_same_plan = True
            if not both_act_same_plan:
                issues.append(
                    ValidationIssue(
                        file="schedule",
                        message=f"คาบซ้อนทับครูผู้สอน: ครู '{target_teacher_id}' ติดสอนกลุ่ม '{ob.group_id}' เวลา {ob.start_hour:02d}:00-{ob_end:02d}:00 วัน{day_name}",
                        remedy="ย้ายไปช่วงเวลาอื่นที่ครูว่าง",
                    )
                )

        if ob.room_id == target_room_id:
            both_act = block.block_type == "activity" and ob.block_type == "activity"
            if not both_act:
                issues.append(
                    ValidationIssue(
                        file="schedule",
                        message=f"คาบซ้อนทับห้องเรียน: ห้อง '{target_room_id}' ถูกใช้งานโดยกลุ่ม '{ob.group_id}' เวลา {ob.start_hour:02d}:00-{ob_end:02d}:00 วัน{day_name}",
                        remedy="เลือกเวลาอื่นหรือเปลี่ยนห้องเรียน",
                    )
                )

    # Hard Constraint 6: Teacher unavailable slots & max hours
    unavails = db.query(TeacherUnavailable).filter(TeacherUnavailable.teacher_id == target_teacher_id).all()
    if _is_teacher_unavailable_at(unavails, day_name, new_start_hour, end_hour):
        issues.append(
            ValidationIssue(
                file="teacher_unavailable",
                message=f"ครู '{target_teacher_id}' ไม่ว่างสอนในวัน{day_name} เวลา {new_start_hour:02d}:00-{end_hour:02d}:00",
                remedy="ย้ายไปช่วงเวลาที่ครูสะดวกสอน",
            )
        )

    if new_teacher_id and new_teacher_id != block.teacher_id:
        teacher = db.query(Teacher).filter(Teacher.teacher_id == target_teacher_id).first()
        if teacher:
            all_t_blocks = (
                db.query(ScheduleBlock)
                .filter(ScheduleBlock.run_id == block.run_id, ScheduleBlock.teacher_id == target_teacher_id)
                .all()
            )
            current_hours = sum(b.duration for b in all_t_blocks) + block.duration
            if current_hours > teacher.max_weekly_hours:
                issues.append(
                    ValidationIssue(
                        file="teachers",
                        message=f"ครู '{teacher.full_name}' สอนเกินชั่วโมงสูงสุด ({current_hours} > {teacher.max_weekly_hours} ชม./สัปดาห์)",
                        remedy="เลือกครูท่านอื่นหรือปรับเพิ่มชั่วโมงสูงสุดของครู",
                    )
                )

    return issues
