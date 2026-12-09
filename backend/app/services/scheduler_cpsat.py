import os
import time
from collections import defaultdict
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple
from ortools.sat.python import cp_model
from sqlalchemy.orm import Session

from ..models import (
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
from .feasibility import (
    _is_teacher_unavailable_at,
    decompose_practice_hours,
    get_or_create_settings,
    run_feasibility_check,
    teachable_hours_per_day,
)
from .plan_matching import teacher_matches_group_plan


@dataclass
class BlockSpec:
    idx: int
    gc_key: Tuple[str, str]  # (group_id, course_key)
    group: StudentGroup
    plan_row: StudyPlan
    duration: int
    block_type: str  # "theory" | "practice" | "activity"
    valid_slots: List[Tuple[int, int]]  # list of (day_index, start_hour)
    valid_rooms: List[str]


class _ProgressCallback(cp_model.CpSolverSolutionCallback):
    """Collects intermediate OR-Tools CP-SAT progress for live UI streaming."""

    def __init__(self, on_progress: Optional[Callable[[Dict], None]] = None):
        super().__init__()
        self._on_progress = on_progress
        self._solutions = 0
        self._start = time.time()

    def on_solution_callback(self):
        self._solutions += 1
        if self._on_progress:
            self._on_progress(
                {
                    "phase": "solving",
                    "solutions_found": self._solutions,
                    "objective": float(self.ObjectiveValue()),
                    "best_bound": float(self.BestObjectiveBound()),
                    "elapsed_sec": round(time.time() - self._start, 2),
                }
            )


def solve_schedule(
    db: Session,
    semester: str,
    academic_year: str,
    time_limit_sec: Optional[int] = None,
    on_progress: Optional[Callable[[Dict], None]] = None,
) -> ScheduleRun:
    """
    Build and solve the Vocational College Timetable model using Google OR-Tools CP-SAT.
    Enforces Hard Constraints 1-6 strictly and optimizes weighted Soft Constraints 7-10.
    """
    t_start = time.time()
    setting: SystemSetting = get_or_create_settings(db)
    limit = time_limit_sec or setting.solver_time_limit_sec or 60

    if on_progress:
        on_progress({"phase": "feasibility", "message": "กำลังตรวจสอบความเป็นไปได้เบื้องต้น..."})

    feas = run_feasibility_check(db, semester, academic_year)
    if not feas.feasible:
        failed_msgs = [f"[{c.title}] {c.detail} (แนวทางแก้: {c.remedy})" for c in feas.checks if not c.passed]
        run = ScheduleRun(
            semester=semester,
            academic_year=academic_year,
            status="infeasible",
            solve_time_sec=round(time.time() - t_start, 2),
            message="ไม่ผ่านการตรวจความเป็นไปได้เบื้องต้น: " + " | ".join(failed_msgs),
            hard_constraints_passed=False,
        )
        db.add(run)
        db.commit()
        db.refresh(run)
        return run

    # Load domain entities
    teachers = db.query(Teacher).all()
    teacher_map: Dict[str, Teacher] = {t.teacher_id: t for t in teachers}
    rooms = db.query(Room).all()
    room_map: Dict[str, Room] = {r.room_id: r for r in rooms}
    groups = db.query(StudentGroup).order_by(StudentGroup.group_id).all()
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

    plans_by_sheet: Dict[str, List[StudyPlan]] = defaultdict(list)
    for p in plans:
        plans_by_sheet[p.plan_sheet].append(p)

    tc_by_course: Dict[str, List[TeacherCourse]] = defaultdict(list)
    for tc in tcs:
        tc_by_course[tc.course_key].append(tc)

    cr_by_course: Dict[str, List[str]] = defaultdict(list)
    for cr in crs:
        if cr.room_id in room_map and cr.room_id not in cr_by_course[cr.course_key]:
            cr_by_course[cr.course_key].append(cr.room_id)

    days = setting.days or ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์"]
    num_days = len(days)
    act_day_idx = days.index(setting.activity_day) if setting.activity_day in days else min(2, num_days - 1)
    daily_hours = teachable_hours_per_day(setting)
    # Compact period index (0..P-1) excluding lunch break for gap calculation (Soft Constraint 8)
    hour_to_period_idx: Dict[int, int] = {h: i for i, h in enumerate(daily_hours)}
    morning_len = max(0, setting.lunch_start_hour - setting.start_hour)
    afternoon_len = max(0, setting.end_hour - setting.lunch_end_hour)
    max_half_day_len = max(morning_len, afternoon_len)

    def is_valid_start_hour(start_h: int, dur: int) -> bool:
        """Hard Constraint 4: Block must fit inside [start_hour, end_hour) and NEVER cross lunch break."""
        end_h = start_h + dur
        if start_h < setting.start_hour or end_h > setting.end_hour:
            return False
        # Must lie wholly before lunch OR wholly after lunch
        before_lunch = end_h <= setting.lunch_start_hour
        after_lunch = start_h >= setting.lunch_end_hour
        return before_lunch or after_lunch

    # ------------------------------------------------------------------
    # 1. Decompose each (group, course) into schedulable BlockSpecs
    # ------------------------------------------------------------------
    blocks: List[BlockSpec] = []
    gc_eligible_teachers: Dict[Tuple[str, str], List[str]] = {}
    gc_is_activity: Dict[Tuple[str, str], bool] = {}

    for g in groups:
        for p in plans_by_sheet.get(g.plan_sheet, []):
            gc_key = (g.group_id, p.course_key)
            is_act = p.category.strip() == "กิจกรรมเสริมหลักสูตร"
            gc_is_activity[gc_key] = is_act

            # Eligible teachers filtered by 'แผนที่สอนได้' matching group's plan
            elig_t = sorted(
                {
                    tc.teacher_id
                    for tc in tc_by_course.get(p.course_key, [])
                    if tc.teacher_id in teacher_map
                    and teacher_matches_group_plan(
                        tc.eligible_plans or [],
                        g.plan_sheet,
                        group_id=g.group_id,
                        major=g.major,
                        vocational_year=g.vocational_year,
                    )
                }
            )
            gc_eligible_teachers[gc_key] = elig_t

            if is_act:
                # Hard Constraint 5: Activity course fixed to Wed 14:00-16:00 using group's activity_room_id
                act_dur = max(1, setting.activity_end_hour - setting.activity_start_hour)
                blocks.append(
                    BlockSpec(
                        idx=len(blocks),
                        gc_key=gc_key,
                        group=g,
                        plan_row=p,
                        duration=act_dur,
                        block_type="activity",
                        valid_slots=[(act_day_idx, setting.activity_start_hour)],
                        valid_rooms=[g.activity_room_id],
                    )
                )
            else:
                elig_r = [
                    rid
                    for rid in cr_by_course.get(p.course_key, [])
                    if room_map[rid].capacity >= g.student_count
                ]
                # Hard Constraint 4: Practice blocks (1-2 as single block; >=3 in 3-4 hr blocks; 6 -> 3+3 or 6)
                for dur in decompose_practice_hours(p.practice_hours, setting.practice_6hr_split, max_half_day_len):
                    v_slots = [
                        (d, h)
                        for d in range(num_days)
                        for h in range(setting.start_hour, setting.end_hour)
                        if is_valid_start_hour(h, dur)
                    ]
                    blocks.append(
                        BlockSpec(
                            idx=len(blocks),
                            gc_key=gc_key,
                            group=g,
                            plan_row=p,
                            duration=dur,
                            block_type="practice",
                            valid_slots=v_slots,
                            valid_rooms=elig_r,
                        )
                    )
                # Hard Constraint 4: Theory hours as a single contiguous block
                if p.theory_hours > 0:
                    dur = p.theory_hours
                    v_slots = [
                        (d, h)
                        for d in range(num_days)
                        for h in range(setting.start_hour, setting.end_hour)
                        if is_valid_start_hour(h, dur)
                    ]
                    blocks.append(
                        BlockSpec(
                            idx=len(blocks),
                            gc_key=gc_key,
                            group=g,
                            plan_row=p,
                            duration=dur,
                            block_type="theory",
                            valid_slots=v_slots,
                            valid_rooms=elig_r,
                        )
                    )

    if on_progress:
        on_progress({"phase": "building_model", "blocks": len(blocks), "message": f"กำลังสร้างโมเดล CP-SAT ({len(blocks)} บล็อก)..."})

    # ------------------------------------------------------------------
    # 2. Build OR-Tools CP-SAT Model
    # ------------------------------------------------------------------
    model = cp_model.CpModel()

    # Teacher decision variables per (group, course) -> Hard Constraint 2: same teacher all week
    is_teacher: Dict[Tuple[Tuple[str, str], str], cp_model.IntVar] = {}
    for gc_key, elig_t in gc_eligible_teachers.items():
        t_vars = []
        for tid in elig_t:
            v = model.NewBoolVar(f"teach_{gc_key[0]}_{gc_key[1]}_{tid}")
            is_teacher[(gc_key, tid)] = v
            t_vars.append(v)
        model.AddExactlyOne(t_vars)

    # Slot, Room, and Timeline Interval variables per block
    slot_vars: Dict[Tuple[int, int, int], cp_model.IntVar] = {}
    room_vars: Dict[Tuple[int, str], cp_model.IntVar] = {}
    block_day_vars: Dict[Tuple[int, int], cp_model.IntVar] = {}
    block_start_abs: Dict[int, cp_model.IntVar] = {}
    block_start_hour: Dict[int, cp_model.IntVar] = {}
    block_end_hour: Dict[int, cp_model.IntVar] = {}
    block_start_period: Dict[int, cp_model.IntVar] = {}
    block_end_period: Dict[int, cp_model.IntVar] = {}

    group_intervals: Dict[str, List[cp_model.IntervalVar]] = defaultdict(list)
    teacher_intervals: Dict[str, List[cp_model.IntervalVar]] = defaultdict(list)
    room_intervals: Dict[str, List[cp_model.IntervalVar]] = defaultdict(list)

    # Keep track of activity blocks by teacher & plan for Hard Constraint 5 (merge vs separate)
    activity_blocks_by_plan: Dict[str, List[BlockSpec]] = defaultdict(list)
    activity_room_ids_used = set()

    for b in blocks:
        # Slot choices (day, start_hour)
        b_slots = []
        slots_by_day: Dict[int, List[cp_model.IntVar]] = defaultdict(list)
        abs_expr_terms = []
        sh_expr_terms = []
        sp_expr_terms = []

        for d, h in b.valid_slots:
            sv = model.NewBoolVar(f"slot_{b.idx}_{d}_{h}")
            slot_vars[(b.idx, d, h)] = sv
            b_slots.append(sv)
            slots_by_day[d].append(sv)
            # Flattened week timeline: day * 24 + hour ensures different days never overlap
            abs_expr_terms.append((d * 24 + h) * sv)
            sh_expr_terms.append(h * sv)
            if h in hour_to_period_idx:
                sp_expr_terms.append(hour_to_period_idx[h] * sv)

        model.AddExactlyOne(b_slots)

        for d in range(num_days):
            dv = model.NewBoolVar(f"bday_{b.idx}_{d}")
            if slots_by_day[d]:
                model.Add(dv == sum(slots_by_day[d]))
            else:
                model.Add(dv == 0)
            block_day_vars[(b.idx, d)] = dv

        s_abs = model.NewIntVar(0, num_days * 24, f"sabs_{b.idx}")
        e_abs = model.NewIntVar(0, num_days * 24 + 24, f"eabs_{b.idx}")
        model.Add(s_abs == sum(abs_expr_terms))
        model.Add(e_abs == s_abs + b.duration)
        block_start_abs[b.idx] = s_abs

        sh_var = model.NewIntVar(setting.start_hour, setting.end_hour, f"sh_{b.idx}")
        eh_var = model.NewIntVar(setting.start_hour, setting.end_hour + 1, f"eh_{b.idx}")
        model.Add(sh_var == sum(sh_expr_terms))
        model.Add(eh_var == sh_var + b.duration)
        block_start_hour[b.idx] = sh_var
        block_end_hour[b.idx] = eh_var

        max_p = max(1, len(daily_hours))
        sp_var = model.NewIntVar(0, max_p, f"sp_{b.idx}")
        ep_var = model.NewIntVar(0, max_p, f"ep_{b.idx}")
        if sp_expr_terms:
            model.Add(sp_var == sum(sp_expr_terms))
        else:
            model.Add(sp_var == 0)
        model.Add(ep_var == sp_var + b.duration - 1)
        block_start_period[b.idx] = sp_var
        block_end_period[b.idx] = ep_var

        # Hard Constraint 1 (Group no-overlap): Every block of group g has a fixed interval
        g_iv = model.NewIntervalVar(s_abs, b.duration, e_abs, f"giv_{b.idx}")
        group_intervals[b.group.group_id].append(g_iv)

        # Room choices -> Hard Constraint 3 (Eligible rooms with capacity >= group size)
        r_choices = []
        for rid in b.valid_rooms:
            rv = model.NewBoolVar(f"room_{b.idx}_{rid}")
            room_vars[(b.idx, rid)] = rv
            r_choices.append(rv)
            if b.block_type != "activity":
                # Hard Constraint 1 (Room no-overlap for regular blocks)
                opt_r_iv = model.NewOptionalIntervalVar(s_abs, b.duration, e_abs, rv, f"riv_{b.idx}_{rid}")
                room_intervals[rid].append(opt_r_iv)
        model.AddExactlyOne(r_choices)

        if b.block_type == "activity":
            activity_blocks_by_plan[b.group.plan_sheet].append(b)
            activity_room_ids_used.add(b.group.activity_room_id)
        else:
            # Hard Constraint 1 (Teacher no-overlap for regular blocks)
            for tid in gc_eligible_teachers[b.gc_key]:
                opt_t_iv = model.NewOptionalIntervalVar(
                    s_abs, b.duration, e_abs, is_teacher[(b.gc_key, tid)], f"tiv_{b.idx}_{tid}"
                )
                teacher_intervals[tid].append(opt_t_iv)

        # Hard Constraint 6 (Teacher unavailable windows): prevent assigning teacher to blocked slots
        for tid in gc_eligible_teachers[b.gc_key]:
            u_rows = unavail_by_teacher.get(tid, [])
            if not u_rows:
                continue
            t_bool = is_teacher[(b.gc_key, tid)]
            for d, h in b.valid_slots:
                if _is_teacher_unavailable_at(u_rows, days[d], h, h + b.duration):
                    model.Add(t_bool + slot_vars[(b.idx, d, h)] <= 1)

    # Hard Constraint 1: Apply NoOverlap per group and per room
    for gid, ivs in group_intervals.items():
        model.AddNoOverlap(ivs)

    # Reserve Wednesday activity time on each group's activity room so regular courses can't use it then
    act_abs_start = act_day_idx * 24 + setting.activity_start_hour
    act_dur = max(1, setting.activity_end_hour - setting.activity_start_hour)
    for rid in activity_room_ids_used:
        lock_iv = model.NewIntervalVar(act_abs_start, act_dur, act_abs_start + act_dur, f"act_room_lock_{rid}")
        room_intervals[rid].append(lock_iv)

    for rid, ivs in room_intervals.items():
        model.AddNoOverlap(ivs)

    # Hard Constraint 5 & 1 (Activity teacher rules + Wednesday overlap protection)
    all_activity_blocks = [b for blist in activity_blocks_by_plan.values() for b in blist]
    teacher_activity_bool: Dict[str, cp_model.IntVar] = {}

    for t in teachers:
        tid = t.teacher_id
        t_act_vars = [is_teacher[(b.gc_key, tid)] for b in all_activity_blocks if (b.gc_key, tid) in is_teacher]
        if t_act_vars:
            does_act = model.NewBoolVar(f"does_act_{tid}")
            teacher_activity_bool[tid] = does_act

            if setting.allow_merge_activity_groups:
                # Can teach multiple groups ONLY if they belong to the SAME plan_sheet
                plan_bools = []
                for ps, pblocks in activity_blocks_by_plan.items():
                    p_vars = [is_teacher[(b.gc_key, tid)] for b in pblocks if (b.gc_key, tid) in is_teacher]
                    if p_vars:
                        pb = model.NewBoolVar(f"act_plan_{tid}_{ps}")
                        model.AddMaxEquality(pb, p_vars)
                        plan_bools.append(pb)
                model.Add(sum(plan_bools) <= 1)
                model.AddMaxEquality(does_act, plan_bools)
            else:
                # Strict: each group gets a different teacher on Wednesday 14:00-16:00
                model.Add(sum(t_act_vars) <= 1)
                model.Add(does_act == sum(t_act_vars))

            # Add one optional interval for this teacher at Wed 14:00-16:00 so no regular class overlaps
            act_t_iv = model.NewOptionalIntervalVar(
                act_abs_start, act_dur, act_abs_start + act_dur, does_act, f"t_act_iv_{tid}"
            )
            teacher_intervals[tid].append(act_t_iv)

    for tid, ivs in teacher_intervals.items():
        if ivs:
            model.AddNoOverlap(ivs)

    # Hard Constraint 6: Teacher maximum weekly teaching hours
    teacher_total_hours_vars: Dict[str, cp_model.IntVar] = {}
    for t in teachers:
        tid = t.teacher_id
        terms = []
        for b in blocks:
            if b.block_type != "activity" and (b.gc_key, tid) in is_teacher:
                terms.append(b.duration * is_teacher[(b.gc_key, tid)])
        if tid in teacher_activity_bool:
            # When merged, teaching an activity period counts once (2 hrs) toward weekly teaching load
            terms.append(act_dur * teacher_activity_bool[tid])
        h_var = model.NewIntVar(0, max(t.max_weekly_hours, 0), f"thours_{tid}")
        model.Add(h_var == sum(terms))
        teacher_total_hours_vars[tid] = h_var

    # ------------------------------------------------------------------
    # 3. Soft Constraints (Weighted Objective)
    # ------------------------------------------------------------------
    penalty_terms = []

    # Group blocks by (group_id, course_key) and by group_id
    blocks_by_gc: Dict[Tuple[str, str], List[BlockSpec]] = defaultdict(list)
    blocks_by_group: Dict[str, List[BlockSpec]] = defaultdict(list)
    for b in blocks:
        blocks_by_gc[b.gc_key].append(b)
        blocks_by_group[b.group.group_id].append(b)

    # Soft Constraint 4b: Theory & Practice of same course adjacent on same day (penalize if NOT adjacent)
    if setting.weight_theory_practice_adjacent > 0:
        for gc_key, gc_blocks in blocks_by_gc.items():
            th_blocks = [b for b in gc_blocks if b.block_type == "theory"]
            pr_blocks = [b for b in gc_blocks if b.block_type == "practice"]
            if len(th_blocks) == 1 and pr_blocks:
                th = th_blocks[0]
                adj_options = []
                for pr in pr_blocks:
                    for d in range(num_days):
                        same_d = model.NewBoolVar(f"tp_sd_{th.idx}_{pr.idx}_{d}")
                        model.AddMultiplicationEquality(
                            same_d, [block_day_vars[(th.idx, d)], block_day_vars[(pr.idx, d)]]
                        )
                        # Adjacent in period indices (handles consecutive slots or across lunch)
                        adj_p = model.NewBoolVar(f"tp_adjp_{th.idx}_{pr.idx}_{d}")
                        diff1 = model.NewBoolVar(f"tp_d1_{th.idx}_{pr.idx}_{d}")
                        diff2 = model.NewBoolVar(f"tp_d2_{th.idx}_{pr.idx}_{d}")
                        model.Add(block_end_period[th.idx] + 1 == block_start_period[pr.idx]).OnlyEnforceIf(diff1)
                        model.Add(block_end_period[th.idx] + 1 != block_start_period[pr.idx]).OnlyEnforceIf(diff1.Not())
                        model.Add(block_end_period[pr.idx] + 1 == block_start_period[th.idx]).OnlyEnforceIf(diff2)
                        model.Add(block_end_period[pr.idx] + 1 != block_start_period[th.idx]).OnlyEnforceIf(diff2.Not())
                        model.AddBoolOr([diff1, diff2]).OnlyEnforceIf(adj_p)
                        model.AddImplication(adj_p, same_d)
                        adj_options.append(adj_p)
                if adj_options:
                    is_adj = model.NewBoolVar(f"tp_is_adj_{gc_key[0]}_{gc_key[1]}")
                    model.AddMaxEquality(is_adj, adj_options)
                    not_adj = model.NewIntVar(0, 1, f"tp_not_adj_{gc_key[0]}_{gc_key[1]}")
                    model.Add(not_adj == 1 - is_adj)
                    penalty_terms.append(setting.weight_theory_practice_adjacent * not_adj)

    # Soft Constraint 10: Avoid repeating same course (>1 block of same type or >1 practice block) on same day
    if setting.weight_repeat_day > 0:
        for gc_key, gc_blocks in blocks_by_gc.items():
            pr_blocks = [b for b in gc_blocks if b.block_type == "practice"]
            if len(pr_blocks) > 1:
                for d in range(num_days):
                    cnt_d = sum(block_day_vars[(b.idx, d)] for b in pr_blocks)
                    excess = model.NewIntVar(0, len(pr_blocks), f"rep_{gc_key[0]}_{gc_key[1]}_{d}")
                    model.Add(excess >= cnt_d - 1)
                    penalty_terms.append(setting.weight_repeat_day * excess)

    # Soft Constraint 7: Minimize unnecessary building changes per group per day
    buildings = sorted({r.building for r in rooms})
    if setting.weight_building_change > 0 and len(buildings) > 1:
        for gid, g_blocks in blocks_by_group.items():
            for d in range(num_days):
                bld_used_vars = []
                for bld in buildings:
                    # Collect (block_day_vars[b, d] AND room_vars[b, r]) for rooms in bld
                    on_day_in_bld = []
                    for b in g_blocks:
                        bld_rooms = [rid for rid in b.valid_rooms if room_map[rid].building == bld]
                        if not bld_rooms:
                            continue
                        in_bld = model.NewBoolVar(f"inbld_{b.idx}_{d}_{bld}")
                        # in_bld == 1 iff b is on day d AND chooses a room in bld
                        r_sum = sum(room_vars[(b.idx, rid)] for rid in bld_rooms)
                        model.Add(r_sum + block_day_vars[(b.idx, d)] == 2).OnlyEnforceIf(in_bld)
                        model.Add(r_sum + block_day_vars[(b.idx, d)] <= 1).OnlyEnforceIf(in_bld.Not())
                        on_day_in_bld.append(in_bld)
                    if on_day_in_bld:
                        ub = model.NewBoolVar(f"ubld_{gid}_{d}_{bld}")
                        model.AddMaxEquality(ub, on_day_in_bld)
                        bld_used_vars.append(ub)
                if len(bld_used_vars) > 1:
                    excess_bld = model.NewIntVar(0, len(bld_used_vars), f"exbld_{gid}_{d}")
                    model.Add(excess_bld >= sum(bld_used_vars) - 1)
                    penalty_terms.append(setting.weight_building_change * excess_bld)

    # Soft Constraint 8: Minimize student schedule gaps (excluding lunch break) + Morning-first compaction
    if setting.weight_student_gaps > 0 and daily_hours:
        num_p = len(daily_hours)
        for gid, g_blocks in blocks_by_group.items():
            daily_hour_vars = []
            for d in range(num_days):
                day_active_hours = sum(b.duration * block_day_vars[(b.idx, d)] for b in g_blocks)
                dh_var = model.NewIntVar(0, num_p, f"dh_{gid}_{d}")
                model.Add(dh_var == day_active_hours)
                daily_hour_vars.append(dh_var)

                has_class = model.NewBoolVar(f"hascls_{gid}_{d}")
                model.AddMaxEquality(has_class, [block_day_vars[(b.idx, d)] for b in g_blocks])

                eff_starts = []
                eff_ends = []
                for b in g_blocks:
                    dv = block_day_vars[(b.idx, d)]
                    es = model.NewIntVar(0, num_p - 1, f"es_{b.idx}_{d}")
                    ee = model.NewIntVar(0, num_p - 1, f"ee_{b.idx}_{d}")
                    model.Add(es == block_start_period[b.idx]).OnlyEnforceIf(dv)
                    model.Add(es == num_p - 1).OnlyEnforceIf(dv.Not())
                    model.Add(ee == block_end_period[b.idx]).OnlyEnforceIf(dv)
                    model.Add(ee == 0).OnlyEnforceIf(dv.Not())
                    eff_starts.append(es)
                    eff_ends.append(ee)

                min_p = model.NewIntVar(0, num_p - 1, f"minp_{gid}_{d}")
                max_p = model.NewIntVar(0, num_p - 1, f"maxp_{gid}_{d}")
                model.AddMinEquality(min_p, eff_starts)
                model.AddMaxEquality(max_p, eff_ends)

                # Exact idle gap hours between first and last class of the day (excluding lunch)
                gap_var = model.NewIntVar(0, num_p, f"gap_{gid}_{d}")
                model.Add(gap_var == max_p - min_p + 1 - day_active_hours).OnlyEnforceIf(has_class)
                model.Add(gap_var == 0).OnlyEnforceIf(has_class.Not())

                # Pull afternoon-only classes into empty morning slots (08:00 start => min_p == 0)
                morning_delay = model.NewIntVar(0, num_p - 1, f"mdel_{gid}_{d}")
                model.Add(morning_delay == min_p).OnlyEnforceIf(has_class)
                model.Add(morning_delay == 0).OnlyEnforceIf(has_class.Not())

                # Compact daily end time earlier when possible
                day_finish = model.NewIntVar(0, num_p - 1, f"dfin_{gid}_{d}")
                model.Add(day_finish == max_p).OnlyEnforceIf(has_class)
                model.Add(day_finish == 0).OnlyEnforceIf(has_class.Not())

                penalty_terms.append((setting.weight_student_gaps * 10) * gap_var)
                penalty_terms.append((setting.weight_student_gaps * 3) * morning_delay)
                penalty_terms.append(setting.weight_student_gaps * day_finish)

            # Gentle daily workload balance across the week (avoid e.g. 8-hr day + 3-hr day)
            if len(daily_hour_vars) > 1:
                g_dmin = model.NewIntVar(0, num_p, f"gdmin_{gid}")
                g_dmax = model.NewIntVar(0, num_p, f"gdmax_{gid}")
                model.AddMinEquality(g_dmin, daily_hour_vars)
                model.AddMaxEquality(g_dmax, daily_hour_vars)
                g_spread = model.NewIntVar(0, num_p, f"gdspread_{gid}")
                model.Add(g_spread == g_dmax - g_dmin)
                penalty_terms.append(max(1, setting.weight_student_gaps // 2) * g_spread)

    # Soft Constraint 9: Balance teacher teaching load within each department
    if setting.weight_teacher_balance > 0:
        teachers_by_dept: Dict[str, List[Teacher]] = defaultdict(list)
        for t in teachers:
            teachers_by_dept[t.department].append(t)
        for dept, dept_teachers in teachers_by_dept.items():
            if len(dept_teachers) < 2:
                continue
            h_vars = [teacher_total_hours_vars[t.teacher_id] for t in dept_teachers]
            max_cap = max(t.max_weekly_hours for t in dept_teachers)
            d_min = model.NewIntVar(0, max_cap, f"dmin_{dept}")
            d_max = model.NewIntVar(0, max_cap, f"dmax_{dept}")
            model.AddMinEquality(d_min, h_vars)
            model.AddMaxEquality(d_max, h_vars)
            spread = model.NewIntVar(0, max_cap, f"dspread_{dept}")
            model.Add(spread == d_max - d_min)
            penalty_terms.append(setting.weight_teacher_balance * spread)

    if penalty_terms:
        model.Minimize(sum(penalty_terms))

    # ------------------------------------------------------------------
    # 4. Solve
    # ------------------------------------------------------------------
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(limit)
    default_workers = 2 if os.getenv("PORT") else 4
    solver.parameters.num_search_workers = int(os.getenv("SOLVER_WORKERS", str(default_workers)))

    if on_progress:
        on_progress({"phase": "solving", "message": f"กำลังคำนวณตารางด้วย CP-SAT (จำกัดเวลา {limit} วินาที)..."})

    cb = _ProgressCallback(on_progress)
    status = solver.Solve(model, cb)
    elapsed = round(time.time() - t_start, 2)

    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        status_str = "optimal" if status == cp_model.OPTIMAL else "feasible"
        run = ScheduleRun(
            semester=semester,
            academic_year=academic_year,
            status=status_str,
            solve_time_sec=elapsed,
            objective_score=float(solver.ObjectiveValue()) if penalty_terms else 0.0,
            message=f"จัดตารางสำเร็จ ({status_str}) ใน {elapsed} วินาที — เงื่อนไขบังคับผ่านทั้งหมด",
            hard_constraints_passed=True,
        )
        db.add(run)
        db.flush()

        saved_blocks: List[ScheduleBlock] = []
        for b in blocks:
            chosen_tid = next(
                tid for tid in gc_eligible_teachers[b.gc_key] if solver.Value(is_teacher[(b.gc_key, tid)]) == 1
            )
            chosen_rid = next(rid for rid in b.valid_rooms if solver.Value(room_vars[(b.idx, rid)]) == 1)
            chosen_day, chosen_hour = next(
                (d, h) for (d, h) in b.valid_slots if solver.Value(slot_vars[(b.idx, d, h)]) == 1
            )
            saved_blocks.append(
                ScheduleBlock(
                    run_id=run.id,
                    group_id=b.group.group_id,
                    course_key=b.plan_row.course_key,
                    teacher_id=chosen_tid,
                    room_id=chosen_rid,
                    day_index=chosen_day,
                    start_hour=chosen_hour,
                    duration=b.duration,
                    block_type=b.block_type,
                    category=b.plan_row.category,
                )
            )
        db.add_all(saved_blocks)
        db.commit()
        db.refresh(run)
        return run

    # Infeasible or timeout
    diag = (
        "ไม่พบตารางที่สอดคล้องกับเงื่อนไขบังคับทั้งหมดภายในเวลาที่กำหนด "
        "แนะนำ: 1) เพิ่มเวลาคำนวณสูงสุด (Solver Time Limit) "
        "2) เพิ่มชั่วโมงสอนสูงสุดของครูหรือลดช่วงเวลาไม่ว่าง "
        "3) เปิดใช้งาน 'อนุญาตรวมกลุ่มกิจกรรม' หรือเพิ่มห้องเรียนใน course_rooms.csv"
    )
    run = ScheduleRun(
        semester=semester,
        academic_year=academic_year,
        status="infeasible" if status == cp_model.INFEASIBLE else "failed",
        solve_time_sec=elapsed,
        message=diag,
        hard_constraints_passed=False,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run
