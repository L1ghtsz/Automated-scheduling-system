from datetime import datetime
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from .database import Base


class Teacher(Base):
    __tablename__ = "teachers"

    teacher_id = Column(String(64), primary_key=True, index=True)
    full_name = Column(String(255), nullable=False)
    department = Column(String(255), nullable=False, index=True)
    main_group = Column(String(255), nullable=True, default="")
    teachable_count = Column(Integer, nullable=False, default=0)
    max_weekly_hours = Column(Integer, nullable=False, default=20)

    courses = relationship("TeacherCourse", back_populates="teacher", cascade="all, delete-orphan")
    unavailable_slots = relationship(
        "TeacherUnavailable", back_populates="teacher", cascade="all, delete-orphan"
    )


class Course(Base):
    __tablename__ = "courses"

    course_key = Column(String(128), primary_key=True, index=True)
    plan_course_code = Column(String(64), nullable=False)
    course_name = Column(String(255), nullable=False)
    category = Column(String(128), nullable=False, index=True)
    theory_hours = Column(Integer, nullable=False, default=0)
    practice_hours = Column(Integer, nullable=False, default=0)
    credits = Column(Float, nullable=False, default=0.0)
    source_sheets = Column(JSON, nullable=False, default=list)
    legacy_code = Column(String(128), nullable=True, default="")

    study_plans = relationship("StudyPlan", back_populates="course", cascade="all, delete-orphan")
    eligible_teachers = relationship("TeacherCourse", back_populates="course", cascade="all, delete-orphan")
    eligible_rooms = relationship("CourseRoom", back_populates="course", cascade="all, delete-orphan")


class StudyPlan(Base):
    __tablename__ = "study_plans"

    id = Column(Integer, primary_key=True, autoincrement=True)
    plan_sheet = Column(String(128), nullable=False, index=True)
    major = Column(String(255), nullable=False)
    vocational_year = Column(String(64), nullable=False)
    semester = Column(String(32), nullable=False, index=True)
    academic_year = Column(String(32), nullable=False, index=True)
    course_key = Column(String(128), ForeignKey("courses.course_key", ondelete="CASCADE"), nullable=False, index=True)
    plan_course_code = Column(String(64), nullable=False)
    course_name = Column(String(255), nullable=False)
    category = Column(String(128), nullable=False)
    theory_hours = Column(Integer, nullable=False, default=0)
    practice_hours = Column(Integer, nullable=False, default=0)
    credits = Column(Float, nullable=False, default=0.0)

    course = relationship("Course", back_populates="study_plans")


class Room(Base):
    __tablename__ = "rooms"

    room_id = Column(String(64), primary_key=True, index=True)
    room_name = Column(String(255), nullable=False)
    caretaker_dept = Column(String(255), nullable=True, default="")
    building = Column(String(255), nullable=False, index=True)
    room_type = Column(String(128), nullable=False, index=True)
    capacity = Column(Integer, nullable=False, default=0)
    equipment = Column(Text, nullable=True, default="")

    course_rooms = relationship("CourseRoom", back_populates="room", cascade="all, delete-orphan")


class StudentGroup(Base):
    __tablename__ = "student_groups"

    group_id = Column(String(64), primary_key=True, index=True)
    major = Column(String(255), nullable=False)
    vocational_year = Column(String(64), nullable=False)
    group_no = Column(String(32), nullable=False)
    student_count = Column(Integer, nullable=False, default=0)
    plan_sheet = Column(String(128), nullable=False, index=True)
    activity_room_id = Column(String(64), ForeignKey("rooms.room_id", ondelete="RESTRICT"), nullable=False)


class TeacherCourse(Base):
    __tablename__ = "teacher_courses"

    id = Column(Integer, primary_key=True, autoincrement=True)
    teacher_id = Column(String(64), ForeignKey("teachers.teacher_id", ondelete="CASCADE"), nullable=False, index=True)
    teacher_name = Column(String(255), nullable=True, default="")
    department = Column(String(255), nullable=True, default="")
    course_key = Column(String(128), ForeignKey("courses.course_key", ondelete="CASCADE"), nullable=False, index=True)
    plan_course_code = Column(String(64), nullable=True, default="")
    course_name = Column(String(255), nullable=True, default="")
    eligible_plans = Column(JSON, nullable=False, default=list)
    legacy_code = Column(String(128), nullable=True, default="")

    teacher = relationship("Teacher", back_populates="courses")
    course = relationship("Course", back_populates="eligible_teachers")


