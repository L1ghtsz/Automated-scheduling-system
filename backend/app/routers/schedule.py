import threading
import uuid
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from ..database import SessionLocal, get_db
from ..models import (
    Course,
    NotificationLog,
    Room,
    ScheduleBlock,
    ScheduleRun,
    StudentGroup,
    SystemSetting,
    Teacher,
)
from ..schemas import (
    FeasibilityReport,
    MoveBlockRequest,
    MoveBlockResponse,
    ScheduleBlockOut,
    ScheduleRunRequest,
)
from ..services.csv_exporter import export_schedule_csv, export_schedule_excel
from ..services.feasibility import get_or_create_settings, run_feasibility_check
from ..services.manual_validator import validate_block_move
from ..services.pdf_exporter import export_schedule_pdf
from ..services.scheduler_cpsat import solve_schedule

router = APIRouter(prefix="/api/schedule", tags=["Scheduling"])

# In-memory job tracker for live progress polling
_JOBS: Dict[str, Dict[str, Any]] = {}


def _enrich_blocks(db: Session, blocks: List[ScheduleBlock]) -> List[ScheduleBlockOut]:
    setting: SystemSetting = get_or_create_settings(db)
    days = setting.days or ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์"]
    courses = {c.course_key: c for c in db.query(Course).all()}
    teachers = {t.teacher_id: t for t in db.query(Teacher).all()}
    rooms = {r.room_id: r for r in db.query(Room).all()}
    groups = {g.group_id: g for g in db.query(StudentGroup).all()}

    out: List[ScheduleBlockOut] = []
    for b in blocks:
        c = courses.get(b.course_key)
        t = teachers.get(b.teacher_id)
        r = rooms.get(b.room_id)
        g = groups.get(b.group_id)
        if g:
            yr = str(g.vocational_year).strip()
            lvl = yr if ("ปวช" in yr or "ปวส" in yr) else f"ปวช.{yr}"
            g_label = f"{g.major} {lvl} กลุ่ม {g.group_no}"
        else:
            g_label = b.group_id
        out.append(
            ScheduleBlockOut(
                id=b.id,
                run_id=b.run_id,
                group_id=b.group_id,
                group_label=g_label,
                course_key=b.course_key,
                plan_course_code=c.plan_course_code if c else "",
                course_name=c.course_name if c else b.course_key,
                teacher_id=b.teacher_id,
                teacher_name=t.full_name if t else b.teacher_id,
                room_id=b.room_id,
                room_name=r.room_name if r else b.room_id,
                building=r.building if r else "",
                day_index=b.day_index,
                day_name=days[b.day_index] if 0 <= b.day_index < len(days) else str(b.day_index),
                start_hour=b.start_hour,
                duration=b.duration,
                block_type=b.block_type,
                category=b.category,
            )
        )
    return out


@router.get("/feasibility", response_model=FeasibilityReport)
def check_feasibility(
    semester: str = Query("2"),
    academic_year: str = Query("2569"),
    db: Session = Depends(get_db),
):
    return run_feasibility_check(db, semester, academic_year)


@router.post("/run")
def start_schedule_job(payload: ScheduleRunRequest):
    job_id = str(uuid.uuid4())
    _JOBS[job_id] = {
        "job_id": job_id,
        "status": "running",
        "phase": "starting",
        "solutions_found": 0,
        "elapsed_sec": 0.0,
        "message": "กำลังเริ่มต้นการจัดตาราง...",
        "run_id": None,
        "run_status": None,
    }

    def _worker():
        db = SessionLocal()
        try:
            def _on_prog(info: Dict[str, Any]):
                _JOBS[job_id].update(info)

            run = solve_schedule(
                db,
                semester=payload.semester,
                academic_year=payload.academic_year,
                time_limit_sec=payload.time_limit_sec,
                on_progress=_on_prog,
            )
            level = "success" if run.status in ("optimal", "feasible") else "error"
            db.add(
                NotificationLog(
                    level=level,
                    title="ผลการจัดตารางอัตโนมัติ",
                    message=run.message or run.status,
                    remedy="" if level == "success" else "ตรวจสอบเงื่อนไขที่ขัดแย้งในหน้าตั้งค่าเงื่อนไขหรือรายงาน",
                )
            )
            db.commit()
            _JOBS[job_id].update(
                {
                    "status": "completed",
                    "phase": "done",
                    "run_id": run.id,
                    "run_status": run.status,
                    "solve_time_sec": run.solve_time_sec,
                    "objective_score": run.objective_score,
                    "message": run.message,
                }
            )
        except Exception as exc:
            _JOBS[job_id].update({"status": "error", "phase": "error", "message": str(exc)})
        finally:
            db.close()

    threading.Thread(target=_worker, daemon=True).start()
    return {"job_id": job_id}


