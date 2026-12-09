from collections import defaultdict
from typing import Dict, List, Tuple
from sqlalchemy.orm import Session

from ..models import (
    Course,
    CourseRoom,
    Room,
    StudentGroup,
    StudyPlan,
    SystemSetting,
    Teacher,
    TeacherCourse,
    TeacherUnavailable,
)
from ..schemas import FeasibilityCheckItem, FeasibilityReport
from .plan_matching import teacher_matches_group_plan


def get_or_create_settings(db: Session) -> SystemSetting:
    setting = db.query(SystemSetting).first()
    if not setting:
        setting = SystemSetting(id=1)
        db.add(setting)
        db.commit()
        db.refresh(setting)
    return setting


def teachable_hours_per_day(setting: SystemSetting) -> List[int]:
    return [
        h
        for h in range(setting.start_hour, setting.end_hour)
        if not (setting.lunch_start_hour <= h < setting.lunch_end_hour)
    ]


def decompose_practice_hours(practice_hours: int, practice_6hr_split: str, max_half_day_len: int) -> List[int]:
    """
    Split practice hours according to Hard Constraint 4:
    - 0 -> []
    - 1..2 -> [practice_hours] (single contiguous block, never split into 1-hr slots)
    - >= 3 -> blocks of 3-4 hrs (6 -> [3, 3] default or [6] if configured & fits half-day)
    """
    if practice_hours <= 0:
        return []
    if practice_hours <= 2:
        return [practice_hours]
    if practice_hours in (3, 4):
        return [practice_hours]
    if practice_hours == 6:
        if practice_6hr_split == "6" and max_half_day_len >= 6:
            return [6]
        return [3, 3]

    # General >= 5 hours: partition into blocks of size 3 or 4 where possible
    blocks: List[int] = []
    rem = practice_hours
    while rem > 0:
        if rem in (3, 4):
            blocks.append(rem)
            rem = 0
        elif rem == 5:
            # Prefer [3, 2] if max half-day < 5, or [5] if half-day >= 5
            if max_half_day_len >= 5:
                blocks.append(5)
            else:
                blocks.extend([3, 2])
            rem = 0
        elif rem >= 7:
            blocks.append(4 if rem % 3 == 1 or rem == 7 else 3)
            rem -= blocks[-1]
        else:
            blocks.append(rem)
            rem = 0
    return blocks


def _is_teacher_unavailable_at(
    unavail_rows: List[TeacherUnavailable],
    day_name: str,
    start_h: int,
    end_h: int,
) -> bool:
    for u in unavail_rows:
        if u.day_of_week.strip() != day_name:
            continue
        try:
            u_start = int(u.start_time.split(":")[0])
            u_end = int(u.end_time.split(":")[0])
            if max(start_h, u_start) < min(end_h, u_end):
                return True
        except Exception:
            continue
    return False


