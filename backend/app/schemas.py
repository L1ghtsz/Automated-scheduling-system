from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ValidationIssue(BaseModel):
    file: str
    row: Optional[int] = None
    severity: str = "error"  # error | warning
    message: str
    remedy: str = ""


class FileValidationStatus(BaseModel):
    file_key: str
    filename: str
    status: str  # complete | missing | error
    row_count: int = 0
    preview_columns: List[str] = []
    preview_rows: List[Dict[str, Any]] = []
    issues: List[ValidationIssue] = []


class ImportValidationResponse(BaseModel):
    valid: bool
    files: List[FileValidationStatus]
    issues: List[ValidationIssue]
    summary: Dict[str, int] = {}


class TeacherSchema(BaseModel):
    teacher_id: str
    full_name: str
    department: str
    main_group: str = ""
    teachable_count: int = 0
    max_weekly_hours: int = 20

    class Config:
        from_attributes = True


class TeacherUpdate(BaseModel):
    full_name: Optional[str] = None
    department: Optional[str] = None
    main_group: Optional[str] = None
    max_weekly_hours: Optional[int] = None


class TeacherUnavailableCreate(BaseModel):
    teacher_id: str
    day_of_week: str
    start_time: str
    end_time: str


class TeacherUnavailableSchema(TeacherUnavailableCreate):
    id: int

    class Config:
        from_attributes = True


class CourseSchema(BaseModel):
    course_key: str
    plan_course_code: str
    course_name: str
    category: str
    theory_hours: int
    practice_hours: int
    credits: float
    source_sheets: List[str] = []
    legacy_code: str = ""

    class Config:
        from_attributes = True


class RoomSchema(BaseModel):
    room_id: str
    room_name: str
    caretaker_dept: str = ""
    building: str
    room_type: str
    capacity: int
    equipment: str = ""

    class Config:
        from_attributes = True


class StudentGroupSchema(BaseModel):
    group_id: str
    major: str
    vocational_year: str
    group_no: str
    student_count: int
    plan_sheet: str
    activity_room_id: str

    class Config:
        from_attributes = True


class SystemSettingSchema(BaseModel):
    days: List[str] = ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์"]
    start_hour: int = 8
    end_hour: int = 17
    lunch_start_hour: int = 12
    lunch_end_hour: int = 13
    default_max_teacher_hours: int = 20
    practice_6hr_split: str = "3+3"
    allow_merge_activity_groups: bool = False
    activity_day: str = "พุธ"
    activity_start_hour: int = 14
    activity_end_hour: int = 16
    solver_time_limit_sec: int = 60 
    weight_building_change: int = 15
    weight_student_gaps: int = 20
    weight_teacher_balance: int = 10
    weight_repeat_day: int = 12
    weight_theory_practice_adjacent: int = 18

    class Config:
        from_attributes = True


class FeasibilityCheckItem(BaseModel):
    passed: bool
    code: str
    title: str
    detail: str
    remedy: str = ""


class FeasibilityReport(BaseModel):
    feasible: bool
    semester: str
    academic_year: str
    checks: List[FeasibilityCheckItem]
    stats: Dict[str, Any] = {}


class ScheduleRunRequest(BaseModel):
    semester: str = "2"
    academic_year: str = "2569"
    time_limit_sec: Optional[int] = None


class ScheduleBlockOut(BaseModel):
    id: int
    run_id: int
    group_id: str
    group_label: str = ""
    course_key: str
    plan_course_code: str = ""
    course_name: str = ""
    teacher_id: str
    teacher_name: str = ""
    room_id: str
    room_name: str = ""
    building: str = ""
    day_index: int
    day_name: str = ""
    start_hour: int
    duration: int
    block_type: str
    category: str

    class Config:
        from_attributes = True


class MoveBlockRequest(BaseModel):
    day_index: int = Field(..., ge=0, le=6)
    start_hour: int = Field(..., ge=0, le=23)
    room_id: Optional[str] = None
    teacher_id: Optional[str] = None


class MoveBlockResponse(BaseModel):
    success: bool
    violations: List[ValidationIssue] = []
    block: Optional[ScheduleBlockOut] = None


class NotificationOut(BaseModel):
    id: int
    level: str
    title: str
    message: str
    remedy: str = ""
    is_read: bool
    created_at: datetime

    class Config:
        from_attributes = True