@router.get("/jobs/{job_id}")
def get_job_status(job_id: str):
    job = _JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.post("/run-sync")
def run_schedule_sync(payload: ScheduleRunRequest, db: Session = Depends(get_db)):
    run = solve_schedule(
        db,
        semester=payload.semester,
        academic_year=payload.academic_year,
        time_limit_sec=payload.time_limit_sec,
    )
    return {
        "id": run.id,
        "semester": run.semester,
        "academic_year": run.academic_year,
        "status": run.status,
        "solve_time_sec": run.solve_time_sec,
        "objective_score": run.objective_score,
        "hard_constraints_passed": run.hard_constraints_passed,
        "message": run.message,
    }


@router.get("/runs")
def list_runs(db: Session = Depends(get_db)):
    runs = db.query(ScheduleRun).order_by(ScheduleRun.id.desc()).all()
    return [
        {
            "id": r.id,
            "semester": r.semester,
            "academic_year": r.academic_year,
            "status": r.status,
            "solve_time_sec": r.solve_time_sec,
            "objective_score": r.objective_score,
            "hard_constraints_passed": r.hard_constraints_passed,
            "message": r.message,
            "created_at": r.created_at,
        }
        for r in runs
    ]


@router.delete("/runs/{run_id}")
def delete_run(run_id: int, db: Session = Depends(get_db)):
    run = db.query(ScheduleRun).filter(ScheduleRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="ไม่พบรอบตารางสอนที่ต้องการลบ")
    db.delete(run)
    db.commit()
    return {"deleted": True, "run_id": run_id}


@router.get("/runs/{run_id}/blocks", response_model=List[ScheduleBlockOut])
def get_run_blocks(run_id: int, db: Session = Depends(get_db)):
    blocks = (
        db.query(ScheduleBlock)
        .filter(ScheduleBlock.run_id == run_id)
        .order_by(ScheduleBlock.day_index, ScheduleBlock.start_hour)
        .all()
    )
    return _enrich_blocks(db, blocks)


@router.put("/blocks/{block_id}/move", response_model=MoveBlockResponse)
def move_block(block_id: int, payload: MoveBlockRequest, db: Session = Depends(get_db)):
    violations = validate_block_move(
        db,
        block_id=block_id,
        new_day_index=payload.day_index,
        new_start_hour=payload.start_hour,
        new_room_id=payload.room_id,
        new_teacher_id=payload.teacher_id,
    )
    if violations:
        db.add(
            NotificationLog(
                level="error",
                title="ไม่สามารถย้ายคาบเรียนได้ (ฝ่าฝืนเงื่อนไขบังคับ)",
                message=violations[0].message,
                remedy=violations[0].remedy,
            )
        )
        db.commit()
        return MoveBlockResponse(success=False, violations=violations, block=None)

    block = db.query(ScheduleBlock).filter(ScheduleBlock.id == block_id).first()
    block.day_index = payload.day_index
    block.start_hour = payload.start_hour
    if payload.room_id:
        block.room_id = payload.room_id
    if payload.teacher_id:
        block.teacher_id = payload.teacher_id
    db.commit()
    db.refresh(block)
    enriched = _enrich_blocks(db, [block])[0]
    return MoveBlockResponse(success=True, violations=[], block=enriched)


@router.get("/runs/{run_id}/export/pdf")
def export_pdf(
    run_id: int,
    view_type: str = Query("group"),
    target_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    pdf_bytes = export_schedule_pdf(db, run_id=run_id, view_type=view_type, target_id=target_id)
    fname = f"timetable_{view_type}_{target_id or 'all'}_run{run_id}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.get("/runs/{run_id}/export/excel")
def export_excel(run_id: int, db: Session = Depends(get_db)):
    data = export_schedule_excel(db, run_id=run_id)
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="timetable_run{run_id}.xlsx"'},
    )


@router.get("/runs/{run_id}/export/csv")
def export_csv(run_id: int, db: Session = Depends(get_db)):
    data = export_schedule_csv(db, run_id=run_id)
    return Response(
        content=data,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="timetable_run{run_id}.csv"'},
    )