def run_feasibility_check(db: Session, semester: str, academic_year: str) -> FeasibilityReport:
    """
    Perform pre-flight feasibility checks before running the OR-Tools CP-SAT solver.
    Detects impossible workloads, teacher shortages (overall or Wednesday activity),
    room capacity/availability bottlenecks, and missing links.
    """
    setting = get_or_create_settings(db)
    checks: List[FeasibilityCheckItem] = []

    teachers = db.query(Teacher).all()
    courses = {c.course_key: c for c in db.query(Course).all()}
    rooms = {r.room_id: r for r in db.query(Room).all()}
    groups = db.query(StudentGroup).all()
    plans = (
        db.query(StudyPlan)
        .filter(StudyPlan.semester == semester, StudyPlan.academic_year == academic_year)
        .all()
    )
    tcs = db.query(TeacherCourse).all()
    crs = db.query(CourseRoom).all()
    unavail_by_teacher: Dict[str, List[TeacherUnavailable]] = defaultdict(list)
    for u in db.query(TeacherUnavailable).all():
        unavail_by_teacher[u.teacher_id].append(u)

    if not teachers or not courses or not rooms or not groups:
        checks.append(
            FeasibilityCheckItem(
                passed=False,
                code="NO_DATA",
                title="ข้อมูลหลักยังไม่ครบในฐานข้อมูล",
                detail="กรุณานำเข้าไฟล์ CSV ทั้ง 7 ไฟล์และยืนยันการบันทึกก่อนเริ่มจัดตาราง",
                remedy="ไปที่หน้า 'นำเข้าข้อมูล' เพื่ออัปโหลดและตรวจสอบไฟล์ CSV",
            )
        )
        return FeasibilityReport(feasible=False, semester=semester, academic_year=academic_year, checks=checks)

    if not plans:
        checks.append(
            FeasibilityCheckItem(
                passed=False,
                code="NO_STUDY_PLANS",
                title=f"ไม่พบแผนการเรียนสำหรับภาคเรียน {semester}/{academic_year}",
                detail="ไม่มีรายการวิชาใน study_plans ที่ตรงกับภาคเรียนและปีการศึกษาที่เลือก",
                remedy="ตรวจสอบภาคเรียน/ปีการศึกษาที่เลือก หรือตรวจสอบไฟล์ study_plans.csv",
            )
        )
        return FeasibilityReport(feasible=False, semester=semester, academic_year=academic_year, checks=checks)

    plans_by_sheet: Dict[str, List[StudyPlan]] = defaultdict(list)
    for p in plans:
        plans_by_sheet[p.plan_sheet].append(p)

    tc_by_course: Dict[str, List[TeacherCourse]] = defaultdict(list)
    for tc in tcs:
        tc_by_course[tc.course_key].append(tc)

    cr_by_course: Dict[str, List[str]] = defaultdict(list)
    for cr in crs:
        cr_by_course[cr.course_key].append(cr.room_id)

    teacher_map = {t.teacher_id: t for t in teachers}

    # Available weekly hours
    daily_hours = teachable_hours_per_day(setting)
    weekly_slots = len(daily_hours) * len(setting.days)
    morning_len = max(0, setting.lunch_start_hour - setting.start_hour)
    afternoon_len = max(0, setting.end_hour - setting.lunch_end_hour)
    max_half_day_len = max(morning_len, afternoon_len)

    # 1. Group weekly hours vs available slots
    group_hour_issues: List[str] = []
    block_size_issues: List[str] = []
    missing_teacher_issues: List[str] = []
    missing_room_issues: List[str] = []

    dept_required_hours: Dict[str, int] = defaultdict(int)
    room_pool_demand: Dict[Tuple[str, ...], int] = defaultdict(int)
    activity_groups: List[Tuple[StudentGroup, StudyPlan]] = []

    total_required_hours = 0
    skipped_groups: List[str] = []
    for g in groups:
        g_plans = plans_by_sheet.get(g.plan_sheet, [])
        if not g_plans:
            # e.g. a ปวช.3 group whose plan has no rows for the selected term: skip it, don't block scheduling
            skipped_groups.append(g.group_id)
            continue

        g_total = sum(p.theory_hours + p.practice_hours for p in g_plans)
        total_required_hours += g_total
        if g_total > weekly_slots:
            group_hour_issues.append(
                f"กลุ่ม '{g.group_id}' มีชั่วโมงเรียน {g_total} ชม./สัปดาห์ แต่มีคาบว่างทั้งหมดเพียง {weekly_slots} ชม."
            )

        for p in g_plans:
            is_act = p.category.strip() == "กิจกรรมเสริมหลักสูตร"
            elig_tcs = [
                tc
                for tc in tc_by_course.get(p.course_key, [])
                if teacher_matches_group_plan(
                    tc.eligible_plans or [],
                    g.plan_sheet,
                    group_id=g.group_id,
                    major=g.major,
                    vocational_year=g.vocational_year,
                )
            ]
            elig_teacher_ids = list({tc.teacher_id for tc in elig_tcs if tc.teacher_id in teacher_map})
            if not elig_teacher_ids:
                missing_teacher_issues.append(
                    f"กลุ่ม '{g.group_id}' วิชา '{p.course_key} {p.course_name}' ไม่มีครูที่สอนได้ในแผน '{g.plan_sheet}'"
                )
            else:
                # Attribute demand to the primary department of eligible teachers (if single dept)
                depts = {teacher_map[tid].department for tid in elig_teacher_ids}
                if len(depts) == 1:
                    dept_required_hours[next(iter(depts))] += p.theory_hours + p.practice_hours

            if is_act:
                activity_groups.append((g, p))
                act_room = rooms.get(g.activity_room_id)
                if not act_room or act_room.capacity < g.student_count:
                    missing_room_issues.append(
                        f"กลุ่ม '{g.group_id}' พื้นที่กิจกรรม '{g.activity_room_id}' ความจุไม่พอสำหรับผู้เรียน {g.student_count} คน"
                    )
            else:
                elig_rooms = [
                    rid
                    for rid in cr_by_course.get(p.course_key, [])
                    if rid in rooms and rooms[rid].capacity >= g.student_count
                ]
                if not elig_rooms:
                    missing_room_issues.append(
                        f"กลุ่ม '{g.group_id}' ({g.student_count} คน) วิชา '{p.course_key} {p.course_name}' ไม่มีห้องที่รองรับความจุได้"
                    )
                else:
                    room_pool_demand[tuple(sorted(set(elig_rooms)))] += p.theory_hours + p.practice_hours

                # Block duration vs half-day capacity
                pr_blocks = decompose_practice_hours(p.practice_hours, setting.practice_6hr_split, max_half_day_len)
                for bl in pr_blocks + ([p.theory_hours] if p.theory_hours > 0 else []):
                    if bl > max_half_day_len:
                        block_size_issues.append(
                            f"วิชา '{p.course_key} {p.course_name}' มีบล็อก {bl} ชม. แต่ช่วงเช้า/บ่ายยาวสุดเพียง {max_half_day_len} ชม."
                        )

    checks.append(
        FeasibilityCheckItem(
            passed=len(group_hour_issues) == 0 and len(block_size_issues) == 0,
            code="GROUP_SLOTS",
            title="ชั่วโมงเรียนต่อสัปดาห์ของกลุ่มเรียนเทียบกับคาบว่าง",
            detail="; ".join(group_hour_issues + block_size_issues)
            if (group_hour_issues or block_size_issues)
            else f"ผ่าน: ทุกกลุ่ม ({len(groups)} กลุ่ม) มีชั่วโมงเรียนไม่เกิน {weekly_slots} ชม./สัปดาห์",
            remedy="ขยายเวลาเรียนต่อวัน/เพิ่มวันเรียน หรือปรับรูปแบบการแบ่งบล็อกปฏิบัติ (เช่น 6 ชม. เป็น 3+3)"
            if (group_hour_issues or block_size_issues)
            else "",
        )
    )

    if skipped_groups:
        all_skipped = len(skipped_groups) == len(groups)
        checks.append(
            FeasibilityCheckItem(
                passed=not all_skipped,
                code="SKIPPED_GROUPS",
                title=f"กลุ่มเรียนที่ไม่มีรายวิชาในภาค {semester}/{academic_year}",
                detail=f"จะไม่ถูกจัดตารางในรอบนี้ {len(skipped_groups)} กลุ่ม: {', '.join(skipped_groups[:10])}",
                remedy="ตรวจสอบว่า study_plans.csv มีรายวิชาของแผนเหล่านี้ในภาคเรียนที่เลือกหรือไม่",
            )
        )

    checks.append(
        FeasibilityCheckItem(
            passed=len(missing_teacher_issues) == 0 and len(missing_room_issues) == 0,
            code="ELIGIBILITY",
            title="ความพร้อมของครูผู้สอนและห้องเรียนตามความจุ",
            detail="; ".join(missing_teacher_issues[:5] + missing_room_issues[:5])
            if (missing_teacher_issues or missing_room_issues)
            else "ผ่าน: ทุกรายวิชาในแผนมีครูที่สอนได้และห้องเรียนความจุเพียงพอ",
            remedy="เพิ่มครูผู้สอนใน teacher_courses.csv หรือเพิ่มห้อง/ความจุใน rooms.csv และ course_rooms.csv"
            if (missing_teacher_issues or missing_room_issues)
            else "",
        )
    )

    # 2. Department teaching hours capacity vs demand
    dept_supply: Dict[str, int] = defaultdict(int)
    for t in teachers:
        dept_supply[t.department] += t.max_weekly_hours

    dept_issues: List[str] = []
    for dept, req in dept_required_hours.items():
        sup = dept_supply.get(dept, 0)
        if req > sup:
            dept_issues.append(f"แผนก '{dept}' ต้องการ {req} ชม. แต่ครูในแผนกสอนรวมได้สูงสุด {sup} ชม.")

    total_teacher_supply = sum(t.max_weekly_hours for t in teachers)
    if total_required_hours > total_teacher_supply:
        dept_issues.append(
            f"ชั่วโมงสอนรวมทั้งวิทยาลัย ({total_required_hours} ชม.) มากกว่าชั่วโมงสอนสูงสุดรวมของครูทุกคน ({total_teacher_supply} ชม.)"
        )

    checks.append(
        FeasibilityCheckItem(
            passed=len(dept_issues) == 0,
            code="TEACHER_CAPACITY",
            title="ภาระชั่วโมงสอนรวมรายแผนกวิชาเทียบกับชั่วโมงสูงสุดของครู",
            detail="; ".join(dept_issues)
            if dept_issues
            else f"ผ่าน: ชั่วโมงรวมที่ต้องสอน {total_required_hours} ชม. <= ศักยภาพครูรวม {total_teacher_supply} ชม.",
            remedy="เพิ่มชั่วโมงสอนสูงสุดต่อสัปดาห์ของครูในหน้า 'จัดการครู' / 'ตั้งค่า' หรือเพิ่มครูผู้สอน"
            if dept_issues
            else "",
        )
    )

    # 3. Wednesday 14:00-16:00 activity teacher sufficiency
    act_issues: List[str] = []
    if activity_groups:
        # Collect unique eligible teachers available on activity_day activity_start..end
        avail_act_teachers = set()
        for g, p in activity_groups:
            for tc in tc_by_course.get(p.course_key, []):
                if tc.teacher_id in teacher_map and teacher_matches_group_plan(
                    tc.eligible_plans or [],
                    g.plan_sheet,
                    group_id=g.group_id,
                    major=g.major,
                    vocational_year=g.vocational_year,
                ):
                    if not _is_teacher_unavailable_at(
                        unavail_by_teacher.get(tc.teacher_id, []),
                        setting.activity_day,
                        setting.activity_start_hour,
                        setting.activity_end_hour,
                    ):
                        avail_act_teachers.add(tc.teacher_id)

        if setting.allow_merge_activity_groups:
            required_act_slots = len({g.plan_sheet for g, _ in activity_groups})
            mode_label = "โหมดอนุญาตรวมกลุ่มตามแผน"
        else:
            required_act_slots = len(activity_groups)
            mode_label = "โหมดแยกครูรายกลุ่ม"

        if len(avail_act_teachers) < required_act_slots:
            act_issues.append(
                f"วิชากิจกรรมวัน{setting.activity_day} {setting.activity_start_hour:02d}:00-{setting.activity_end_hour:02d}:00 "
                f"({mode_label}) ต้องการครูพร้อมกัน {required_act_slots} คน แต่มีครูที่สอนได้และว่างเพียง {len(avail_act_teachers)} คน"
            )

    checks.append(
        FeasibilityCheckItem(
            passed=len(act_issues) == 0,
            code="ACTIVITY_TEACHERS",
            title=f"ความเพียงพอของครูสำหรับกิจกรรมวัน{setting.activity_day} {setting.activity_start_hour:02d}:00-{setting.activity_end_hour:02d}:00",
            detail="; ".join(act_issues)
            if act_issues
            else f"ผ่าน: มีครูเพียงพอสำหรับจัดกิจกรรมพร้อมกัน ({len(activity_groups)} กลุ่ม)",
            remedy="เปิดใช้งาน 'อนุญาตรวมกลุ่มกิจกรรม' ในหน้าตั้งค่าเงื่อนไข หรือเพิ่มครูที่สอนวิชากิจกรรมได้"
            if act_issues
            else "",
        )
    )

    # 4. Room pool utilization check
    room_issues: List[str] = []
    # Available hours per room excluding activity lock if the room is used for activity
    act_room_ids = {g.activity_room_id for g, _ in activity_groups}
    act_len = max(0, setting.activity_end_hour - setting.activity_start_hour)
    for rtuple, demand in room_pool_demand.items():
        supply = sum(weekly_slots - (act_len if rid in act_room_ids else 0) for rid in rtuple)
        if demand > supply:
            rnames = ", ".join(rooms[rid].room_name for rid in rtuple[:3])
            room_issues.append(
                f"กลุ่มห้อง [{rnames}{'...' if len(rtuple) > 3 else ''}] มีความต้องการใช้ {demand} ชม. แต่ว่างรวม {supply} ชม."
            )

    checks.append(
        FeasibilityCheckItem(
            passed=len(room_issues) == 0,
            code="ROOM_CAPACITY_POOL",
            title="ความเพียงพอของห้องเรียน/โรงฝึกงานต่อชั่วโมงใช้งานรวม",
            detail="; ".join(room_issues)
            if room_issues
            else "ผ่าน: ชั่วโมงว่างของห้องเรียน/โรงฝึกงานเพียงพอต่อความต้องการ",
            remedy="เพิ่มห้องเรียนที่ใช้ได้ใน course_rooms.csv หรือเพิ่มคาบเรียนต่อสัปดาห์"
            if room_issues
            else "",
        )
    )

    feasible = all(c.passed for c in checks)
    return FeasibilityReport(
        feasible=feasible,
        semester=semester,
        academic_year=academic_year,
        checks=checks,
        stats={
            "groups": len(groups),
            "teachers": len(teachers),
            "rooms": len(rooms),
            "total_required_hours": total_required_hours,
            "weekly_slots": weekly_slots,
            "total_teacher_supply": total_teacher_supply,
        },
    )
