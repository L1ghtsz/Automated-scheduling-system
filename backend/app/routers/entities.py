from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import (
    Course,
    Room,
    ScheduleRun,
    StudentGroup,
    StudyPlan,
    Teacher,
    TeacherUnavailable,
)
from ..schemas import (
    CourseSchema,
    RoomSchema,
    StudentGroupSchema,
    TeacherSchema,
    TeacherUnavailableCreate,
    TeacherUnavailableSchema,
    TeacherUpdate,
)

router = APIRouter(prefix="/api", tags=["Master Data"])


@router.get("/dashboard/summary")
def dashboard_summary(db: Session = Depends(get_db)):
    latest_run = db.query(ScheduleRun).order_by(ScheduleRun.id.desc()).first()
    terms = (
        db.query(StudyPlan.semester, StudyPlan.academic_year)
        .distinct()
        .order_by(StudyPlan.academic_year.desc(), StudyPlan.semester.desc())
        .all()
    )
    groups_by_year: dict = {}
    for (yr,) in db.query(StudentGroup.vocational_year).all():
        key = str(yr).strip()
        groups_by_year[key] = groups_by_year.get(key, 0) + 1
    return {
        "teachers_count": db.query(Teacher).count(),
        "courses_count": db.query(Course).count(),
        "rooms_count": db.query(Room).count(),
        "groups_count": db.query(StudentGroup).count(),
        "groups_by_year": dict(sorted(groups_by_year.items())),
        "study_plans_count": db.query(StudyPlan).count(),
        "available_terms": [{"semester": s, "academic_year": y} for s, y in terms],
        "latest_run": {
            "id": latest_run.id,
            "semester": latest_run.semester,
            "academic_year": latest_run.academic_year,
            "status": latest_run.status,
            "solve_time_sec": latest_run.solve_time_sec,
            "hard_constraints_passed": latest_run.hard_constraints_passed,
            "created_at": latest_run.created_at,
        }
        if latest_run
        else None,
    }


@router.get("/teachers", response_model=List[TeacherSchema])
def list_teachers(db: Session = Depends(get_db)):
    return db.query(Teacher).order_by(Teacher.teacher_id).all()


@router.put("/teachers/{teacher_id}", response_model=TeacherSchema)
def update_teacher(teacher_id: str, payload: TeacherUpdate, db: Session = Depends(get_db)):
    t = db.query(Teacher).filter(Teacher.teacher_id == teacher_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="ไม่พบข้อมูลครู")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(t, k, v)
    db.commit()
    db.refresh(t)
    return t


@router.get("/teachers/unavailable", response_model=List[TeacherUnavailableSchema])
def list_unavailable(db: Session = Depends(get_db)):
    return db.query(TeacherUnavailable).order_by(TeacherUnavailable.id).all()


@router.post("/teachers/unavailable", response_model=TeacherUnavailableSchema)
def create_unavailable(payload: TeacherUnavailableCreate, db: Session = Depends(get_db)):
    t = db.query(Teacher).filter(Teacher.teacher_id == payload.teacher_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="ไม่พบรหัสครู")
    obj = TeacherUnavailable(**payload.model_dump())
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@router.delete("/teachers/unavailable/{item_id}")
def delete_unavailable(item_id: int, db: Session = Depends(get_db)):
    obj = db.query(TeacherUnavailable).filter(TeacherUnavailable.id == item_id).first()
    if not obj:
        raise HTTPException(status_code=404, detail="ไม่พบรายการเวลาไม่ว่าง")
    db.delete(obj)
    db.commit()
    return {"deleted": True}


@router.get("/courses", response_model=List[CourseSchema])
def list_courses(db: Session = Depends(get_db)):
    return db.query(Course).order_by(Course.course_key).all()


@router.get("/study-plans")
def list_study_plans(semester: str = "", academic_year: str = "", db: Session = Depends(get_db)):
    q = db.query(StudyPlan)
    if semester:
        q = q.filter(StudyPlan.semester == semester)
    if academic_year:
        q = q.filter(StudyPlan.academic_year == academic_year)
    rows = q.order_by(StudyPlan.plan_sheet, StudyPlan.plan_course_code).all()
    return [
        {
            "id": r.id,
            "plan_sheet": r.plan_sheet,
            "major": r.major,
            "vocational_year": r.vocational_year,
            "semester": r.semester,
            "academic_year": r.academic_year,
            "course_key": r.course_key,
            "plan_course_code": r.plan_course_code,
            "course_name": r.course_name,
            "category": r.category,
            "theory_hours": r.theory_hours,
            "practice_hours": r.practice_hours,
            "credits": r.credits,
        }
        for r in rows
    ]


@router.get("/rooms", response_model=List[RoomSchema])
def list_rooms(db: Session = Depends(get_db)):
    return db.query(Room).order_by(Room.building, Room.room_id).all()


@router.get("/groups", response_model=List[StudentGroupSchema])
def list_groups(db: Session = Depends(get_db)):
    return db.query(StudentGroup).order_by(StudentGroup.group_id).all()