class CourseRoom(Base):
    __tablename__ = "course_rooms"

    id = Column(Integer, primary_key=True, autoincrement=True)
    course_key = Column(String(128), ForeignKey("courses.course_key", ondelete="CASCADE"), nullable=False, index=True)
    plan_course_code = Column(String(64), nullable=True, default="")
    course_name = Column(String(255), nullable=True, default="")
    room_id = Column(String(64), ForeignKey("rooms.room_id", ondelete="CASCADE"), nullable=False, index=True)
    room_name = Column(String(255), nullable=True, default="")
    legacy_code = Column(String(128), nullable=True, default="")

    course = relationship("Course", back_populates="eligible_rooms")
    room = relationship("Room", back_populates="course_rooms")


class TeacherUnavailable(Base):
    __tablename__ = "teacher_unavailable"

    id = Column(Integer, primary_key=True, autoincrement=True)
    teacher_id = Column(String(64), ForeignKey("teachers.teacher_id", ondelete="CASCADE"), nullable=False, index=True)
    day_of_week = Column(String(32), nullable=False)
    start_time = Column(String(16), nullable=False)
    end_time = Column(String(16), nullable=False)

    teacher = relationship("Teacher", back_populates="unavailable_slots")


class SystemSetting(Base):
    __tablename__ = "system_settings"

    id = Column(Integer, primary_key=True, default=1)
    days = Column(JSON, nullable=False, default=lambda: ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์"])
    start_hour = Column(Integer, nullable=False, default=8)
    end_hour = Column(Integer, nullable=False, default=17)
    lunch_start_hour = Column(Integer, nullable=False, default=12)
    lunch_end_hour = Column(Integer, nullable=False, default=13)
    default_max_teacher_hours = Column(Integer, nullable=False, default=20)
    practice_6hr_split = Column(String(16), nullable=False, default="3+3")  # "3+3" or "6"
    allow_merge_activity_groups = Column(Boolean, nullable=False, default=False)
    activity_day = Column(String(32), nullable=False, default="พุธ")
    activity_start_hour = Column(Integer, nullable=False, default=14)
    activity_end_hour = Column(Integer, nullable=False, default=16)
    solver_time_limit_sec = Column(Integer, nullable=False, default=300)
    # Soft constraint weights (7-10 + theory-practice adjacency)
    weight_building_change = Column(Integer, nullable=False, default=15)
    weight_student_gaps = Column(Integer, nullable=False, default=20)
    weight_teacher_balance = Column(Integer, nullable=False, default=10)
    weight_repeat_day = Column(Integer, nullable=False, default=12)
    weight_theory_practice_adjacent = Column(Integer, nullable=False, default=18)


class ScheduleRun(Base):
    __tablename__ = "schedule_runs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    semester = Column(String(32), nullable=False)
    academic_year = Column(String(32), nullable=False)
    status = Column(String(32), nullable=False, default="pending")  # optimal, feasible, infeasible, failed
    solve_time_sec = Column(Float, nullable=False, default=0.0)
    objective_score = Column(Float, nullable=True)
    message = Column(Text, nullable=True, default="")
    hard_constraints_passed = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    blocks = relationship("ScheduleBlock", back_populates="run", cascade="all, delete-orphan")


class ScheduleBlock(Base):
    __tablename__ = "schedule_blocks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(Integer, ForeignKey("schedule_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    group_id = Column(String(64), ForeignKey("student_groups.group_id", ondelete="CASCADE"), nullable=False, index=True)
    course_key = Column(String(128), ForeignKey("courses.course_key", ondelete="CASCADE"), nullable=False, index=True)
    teacher_id = Column(String(64), ForeignKey("teachers.teacher_id", ondelete="CASCADE"), nullable=False, index=True)
    room_id = Column(String(64), ForeignKey("rooms.room_id", ondelete="CASCADE"), nullable=False, index=True)
    day_index = Column(Integer, nullable=False)  # 0=Mon .. 4=Fri
    start_hour = Column(Integer, nullable=False)  # e.g., 8..16
    duration = Column(Integer, nullable=False)  # hours (1..6)
    block_type = Column(String(32), nullable=False)  # theory, practice, activity
    category = Column(String(128), nullable=False, default="")

    run = relationship("ScheduleRun", back_populates="blocks")


class NotificationLog(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, autoincrement=True)
    level = Column(String(16), nullable=False)  # error, warning, success, info
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    remedy = Column(Text, nullable=True, default="")
    is_read = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
