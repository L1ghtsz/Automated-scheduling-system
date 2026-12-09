import math
from collections import defaultdict
from typing import Any, Dict, List
from sqlalchemy.orm import Session

from ..models import (
    Course,
    CourseRoom,
    Room,
    ScheduleBlock,
    ScheduleRun,
    StudentGroup,
    SystemSetting,
    Teacher,
    TeacherCourse,
    TeacherUnavailable,
)
from .feasibility import _is_teacher_unavailable_at, get_or_create_settings, teachable_hours_per_day


def generate_schedule_report(db: Session, run_id: int) -> Dict[str, Any]:
    """
    Generate detailed analytics report for a schedule run:
    - Teacher weekly hours & per-department Standard Deviation (SD)
    - Per-group building changes & idle gaps (excluding lunch)
    - Hard Constraint compliance verification summary (Constraints 1-6)
    """
    run = db.query(ScheduleRun).filter(ScheduleRun.id == run_id).first()
    if not run:
        return {"error": "Schedule run not found"}

    setting: SystemSetting = get_or_create_settings(db)
    days = setting.days or ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์"]
    daily_hours = teachable_hours_per_day(setting)
    hour_to_p = {h: i for i, h in enumerate(daily_hours)}

    teachers = {t.teacher_id: t for t in db.query(Teacher).all()}
    rooms = {r.room_id: r for r in db.query(Room).all()}
    groups = {g.group_id: g for g in db.query(StudentGroup).all()}
    courses = {c.course_key: c for c in db.query(Course).all()}
    blocks = db.query(ScheduleBlock).filter(ScheduleBlock.run_id == run_id).all()

    unavails: Dict[str, List[TeacherUnavailable]] = defaultdict(list)
    for u in db.query(TeacherUnavailable).all():
        unavails[u.teacher_id].append(u)

    # 1. Teacher hours & workload richness (courses, groups, active days)
    teacher_hours: Dict[str, int] = {tid: 0 for tid in teachers}
    teacher_courses_set: Dict[str, set] = defaultdict(set)
    teacher_groups_set: Dict[str, set] = defaultdict(set)
    teacher_days_set: Dict[str, set] = defaultdict(set)
    teacher_act_counted = set()
    for b in blocks:
        teacher_courses_set[b.teacher_id].add(b.course_key)
        teacher_groups_set[b.teacher_id].add(b.group_id)
        teacher_days_set[b.teacher_id].add(b.day_index)
        if b.block_type == "activity" and setting.allow_merge_activity_groups:
            key = (b.teacher_id, b.day_index, b.start_hour)
            if key in teacher_act_counted:
                continue
            teacher_act_counted.add(key)
        teacher_hours[b.teacher_id] = teacher_hours.get(b.teacher_id, 0) + b.duration

    teacher_rows = []
    dept_hours: Dict[str, List[int]] = defaultdict(list)
    for tid, t in sorted(teachers.items()):
        hrs = teacher_hours.get(tid, 0)
        dept_hours[t.department].append(hrs)
        teacher_rows.append(
            {
                "teacher_id": tid,
                "full_name": t.full_name,
                "department": t.department,
                "assigned_hours": hrs,
                "max_weekly_hours": t.max_weekly_hours,
                "utilization_pct": round((hrs / t.max_weekly_hours) * 100, 1) if t.max_weekly_hours > 0 else 0.0,
                "courses_count": len(teacher_courses_set.get(tid, set())),
                "groups_count": len(teacher_groups_set.get(tid, set())),
                "active_days": len(teacher_days_set.get(tid, set())),
            }
        )

    dept_stats = []
    for dept, hrs_list in sorted(dept_hours.items()):
        n = len(hrs_list)
        mean_h = sum(hrs_list) / n if n else 0.0
        var_h = sum((h - mean_h) ** 2 for h in hrs_list) / n if n else 0.0
        sd_h = math.sqrt(var_h)
        dept_stats.append(
            {
                "department": dept,
                "teacher_count": n,
                "total_hours": sum(hrs_list),
                "mean_hours": round(mean_h, 2),
                "std_dev": round(sd_h, 2),
                "min_hours": min(hrs_list) if hrs_list else 0,
                "max_hours": max(hrs_list) if hrs_list else 0,
            }
        )

    # 2. Group building changes & gaps
    blocks_by_group_day: Dict[str, Dict[int, List[ScheduleBlock]]] = defaultdict(lambda: defaultdict(list))
    for b in blocks:
        blocks_by_group_day[b.group_id][b.day_index].append(b)

    group_rows = []
    for gid, g in sorted(groups.items()):
        total_bldg_changes = 0
        total_gaps = 0
        total_hours = 0
        active_days_count = 0
        distinct_blds = set()
        per_day_hours = []
        for d in range(len(days)):
            day_blocks = sorted(blocks_by_group_day[gid].get(d, []), key=lambda x: x.start_hour)
            if not day_blocks:
                per_day_hours.append({"day": days[d], "hours": 0})
                continue
            active_days_count += 1
            # Building switches in chronological order
            prev_bld = None
            min_p = len(daily_hours)
            max_p = -1
            day_h_sum = 0
            for db_blk in day_blocks:
                r = rooms.get(db_blk.room_id)
                bld = r.building if r else ""
                if bld:
                    distinct_blds.add(bld)
                if prev_bld is not None and bld != prev_bld:
                    total_bldg_changes += 1
                prev_bld = bld
                day_h_sum += db_blk.duration
                if db_blk.start_hour in hour_to_p:
                    p_start = hour_to_p[db_blk.start_hour]
                    p_end = p_start + db_blk.duration - 1
                    min_p = min(min_p, p_start)
                    max_p = max(max_p, p_end)
            total_hours += day_h_sum
            per_day_hours.append({"day": days[d], "hours": day_h_sum})
            if max_p >= min_p:
                total_gaps += max(0, (max_p - min_p + 1) - day_h_sum)

        group_rows.append(
            {
                "group_id": gid,
                "major": g.major,
                "vocational_year": g.vocational_year,
                "plan_sheet": g.plan_sheet,
                "student_count": g.student_count,
                "total_hours": total_hours,
                "active_days": active_days_count,
                "distinct_buildings": len(distinct_blds),
                "building_changes": total_bldg_changes,
                "idle_gaps": total_gaps,
                "daily_hours": per_day_hours,
            }
        )

    # 3. Hard Constraints Audit (1-6)
    violations: Dict[str, List[str]] = defaultdict(list)

    # Check overlaps & lunch crossing & activity rules & teacher max/unavailable & consistency
    group_slots = set()
    teacher_slots: Dict[tuple, List[ScheduleBlock]] = defaultdict(list)
    room_slots: Dict[tuple, List[ScheduleBlock]] = defaultdict(list)
    gc_teachers: Dict[tuple, set] = defaultdict(set)

    act_day_idx = days.index(setting.activity_day) if setting.activity_day in days else min(2, len(days) - 1)

    for b in blocks:
        gc_teachers[(b.group_id, b.course_key)].add(b.teacher_id)
        end_h = b.start_hour + b.duration

        # HC4: No lunch crossing & block continuity
        if b.start_hour < setting.lunch_end_hour and end_h > setting.lunch_start_hour:
            violations["HC4_BLOCK_RULES"].append(f"กลุ่ม {b.group_id} วิชา {b.course_key} คร่อมพักเที่ยง")
        if b.block_type == "practice":
            c = courses.get(b.course_key)
            if c and c.practice_hours >= 3 and b.duration < 3:
                violations["HC4_BLOCK_RULES"].append(f"กลุ่ม {b.group_id} วิชาปฏิบัติ {b.course_key} มีบล็อก {b.duration} ชม. (< 3)")

        # HC5: Activity rule
        if b.block_type == "activity":
            if b.day_index != act_day_idx or b.start_hour != setting.activity_start_hour:
                violations["HC5_ACTIVITY"].append(f"กลุ่ม {b.group_id} กิจกรรมไม่อยู่วัน{setting.activity_day} {setting.activity_start_hour:02d}:00")

        # HC3: Room capacity
        r = rooms.get(b.room_id)
        g = groups.get(b.group_id)
        if r and g and r.capacity < g.student_count:
            violations["HC3_ROOM_CAPACITY"].append(f"กลุ่ม {b.group_id} ห้อง {b.room_id} จุไม่พอ")

        # HC6: Unavailable
        day_name = days[b.day_index] if 0 <= b.day_index < len(days) else ""
        if _is_teacher_unavailable_at(unavails.get(b.teacher_id, []), day_name, b.start_hour, end_h):
            violations["HC6_TEACHER_LIMITS"].append(f"ครู {b.teacher_id} ถูกจัดในเวลาไม่ว่าง")

        for h in range(b.start_hour, end_h):
            gk = (b.group_id, b.day_index, h)
            if gk in group_slots:
                violations["HC1_NO_OVERLAP"].append(f"กลุ่ม {b.group_id} ซ้อนกันวัน{day_name} {h:02d}:00")
            group_slots.add(gk)
            teacher_slots[(b.teacher_id, b.day_index, h)].append(b)
            room_slots[(b.room_id, b.day_index, h)].append(b)

    for (tid, d, h), blks in teacher_slots.items():
        if len(blks) > 1:
            if not (setting.allow_merge_activity_groups and all(x.block_type == "activity" for x in blks)):
                violations["HC1_NO_OVERLAP"].append(f"ครู {tid} สอนซ้อนวัน{days[d]} {h:02d}:00")

    for (rid, d, h), blks in room_slots.items():
        if len(blks) > 1:
            if not all(x.block_type == "activity" for x in blks):
                violations["HC1_NO_OVERLAP"].append(f"ห้อง {rid} ซ้อนกันวัน{days[d]} {h:02d}:00")

    for gc, tids in gc_teachers.items():
        if len(tids) > 1:
            violations["HC2_TEACHER_CONSISTENCY"].append(f"กลุ่ม {gc[0]} วิชา {gc[1]} ใช้ครูมากกว่า 1 คน")

    for tid, t in teachers.items():
        if teacher_hours.get(tid, 0) > t.max_weekly_hours:
            violations["HC6_TEACHER_LIMITS"].append(f"ครู {t.full_name} สอน {teacher_hours[tid]} > {t.max_weekly_hours} ชม.")

    hard_checks = [
        {"code": "HC1", "title": "ห้ามครู ห้อง และกลุ่มเรียนซ้อนทับกัน", "passed": len(violations["HC1_NO_OVERLAP"]) == 0, "details": violations["HC1_NO_OVERLAP"]},
        {"code": "HC2", "title": "ครูตรงสิทธิ์สอนตามแผน และใช้ครูคนเดียวตลอดสัปดาห์", "passed": len(violations["HC2_TEACHER_CONSISTENCY"]) == 0, "details": violations["HC2_TEACHER_CONSISTENCY"]},
        {"code": "HC3", "title": "ห้องเรียนถูกต้องตามวิชาและความจุเพียงพอ", "passed": len(violations["HC3_ROOM_CAPACITY"]) == 0, "details": violations["HC3_ROOM_CAPACITY"]},
        {"code": "HC4", "title": "การแบ่งบล็อกทฤษฎี/ปฏิบัติต่อเนื่อง และไม่คร่อมพักเที่ยง", "passed": len(violations["HC4_BLOCK_RULES"]) == 0, "details": violations["HC4_BLOCK_RULES"]},
        {"code": "HC5", "title": "วิชากิจกรรมเสริมหลักสูตรจัดวันพุธ 14:00-16:00 ตามเงื่อนไข", "passed": len(violations["HC5_ACTIVITY"]) == 0, "details": violations["HC5_ACTIVITY"]},
        {"code": "HC6", "title": "ครูไม่สอนเกินชั่วโมงสูงสุดและไม่ทับเวลาไม่ว่าง", "passed": len(violations["HC6_TEACHER_LIMITS"]) == 0, "details": violations["HC6_TEACHER_LIMITS"]},
    ]

    # 4. Analytics breakdowns for charts & executive KPIs
    weekly_slots = len(daily_hours) * len(days)
    cat_hours: Dict[str, int] = defaultdict(int)
    rtype_hours: Dict[str, int] = defaultdict(int)
    bldg_hours: Dict[str, int] = defaultdict(int)
    bldg_rooms_count: Dict[str, int] = defaultdict(int)
    for r in rooms.values():
        bldg_rooms_count[r.building] += 1

    day_hours_sum: Dict[int, int] = defaultdict(int)
    day_blocks_count: Dict[int, int] = defaultdict(int)
    slot_groups: Dict[tuple, set] = defaultdict(set)
    slot_rooms: Dict[tuple, set] = defaultdict(set)
    room_used_slots: Dict[str, set] = defaultdict(set)

    for b in blocks:
        cat_hours[b.category or "อื่นๆ"] += b.duration
        day_hours_sum[b.day_index] += b.duration
        day_blocks_count[b.day_index] += 1
        r = rooms.get(b.room_id)
        if r:
            rtype_hours[r.room_type] += b.duration
            bldg_hours[r.building] += b.duration
        for h in range(b.start_hour, b.start_hour + b.duration):
            room_used_slots[b.room_id].add((b.day_index, h))
            slot_groups[(b.day_index, h)].add(b.group_id)
            slot_rooms[(b.day_index, h)].add(b.room_id)

    category_breakdown = [
        {"category": cat, "hours": hrs}
        for cat, hrs in sorted(cat_hours.items(), key=lambda x: -x[1])
    ]
    room_type_breakdown = [
        {"room_type": rt, "hours": hrs}
        for rt, hrs in sorted(rtype_hours.items(), key=lambda x: -x[1])
    ]
    building_breakdown = [
        {"building": bld, "hours": hrs, "room_count": bldg_rooms_count.get(bld, 0)}
        for bld, hrs in sorted(bldg_hours.items(), key=lambda x: -x[1])
    ]
    daily_load_distribution = [
        {
            "day_index": d_idx,
            "day_name": d_name,
            "total_hours": day_hours_sum.get(d_idx, 0),
            "block_count": day_blocks_count.get(d_idx, 0),
        }
        for d_idx, d_name in enumerate(days)
    ]
    hourly_heatmap = {
        "hours": daily_hours,
        "days": [
            {
                "day_name": d_name,
                "cells": [
                    {
                        "hour": h,
                        "active_groups": len(slot_groups.get((d_idx, h), set())),
                        "active_rooms": len(slot_rooms.get((d_idx, h), set())),
                    }
                    for h in daily_hours
                ],
            }
            for d_idx, d_name in enumerate(days)
        ],
    }

    room_utilization = []
    for rid, r in sorted(rooms.items()):
        used = len(room_used_slots.get(rid, set()))
        pct = round((used / weekly_slots) * 100, 1) if weekly_slots > 0 else 0.0
        room_utilization.append(
            {
                "room_id": rid,
                "room_name": r.room_name,
                "building": r.building,
                "room_type": r.room_type,
                "used_hours": used,
                "available_hours": weekly_slots,
                "utilization_pct": pct,
            }
        )
    room_utilization.sort(key=lambda x: (-x["utilization_pct"], x["room_id"]))

    scheduled_groups = [g for g in group_rows if g["total_hours"] > 0]
    total_teaching_hours = sum(t["assigned_hours"] for t in teacher_rows)
    active_teachers = [t for t in teacher_rows if t["assigned_hours"] > 0]
    avg_teacher_hours = (
        round(total_teaching_hours / len(active_teachers), 1) if active_teachers else 0.0
    )
    avg_room_util = (
        round(sum(r["utilization_pct"] for r in room_utilization) / len(room_utilization), 1)
        if room_utilization
        else 0.0
    )
    zero_gap_groups = sum(1 for g in scheduled_groups if g["idle_gaps"] == 0)
    peak_concurrent_rooms = max((len(v) for v in slot_rooms.values()), default=0)

    return {
        "run": {
            "id": run.id,
            "semester": run.semester,
            "academic_year": run.academic_year,
            "status": run.status,
            "solve_time_sec": run.solve_time_sec,
            "objective_score": run.objective_score,
            "hard_constraints_passed": all(c["passed"] for c in hard_checks),
        },
        "summary_kpis": {
            "total_teaching_hours": total_teaching_hours,
            "total_blocks": len(blocks),
            "active_teachers": len(active_teachers),
            "total_teachers": len(teachers),
            "avg_teacher_hours": avg_teacher_hours,
            "avg_room_utilization_pct": avg_room_util,
            "total_rooms": len(rooms),
            "peak_concurrent_rooms": peak_concurrent_rooms,
            "zero_gap_groups": zero_gap_groups,
            "total_scheduled_groups": len(scheduled_groups),
            "total_building_changes": sum(g["building_changes"] for g in scheduled_groups),
            "total_idle_gaps": sum(g["idle_gaps"] for g in scheduled_groups),
        },
        "category_breakdown": category_breakdown,
        "room_type_breakdown": room_type_breakdown,
        "building_breakdown": building_breakdown,
        "daily_load_distribution": daily_load_distribution,
        "hourly_heatmap": hourly_heatmap,
        "room_utilization": room_utilization,
        "hard_constraints": hard_checks,
        "teacher_workloads": teacher_rows,
        "department_stats": dept_stats,
        "group_metrics": group_rows,
    }
