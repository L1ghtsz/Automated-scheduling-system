import io
import csv
from typing import Any, Dict, List, Optional, Set, Tuple
import pandas as pd
from sqlalchemy.orm import Session

from ..config import settings
from ..models import (
    Course,
    CourseRoom,
    Room,
    StudentGroup,
    StudyPlan,
    Teacher,
    TeacherCourse,
    TeacherUnavailable,
)
from ..schemas import FileValidationStatus, ImportValidationResponse, ValidationIssue
from .plan_matching import split_comma_list, teacher_matches_group_plan


# Exact column names required by user specification (note en-dash '–' U+2013 in ชื่อ–นามสกุลครู (สมมติ))
TEACHER_NAME_COL = "ชื่อ–นามสกุลครู (สมมติ)"

REQUIRED_FILES = [
    "teachers",
    "teacher_courses",
    "courses",
    "study_plans",
    "student_groups",
    "rooms",
    "course_rooms",
]

OPTIONAL_FILES = [
    "teacher_settings",
    "teacher_unavailable",
]

CSV_SPECS: Dict[str, Dict[str, Any]] = {
    "teachers": {
        "filename": "teachers.csv",
        "required": True,
        "columns": [
            "รหัสครู",
            TEACHER_NAME_COL,
            "แผนกวิชา",
            "กลุ่มวิชาหลัก / วิชาเฉพาะ",
            "จำนวนวิชาที่สอนได้",
        ],
        "non_empty": ["รหัสครู", TEACHER_NAME_COL, "แผนกวิชา"],
        "int_cols": ["จำนวนวิชาที่สอนได้"],
        "float_cols": [],
        "pk": "รหัสครู",
    },
    "teacher_courses": {
        "filename": "teacher_courses.csv",
        "required": True,
        "columns": [
            "รหัสครู",
            TEACHER_NAME_COL,
            "แผนกวิชา",
            "คีย์รายวิชา",
            "รหัสวิชาตามแผน",
            "รายวิชา",
            "แผนที่สอนได้",
            "รหัสวิชาเดิมในไฟล์ต้นทาง",
        ],
        "non_empty": ["รหัสครู", "คีย์รายวิชา", "แผนที่สอนได้"],
        "int_cols": [],
        "float_cols": [],
        "pk": None,
    },
    "courses": {
        "filename": "courses.csv",
        "required": True,
        "columns": [
            "คีย์รายวิชา",
            "รหัสวิชาตามแผน",
            "รายวิชา",
            "หมวดวิชา",
            "ทฤษฎี (ชม./สัปดาห์)",
            "ปฏิบัติ (ชม./สัปดาห์)",
            "หน่วยกิต",
            "แผ่นงานต้นทาง",
            "รหัสวิชาเดิมในไฟล์ต้นทาง",
        ],
        "non_empty": ["คีย์รายวิชา", "รหัสวิชาตามแผน", "รายวิชา", "หมวดวิชา"],
        "int_cols": ["ทฤษฎี (ชม./สัปดาห์)", "ปฏิบัติ (ชม./สัปดาห์)"],
        "float_cols": ["หน่วยกิต"],
        "pk": "คีย์รายวิชา",
    },
    "study_plans": {
        "filename": "study_plans.csv",
        "required": True,
        "columns": [
            "แผ่นงานแผนการเรียน",
            "สาขาวิชา",
            "ชั้นปี ปวช.",
            "ภาคเรียน",
            "ปีการศึกษา",
            "คีย์รายวิชา",
            "รหัสวิชาตามแผน",
            "รายวิชา",
            "หมวดวิชา",
            "ทฤษฎี (ชม./สัปดาห์)",
            "ปฏิบัติ (ชม./สัปดาห์)",
            "หน่วยกิต",
        ],
        "non_empty": [
            "แผ่นงานแผนการเรียน",
            "สาขาวิชา",
            "ชั้นปี ปวช.",
            "ภาคเรียน",
            "ปีการศึกษา",
            "คีย์รายวิชา",
        ],
        "int_cols": ["ทฤษฎี (ชม./สัปดาห์)", "ปฏิบัติ (ชม./สัปดาห์)"],
        "float_cols": ["หน่วยกิต"],
        "pk": None,
    },
    "student_groups": {
        "filename": "student_groups.csv",
        "required": True,
        "columns": [
            "รหัสกลุ่มเรียน",
            "สาขาวิชา",
            "ชั้นปี ปวช.",
            "กลุ่มที่",
            "จำนวนผู้เรียน (คน)",
            "แผ่นงานแผนการเรียน",
            "รหัสพื้นที่กิจกรรม",
        ],
        "non_empty": [
            "รหัสกลุ่มเรียน",
            "สาขาวิชา",
            "ชั้นปี ปวช.",
            "จำนวนผู้เรียน (คน)",
            "แผ่นงานแผนการเรียน",
            "รหัสพื้นที่กิจกรรม",
        ],
        "int_cols": ["จำนวนผู้เรียน (คน)"],
        "float_cols": [],
        "pk": "รหัสกลุ่มเรียน",
    },
    "rooms": {
        "filename": "rooms.csv",
        "required": True,
        "columns": [
            "รหัสห้อง",
            "ชื่อห้องหรือพื้นที่",
            "แผนกผู้ดูแล",
            "อาคารหรือพื้นที่",
            "ประเภทห้อง",
            "ความจุ (คน)",
            "อุปกรณ์และลักษณะห้อง",
        ],
        "non_empty": ["รหัสห้อง", "ชื่อห้องหรือพื้นที่", "อาคารหรือพื้นที่", "ประเภทห้อง", "ความจุ (คน)"],
        "int_cols": ["ความจุ (คน)"],
        "float_cols": [],
        "pk": "รหัสห้อง",
    },
    "course_rooms": {
        "filename": "course_rooms.csv",
        "required": True,
        "columns": [
            "คีย์รายวิชา",
            "รหัสวิชาตามแผน",
            "รายวิชา",
            "รหัสห้อง",
            "ชื่อห้องหรือพื้นที่",
            "รหัสวิชาเดิมในไฟล์ต้นทาง",
        ],
        "non_empty": ["คีย์รายวิชา", "รหัสห้อง"],
        "int_cols": [],
        "float_cols": [],
        "pk": None,
    },
    "teacher_settings": {
        "filename": "teacher_settings.csv",
        "required": False,
        "columns": ["รหัสครู", "ชั่วโมงสอนสูงสุดต่อสัปดาห์"],
        "non_empty": ["รหัสครู", "ชั่วโมงสอนสูงสุดต่อสัปดาห์"],
        "int_cols": ["ชั่วโมงสอนสูงสุดต่อสัปดาห์"],
        "float_cols": [],
        "pk": "รหัสครู",
    },
    "teacher_unavailable": {
        "filename": "teacher_unavailable.csv",
        "required": False,
        "columns": ["รหัสครู", "วัน", "เวลาเริ่ม", "เวลาสิ้นสุด"],
        "non_empty": ["รหัสครู", "วัน", "เวลาเริ่ม", "เวลาสิ้นสุด"],
        "int_cols": [],
        "float_cols": [],
        "pk": None,
    },
}


# Composite keys that should not repeat inside a file: (columns, severity, Thai description)
UNIQUE_TOGETHER: Dict[str, Tuple[List[str], str, str]] = {
    "teacher_courses": (["รหัสครู", "คีย์รายวิชา"], "warning", "ครูและรายวิชา"),
    "course_rooms": (["คีย์รายวิชา", "รหัสห้อง"], "warning", "รายวิชาและห้อง"),
    "study_plans": (
        ["แผ่นงานแผนการเรียน", "ภาคเรียน", "ปีการศึกษา", "คีย์รายวิชา"],
        "error",
        "รายวิชาในแผนการเรียนเดียวกัน",
    ),
    "teacher_unavailable": (["รหัสครู", "วัน", "เวลาเริ่ม", "เวลาสิ้นสุด"], "warning", "ช่วงเวลาไม่ว่าง"),
}


def decode_csv_bytes(raw: bytes) -> Tuple[str, str]:
    """Decode CSV bytes using utf-8-sig first, falling back to cp874."""
    try:
        return raw.decode("utf-8-sig"), "utf-8-sig"
    except UnicodeDecodeError:
        return raw.decode("cp874"), "cp874"


def parse_csv_bytes(raw: bytes, filename: str) -> Tuple[Optional[pd.DataFrame], List[ValidationIssue]]:
    issues: List[ValidationIssue] = []
    try:
        text, _ = decode_csv_bytes(raw)
    except Exception as exc:
        issues.append(
            ValidationIssue(
                file=filename,
                row=None,
                severity="error",
                message=f"{filename}: ไม่สามารถอ่านรหัสอักขระของไฟล์ได้ ({exc})",
                remedy="กรุณาบันทึกไฟล์เป็น UTF-8 (CSV UTF-8) หรือ Windows-874 (cp874)",
            )
        )
        return None, issues

    try:
        df = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
    except Exception as exc:
        issues.append(
            ValidationIssue(
                file=filename,
                row=None,
                severity="error",
                message=f"{filename}: รูปแบบ CSV ไม่ถูกต้อง ({exc})",
                remedy="ตรวจสอบเครื่องหมายจุลภาคและเครื่องหมายคำพูดในไฟล์ CSV",
            )
        )
        return None, issues

    # Strip whitespace from column headers and cell string values
    df.columns = [str(c).strip() for c in df.columns]
    # Support ปวส. or generic level/year column aliases if 'ชั้นปี ปวช.' is not present
    if "ชั้นปี ปวช." not in df.columns:
        for alias in ("ชั้นปี ปวส.", "ระดับ/ชั้นปี", "ระดับชั้น", "ชั้นปี"):
            if alias in df.columns:
                df = df.rename(columns={alias: "ชั้นปี ปวช."})
                break
    for col in df.columns:
        df[col] = df[col].astype(str).str.strip()

    # Drop completely empty trailing rows
    if not df.empty:
        mask_all_empty = df.apply(lambda r: all(v == "" for v in r), axis=1)
        df = df[~mask_all_empty].reset_index(drop=True)

    return df, issues


def _parse_int(val: str) -> Optional[int]:
    try:
        f = float(val)
        if not f.is_integer() or f < 0:
            return None
        return int(f)
    except Exception:
        return None


def _parse_float(val: str) -> Optional[float]:
    try:
        f = float(val)
        if f < 0:
            return None
        return f
    except Exception:
        return None


def _validate_single_df(file_key: str, df: pd.DataFrame) -> List[ValidationIssue]:
    spec = CSV_SPECS[file_key]
    filename = spec["filename"]
    issues: List[ValidationIssue] = []

    expected_cols = spec["columns"]
    actual_cols = list(df.columns)
    missing_cols = [c for c in expected_cols if c not in actual_cols]
    if missing_cols:
        hint = "ตรวจสอบการสะกดหัวคอลัมน์ให้ตรงตามต้นแบบ"
        if TEACHER_NAME_COL in missing_cols and "ชื่อ-นามสกุลครู (สมมติ)" in actual_cols:
            hint = 'พบขีดกลาง "-" แทน en-dash "–" ในคอลัมน์ "ชื่อ–นามสกุลครู (สมมติ)" กรุณาคัดลอกหัวคอลัมน์จากไฟล์ต้นแบบ'
        issues.append(
            ValidationIssue(
                file=filename,
                row=1,
                severity="error",
                message=f"{filename} แถว 1: หัวคอลัมน์ขาดหรือสะกดไม่ตรง ({', '.join(missing_cols)})",
                remedy=hint,
            )
        )
        return issues

    seen_pks: Dict[str, int] = {}
    pk_col = spec["pk"]

    for idx, row in df.iterrows():
        csv_row_num = idx + 2  # +1 header, +1 1-indexed

        for col in spec["non_empty"]:
            if not str(row.get(col, "")).strip():
                issues.append(
                    ValidationIssue(
                        file=filename,
                        row=csv_row_num,
                        severity="error",
                        message=f"{filename} แถว {csv_row_num}: คอลัมน์ '{col}' มีค่าว่าง",
                        remedy=f"กรอกข้อมูลในคอลัมน์ '{col}' แถวที่ {csv_row_num} ให้ครบถ้วน",
                    )
                )

        if pk_col:
            pk_val = str(row.get(pk_col, "")).strip()
            if pk_val:
                if pk_val in seen_pks:
                    issues.append(
                        ValidationIssue(
                            file=filename,
                            row=csv_row_num,
                            severity="error",
                            message=f"{filename} แถว {csv_row_num}: พบรหัสซ้ำ '{pk_val}' (ซ้ำกับแถว {seen_pks[pk_val]})",
                            remedy=f"แก้ไข '{pk_col}' ในแถว {csv_row_num} ไม่ให้ซ้ำกับแถว {seen_pks[pk_val]}",
                        )
                    )
                else:
                    seen_pks[pk_val] = csv_row_num

        for col in spec["int_cols"]:
            val = str(row.get(col, "")).strip()
            if val != "" and _parse_int(val) is None:
                issues.append(
                    ValidationIssue(
                        file=filename,
                        row=csv_row_num,
                        severity="error",
                        message=f"{filename} แถว {csv_row_num}: คอลัมน์ '{col}' ค่า '{val}' ไม่ใช่จำนวนเต็มบวก/ศูนย์",
                        remedy=f"ระบุค่า '{col}' เป็นตัวเลขจำนวนเต็มที่ไม่ติดลบ",
                    )
                )

        for col in spec["float_cols"]:
            val = str(row.get(col, "")).strip()
            if val != "" and _parse_float(val) is None:
                issues.append(
                    ValidationIssue(
                        file=filename,
                        row=csv_row_num,
                        severity="error",
                        message=f"{filename} แถว {csv_row_num}: คอลัมน์ '{col}' ค่า '{val}' ไม่ใช่ตัวเลขที่ถูกต้อง",
                        remedy=f"ระบุค่า '{col}' เป็นตัวเลขที่ไม่ติดลบ",
                    )
                )

    # Duplicate rows by composite key (e.g. same teacher + same course listed twice)
    ut = UNIQUE_TOGETHER.get(file_key)
    if ut:
        cols, severity, what = ut
        seen: Dict[Tuple[str, ...], int] = {}
        for idx, row in df.iterrows():
            k = tuple(str(row.get(c, "")).strip() for c in cols)
            if not all(k):
                continue
            csv_row_num = idx + 2
            if k in seen:
                if severity == "error":
                    remedy = f"ลบแถว {csv_row_num} ออก (ถ้าเก็บไว้ ชั่วโมงเรียนของวิชานี้จะถูกนับซ้ำ 2 เท่า)"
                else:
                    remedy = "ระบบจะใช้ข้อมูลเพียงแถวเดียว ไม่ต้องแก้ก็ได้ แต่แนะนำให้ลบแถวที่ซ้ำออก"
                issues.append(
                    ValidationIssue(
                        file=filename,
                        row=csv_row_num,
                        severity=severity,
                        message=f"{filename} แถว {csv_row_num}: {what}ซ้ำกับแถว {seen[k]} ({' / '.join(k)})",
                        remedy=remedy,
                    )
                )
            else:
                seen[k] = csv_row_num

    return issues


def _row_label(row: Any, idx: int) -> str:
    """Row number shown to users: the CSV line for uploaded rows, or 'ข้อมูลเดิมในระบบ' for rows already in the DB."""
    src = row.get("__src_row", None) if hasattr(row, "get") else None
    if src is None or (isinstance(src, float) and pd.isna(src)) or src == "":
        return str(idx + 2)
    return str(src)


def _row_num(row: Any, idx: int) -> Optional[int]:
    label = _row_label(row, idx)
    return int(label) if label.isdigit() else None


def _load_existing_as_dataframes(db: Session) -> Dict[str, pd.DataFrame]:
    """Load current DB tables as DataFrames so append-mode validation checks combined data."""
    dfs: Dict[str, pd.DataFrame] = {}

    teachers = db.query(Teacher).all()
    dfs["teachers"] = pd.DataFrame(
        [
            {
                "รหัสครู": t.teacher_id,
                TEACHER_NAME_COL: t.full_name,
                "แผนกวิชา": t.department,
                "กลุ่มวิชาหลัก / วิชาเฉพาะ": t.main_group,
                "จำนวนวิชาที่สอนได้": str(t.teachable_count),
            }
            for t in teachers
        ]
    )

    courses = db.query(Course).all()
    dfs["courses"] = pd.DataFrame(
        [
            {
                "คีย์รายวิชา": c.course_key,
                "รหัสวิชาตามแผน": c.plan_course_code,
                "รายวิชา": c.course_name,
                "หมวดวิชา": c.category,
                "ทฤษฎี (ชม./สัปดาห์)": str(c.theory_hours),
                "ปฏิบัติ (ชม./สัปดาห์)": str(c.practice_hours),
                "หน่วยกิต": str(c.credits),
                "แผ่นงานต้นทาง": ", ".join(c.source_sheets or []),
                "รหัสวิชาเดิมในไฟล์ต้นทาง": c.legacy_code or "",
            }
            for c in courses
        ]
    )

    rooms = db.query(Room).all()
    dfs["rooms"] = pd.DataFrame(
        [
            {
                "รหัสห้อง": r.room_id,
                "ชื่อห้องหรือพื้นที่": r.room_name,
                "แผนกผู้ดูแล": r.caretaker_dept or "",
                "อาคารหรือพื้นที่": r.building,
                "ประเภทห้อง": r.room_type,
                "ความจุ (คน)": str(r.capacity),
                "อุปกรณ์และลักษณะห้อง": r.equipment or "",
            }
            for r in rooms
        ]
    )

    plans = db.query(StudyPlan).all()
    dfs["study_plans"] = pd.DataFrame(
        [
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
                "ทฤษฎี (ชม./สัปดาห์)": str(p.theory_hours),
                "ปฏิบัติ (ชม./สัปดาห์)": str(p.practice_hours),
                "หน่วยกิต": str(p.credits),
            }
            for p in plans
        ]
    )

    groups = db.query(StudentGroup).all()
    dfs["student_groups"] = pd.DataFrame(
        [
            {
                "รหัสกลุ่มเรียน": g.group_id,
                "สาขาวิชา": g.major,
                "ชั้นปี ปวช.": g.vocational_year,
                "กลุ่มที่": g.group_no,
                "จำนวนผู้เรียน (คน)": str(g.student_count),
                "แผ่นงานแผนการเรียน": g.plan_sheet,
                "รหัสพื้นที่กิจกรรม": g.activity_room_id,
            }
            for g in groups
        ]
    )

    tcs = db.query(TeacherCourse).all()
    dfs["teacher_courses"] = pd.DataFrame(
        [
            {
                "รหัสครู": tc.teacher_id,
                TEACHER_NAME_COL: tc.teacher_name or "",
                "แผนกวิชา": tc.department or "",
                "คีย์รายวิชา": tc.course_key,
                "รหัสวิชาตามแผน": tc.plan_course_code or "",
                "รายวิชา": tc.course_name or "",
                "แผนที่สอนได้": ", ".join(tc.eligible_plans or []),
                "รหัสวิชาเดิมในไฟล์ต้นทาง": tc.legacy_code or "",
            }
            for tc in tcs
        ]
    )

    crs = db.query(CourseRoom).all()
    dfs["course_rooms"] = pd.DataFrame(
        [
            {
                "คีย์รายวิชา": cr.course_key,
                "รหัสวิชาตามแผน": cr.plan_course_code or "",
                "รายวิชา": cr.course_name or "",
                "รหัสห้อง": cr.room_id,
                "ชื่อห้องหรือพื้นที่": cr.room_name or "",
                "รหัสวิชาเดิมในไฟล์ต้นทาง": cr.legacy_code or "",
            }
            for cr in crs
        ]
    )

    return {k: v for k, v in dfs.items() if not v.empty}


def validate_csv_bundle(
    uploaded_files: Dict[str, bytes],
    db: Optional[Session] = None,
    mode: str = "replace",
) -> Tuple[ImportValidationResponse, Dict[str, pd.DataFrame]]:
    """
    Parse and validate all uploaded CSV files (7 required + up to 2 optional).
    Returns (ImportValidationResponse, parsed_dataframes).
    """
    parsed_dfs: Dict[str, pd.DataFrame] = {}
    file_statuses: Dict[str, FileValidationStatus] = {}
    all_issues: List[ValidationIssue] = []

    existing_dfs = _load_existing_as_dataframes(db) if (db is not None and mode == "append") else {}

    for key, spec in CSV_SPECS.items():
        filename = spec["filename"]
        if key not in uploaded_files:
            if spec["required"] and key not in existing_dfs:
                issue = ValidationIssue(
                    file=filename,
                    row=None,
                    severity="error",
                    message=f"{filename}: ยังไม่ได้อัปโหลดไฟล์ที่จำเป็น",
                    remedy=f"กรุณาอัปโหลดไฟล์ {filename}",
                )
                all_issues.append(issue)
                file_statuses[key] = FileValidationStatus(
                    file_key=key,
                    filename=filename,
                    status="missing",
                    issues=[issue],
                )
            elif key in existing_dfs:
                parsed_dfs[key] = existing_dfs[key].assign(__src_row="ข้อมูลเดิมในระบบ")
                file_statuses[key] = FileValidationStatus(
                    file_key=key,
                    filename=filename,
                    status="complete",
                    row_count=len(existing_dfs[key]),
                    preview_columns=list(existing_dfs[key].columns),
                    preview_rows=existing_dfs[key].head(5).to_dict(orient="records"),
                )
            else:
                file_statuses[key] = FileValidationStatus(
                    file_key=key,
                    filename=filename,
                    status="missing",
                    issues=[],
                )
            continue

        df, parse_issues = parse_csv_bytes(uploaded_files[key], filename)
        if df is None:
            all_issues.extend(parse_issues)
            file_statuses[key] = FileValidationStatus(
                file_key=key,
                filename=filename,
                status="error",
                issues=parse_issues,
            )
            continue

        single_issues = _validate_single_df(key, df)
        has_missing_headers = any(c not in df.columns for c in spec["columns"])
        if has_missing_headers:
            all_issues.extend(single_issues)
            file_statuses[key] = FileValidationStatus(
                file_key=key,
                filename=filename,
                status="error",
                row_count=len(df),
                preview_columns=list(df.columns),
                preview_rows=df.head(5).to_dict(orient="records"),
                issues=single_issues,
            )
            continue

        preview_cols = list(df.columns)
        preview_rows = df.head(5).to_dict(orient="records")
        file_issues: List[ValidationIssue] = list(single_issues)

        # Tag each uploaded row with its CSV line number so cross-file messages stay accurate
        df = df.copy()
        df["__src_row"] = [str(i + 2) for i in df.index]
        pk = spec["pk"]
        ut = UNIQUE_TOGETHER.get(key)

        # Drop exact composite duplicates inside the upload (already reported above), keep the last one
        if ut:
            df = df.drop_duplicates(subset=ut[0], keep="last")

        if mode == "append" and key in existing_dfs:
            existing = existing_dfs[key].copy()
            existing["__src_row"] = "ข้อมูลเดิมในระบบ"

            if pk:
                overlap = sorted(set(existing[pk]) & set(df[pk]))
                if overlap:
                    sample = ", ".join(overlap[:5]) + (" ..." if len(overlap) > 5 else "")
                    file_issues.append(
                        ValidationIssue(
                            file=filename,
                            row=None,
                            severity="warning",
                            message=f"{filename}: รหัส {len(overlap)} รายการมีอยู่แล้วในระบบ ({sample}) ข้อมูลใหม่จะแทนที่ของเดิม",
                            remedy="ถ้าไม่ต้องการแทนที่ ให้ลบแถวเหล่านี้ออกจากไฟล์ก่อนนำเข้า",
                        )
                    )
                combined = pd.concat([existing, df], ignore_index=True)
                combined = combined.drop_duplicates(subset=[pk], keep="last")
            elif ut:
                ex_keys = set(map(tuple, existing[ut[0]].astype(str).values.tolist()))
                new_keys = list(map(tuple, df[ut[0]].astype(str).values.tolist()))
                dup_count = sum(1 for k in new_keys if k in ex_keys)
                if dup_count:
                    file_issues.append(
                        ValidationIssue(
                            file=filename,
                            row=None,
                            severity="warning",
                            message=f"{filename}: มี {dup_count} แถวซ้ำกับข้อมูลเดิมในระบบ ระบบจะไม่เพิ่มซ้ำ",
                            remedy="ไม่ต้องแก้ไข ระบบจะเก็บไว้เพียงชุดเดียว",
                        )
                    )
                combined = pd.concat([existing, df], ignore_index=True)
                combined = combined.drop_duplicates(subset=ut[0], keep="last")
            else:
                combined = pd.concat([existing, df], ignore_index=True)
            parsed_dfs[key] = combined.reset_index(drop=True)
        else:
            parsed_dfs[key] = df

        all_issues.extend(file_issues)
        file_statuses[key] = FileValidationStatus(
            file_key=key,
            filename=filename,
            status="error" if any(i.severity == "error" for i in file_issues) else "complete",
            row_count=len(df),
            preview_columns=preview_cols,
            preview_rows=preview_rows,
            issues=file_issues,
        )

    # Cross-file referential integrity & readiness checks (only if required dataframes parsed cleanly)
    if all(k in parsed_dfs for k in REQUIRED_FILES):
        cross_issues = _validate_cross_references(parsed_dfs)
        for ci in cross_issues:
            all_issues.append(ci)
            # Attach issue to corresponding file status
            for k, st in file_statuses.items():
                if st.filename == ci.file:
                    st.issues.append(ci)
                    if ci.severity == "error":
                        st.status = "error"

    has_errors = any(i.severity == "error" for i in all_issues)
    summary = {k: len(df) for k, df in parsed_dfs.items()}

    ordered_statuses = [file_statuses[k] for k in REQUIRED_FILES + OPTIONAL_FILES]
    return (
        ImportValidationResponse(
            valid=not has_errors,
            files=ordered_statuses,
            issues=all_issues,
            summary=summary,
        ),
        parsed_dfs,
    )


def _validate_cross_references(dfs: Dict[str, pd.DataFrame]) -> List[ValidationIssue]:
    issues: List[ValidationIssue] = []

    teachers_df = dfs["teachers"]
    courses_df = dfs["courses"]
    rooms_df = dfs["rooms"]
    plans_df = dfs["study_plans"]
    groups_df = dfs["student_groups"]
    tc_df = dfs["teacher_courses"]
    cr_df = dfs["course_rooms"]

    teacher_ids: Set[str] = set(teachers_df["รหัสครู"])
    course_keys: Set[str] = set(courses_df["คีย์รายวิชา"])
    room_ids: Set[str] = set(rooms_df["รหัสห้อง"])
    plan_sheets: Set[str] = set(plans_df["แผ่นงานแผนการเรียน"])

    room_cap: Dict[str, int] = {}
    for _, r in rooms_df.iterrows():
        cap = _parse_int(r["ความจุ (คน)"])
        if cap is not None:
            room_cap[r["รหัสห้อง"]] = cap

    # 1) study_plans.คีย์รายวิชา -> courses.คีย์รายวิชา
    for idx, row in plans_df.iterrows():
        ck = row["คีย์รายวิชา"]
        if ck not in course_keys:
            issues.append(
                ValidationIssue(
                    file="study_plans.csv",
                    row=_row_num(row, idx),
                    severity="error",
                    message=f"study_plans.csv แถว {_row_label(row, idx)}: ไม่พบคีย์รายวิชา '{ck}' ในไฟล์ courses.csv",
                    remedy=f"เพิ่มคีย์รายวิชา '{ck}' ใน courses.csv หรือแก้ไขรหัสให้ตรงกัน",
                )
            )

    # 2) course_rooms -> courses & rooms
    course_to_rooms: Dict[str, List[str]] = {}
    for idx, row in cr_df.iterrows():
        ck = row["คีย์รายวิชา"]
        rid = row["รหัสห้อง"]
        if ck not in course_keys:
            issues.append(
                ValidationIssue(
                    file="course_rooms.csv",
                    row=_row_num(row, idx),
                    severity="error",
                    message=f"course_rooms.csv แถว {_row_label(row, idx)}: ไม่พบคีย์รายวิชา '{ck}' ในไฟล์ courses.csv",
                    remedy=f"เพิ่มคีย์รายวิชา '{ck}' ใน courses.csv หรือแก้ไขแถวที่ {_row_label(row, idx)}",
                )
            )
        if rid not in room_ids:
            issues.append(
                ValidationIssue(
                    file="course_rooms.csv",
                    row=_row_num(row, idx),
                    severity="error",
                    message=f"course_rooms.csv แถว {_row_label(row, idx)}: ไม่พบรหัสห้อง '{rid}' ในไฟล์ rooms.csv",
                    remedy=f"เพิ่มรหัสห้อง '{rid}' ใน rooms.csv หรือแก้ไขรหัสห้องใน course_rooms.csv",
                )
            )
        course_to_rooms.setdefault(ck, []).append(rid)

    # 3) teacher_courses -> teachers & courses
    course_to_tc_rows: Dict[str, List[Tuple[str, List[str]]]] = {}
    for idx, row in tc_df.iterrows():
        tid = row["รหัสครู"]
        ck = row["คีย์รายวิชา"]
        if tid not in teacher_ids:
            issues.append(
                ValidationIssue(
                    file="teacher_courses.csv",
                    row=_row_num(row, idx),
                    severity="error",
                    message=f"teacher_courses.csv แถว {_row_label(row, idx)}: ไม่พบรหัสครู '{tid}' ในไฟล์ teachers.csv",
                    remedy=f"เพิ่มครูรหัส '{tid}' ใน teachers.csv หรือแก้ไขให้ตรงกัน",
                )
            )
        if ck not in course_keys:
            issues.append(
                ValidationIssue(
                    file="teacher_courses.csv",
                    row=_row_num(row, idx),
                    severity="error",
                    message=f"teacher_courses.csv แถว {_row_label(row, idx)}: ไม่พบคีย์รายวิชา '{ck}' ในไฟล์ courses.csv",
                    remedy=f"เพิ่มคีย์รายวิชา '{ck}' ใน courses.csv หรือแก้ไขให้ตรงกัน",
                )
            )
        plans = split_comma_list(row["แผนที่สอนได้"])
        if not plans:
            issues.append(
                ValidationIssue(
                    file="teacher_courses.csv",
                    row=_row_num(row, idx),
                    severity="error",
                    message=f"teacher_courses.csv แถว {_row_label(row, idx)}: ไม่พบรายการแผนในคอลัมน์ 'แผนที่สอนได้'",
                    remedy="ระบุรหัสแผนที่สอนได้คั่นด้วยจุลภาค เช่น 'ชย.2, ชฟ.2'",
                )
            )
        course_to_tc_rows.setdefault(ck, []).append((tid, plans))

    # 4) student_groups -> study_plans & rooms (activity_room_id + capacity)
    for idx, row in groups_df.iterrows():
        gid = row["รหัสกลุ่มเรียน"]
        ps = row["แผ่นงานแผนการเรียน"]
        act_rid = row["รหัสพื้นที่กิจกรรม"]
        stu_cnt = _parse_int(row["จำนวนผู้เรียน (คน)"]) or 0

        if ps not in plan_sheets:
            issues.append(
                ValidationIssue(
                    file="student_groups.csv",
                    row=_row_num(row, idx),
                    severity="error",
                    message=f"student_groups.csv แถว {_row_label(row, idx)}: ไม่พบแผ่นงานแผนการเรียน '{ps}' ในไฟล์ study_plans.csv",
                    remedy=f"เพิ่มแผน '{ps}' ใน study_plans.csv หรือตรวจสอบการสะกดชื่อแผ่นงาน",
                )
            )

        if act_rid not in room_ids:
            issues.append(
                ValidationIssue(
                    file="student_groups.csv",
                    row=_row_num(row, idx),
                    severity="error",
                    message=f"student_groups.csv แถว {_row_label(row, idx)}: ไม่พบรหัสพื้นที่กิจกรรม '{act_rid}' ในไฟล์ rooms.csv",
                    remedy=f"เพิ่มห้อง/พื้นที่ '{act_rid}' ใน rooms.csv หรือเปลี่ยนรหัสพื้นที่กิจกรรม",
                )
            )
        elif room_cap.get(act_rid, 0) < stu_cnt:
            issues.append(
                ValidationIssue(
                    file="student_groups.csv",
                    row=_row_num(row, idx),
                    severity="error",
                    message=f"student_groups.csv แถว {_row_label(row, idx)}: พื้นที่กิจกรรม '{act_rid}' มีความจุ {room_cap.get(act_rid, 0)} คน น้อยกว่าจำนวนผู้เรียนกลุ่ม '{gid}' ({stu_cnt} คน)",
                    remedy="เพิ่มความจุพื้นที่กิจกรรมใน rooms.csv หรือเปลี่ยนไปใช้พื้นที่กิจกรรมที่ใหญ่กว่า",
                )
            )

        # Readiness per course in this group's study plan
        plan_rows = plans_df[plans_df["แผ่นงานแผนการเรียน"] == ps]
        for p_idx, p_row in plan_rows.iterrows():
            ck = p_row["คีย์รายวิชา"]
            cname = p_row["รายวิชา"]

            # Check eligible teacher for this group's plan
            tc_list = course_to_tc_rows.get(ck, [])
            has_teacher = any(
                tid in teacher_ids
                and teacher_matches_group_plan(
                    plans,
                    ps,
                    group_id=gid,
                    major=row["สาขาวิชา"],
                    vocational_year=row["ชั้นปี ปวช."],
                )
                for tid, plans in tc_list
            )
            if not has_teacher:
                issues.append(
                    ValidationIssue(
                        file="teacher_courses.csv",
                        row=None,
                        severity="error",
                        message=f"กลุ่ม '{gid}' (แผน '{ps}') วิชา '{ck} {cname}': ไม่มีครูที่สอนได้ในแผนนี้",
                        remedy=f"เพิ่มรายการครูและระบุ '{ps}' ในคอลัมน์ 'แผนที่สอนได้' ของ teacher_courses.csv สำหรับวิชา {ck}",
                    )
                )

            # Check rooms & capacity (skip course_rooms requirement only if activity course uses activity_room_id, though if listed check too)
            is_activity = p_row["หมวดวิชา"].strip() == "กิจกรรมเสริมหลักสูตร"
            if not is_activity:
                rlist = [r for r in course_to_rooms.get(ck, []) if r in room_ids]
                if not rlist:
                    issues.append(
                        ValidationIssue(
                            file="course_rooms.csv",
                            row=None,
                            severity="error",
                            message=f"วิชา '{ck} {cname}' ในแผน '{ps}': ไม่มีห้องที่ใช้ได้ใน course_rooms.csv",
                            remedy=f"เพิ่มคู่ '{ck}' กับรหัสห้องในไฟล์ course_rooms.csv",
                        )
                    )
                elif not any(room_cap.get(r, 0) >= stu_cnt for r in rlist):
                    issues.append(
                        ValidationIssue(
                            file="course_rooms.csv",
                            row=None,
                            severity="error",
                            message=f"กลุ่ม '{gid}' ({stu_cnt} คน) วิชา '{ck} {cname}': ไม่มีห้องใดใน course_rooms.csv ที่มีความจุ >= {stu_cnt} คน",
                            remedy=f"เพิ่มห้องที่มีความจุ >= {stu_cnt} คนให้วิชา '{ck}' หรือปรับความจุห้องใน rooms.csv",
                        )
                    )

    # 5) Optional files cross-references
    if "teacher_settings" in dfs:
        for idx, row in dfs["teacher_settings"].iterrows():
            tid = row["รหัสครู"]
            if tid not in teacher_ids:
                issues.append(
                    ValidationIssue(
                        file="teacher_settings.csv",
                        row=_row_num(row, idx),
                        severity="error",
                        message=f"teacher_settings.csv แถว {_row_label(row, idx)}: ไม่พบรหัสครู '{tid}' ใน teachers.csv",
                        remedy="ตรวจสอบรหัสครูให้ตรงกับ teachers.csv",
                    )
                )

    if "teacher_unavailable" in dfs:
        for idx, row in dfs["teacher_unavailable"].iterrows():
            tid = row["รหัสครู"]
            if tid not in teacher_ids:
                issues.append(
                    ValidationIssue(
                        file="teacher_unavailable.csv",
                        row=_row_num(row, idx),
                        severity="error",
                        message=f"teacher_unavailable.csv แถว {_row_label(row, idx)}: ไม่พบรหัสครู '{tid}' ใน teachers.csv",
                        remedy="ตรวจสอบรหัสครูให้ตรงกับ teachers.csv",
                    )
                )

    return issues


def commit_dataframes_to_db(db: Session, dfs: Dict[str, pd.DataFrame], mode: str = "replace") -> Dict[str, int]:
    """
    Persist validated DataFrames into the database.
    mode='replace' clears existing master tables first; mode='append' upserts/appends cleanly.
    Note: Because validate_csv_bundle in append mode already merged existing+new rows for primary-keyed tables,
    replacing inside a transaction using the merged dfs is safe and avoids duplicates.
    """
    # Clear dependent tables in reverse FK order
    db.query(TeacherUnavailable).delete()
    db.query(TeacherCourse).delete()
    db.query(CourseRoom).delete()
    db.query(StudyPlan).delete()
    db.query(StudentGroup).delete()
    db.query(Teacher).delete()
    db.query(Course).delete()
    db.query(Room).delete()
    db.flush()

    max_hours_override: Dict[str, int] = {}
    if "teacher_settings" in dfs:
        for _, row in dfs["teacher_settings"].iterrows():
            val = _parse_int(row["ชั่วโมงสอนสูงสุดต่อสัปดาห์"])
            if val is not None:
                max_hours_override[row["รหัสครู"]] = val

    counts: Dict[str, int] = {}

    # 1. Teachers
    teachers_objs = []
    for _, row in dfs["teachers"].iterrows():
        tid = row["รหัสครู"]
        teachers_objs.append(
            Teacher(
                teacher_id=tid,
                full_name=row[TEACHER_NAME_COL],
                department=row["แผนกวิชา"],
                main_group=row["กลุ่มวิชาหลัก / วิชาเฉพาะ"],
                teachable_count=_parse_int(row["จำนวนวิชาที่สอนได้"]) or 0,
                max_weekly_hours=max_hours_override.get(tid, settings.DEFAULT_MAX_TEACHER_HOURS),
            )
        )
    db.add_all(teachers_objs)
    counts["teachers"] = len(teachers_objs)

    # 2. Courses
    courses_objs = []
    for _, row in dfs["courses"].iterrows():
        courses_objs.append(
            Course(
                course_key=row["คีย์รายวิชา"],
                plan_course_code=row["รหัสวิชาตามแผน"],
                course_name=row["รายวิชา"],
                category=row["หมวดวิชา"],
                theory_hours=_parse_int(row["ทฤษฎี (ชม./สัปดาห์)"]) or 0,
                practice_hours=_parse_int(row["ปฏิบัติ (ชม./สัปดาห์)"]) or 0,
                credits=_parse_float(row["หน่วยกิต"]) or 0.0,
                source_sheets=split_comma_list(row["แผ่นงานต้นทาง"]),
                legacy_code=row["รหัสวิชาเดิมในไฟล์ต้นทาง"],
            )
        )
    db.add_all(courses_objs)
    counts["courses"] = len(courses_objs)

    # 3. Rooms
    rooms_objs = []
    for _, row in dfs["rooms"].iterrows():
        rooms_objs.append(
            Room(
                room_id=row["รหัสห้อง"],
                room_name=row["ชื่อห้องหรือพื้นที่"],
                caretaker_dept=row["แผนกผู้ดูแล"],
                building=row["อาคารหรือพื้นที่"],
                room_type=row["ประเภทห้อง"],
                capacity=_parse_int(row["ความจุ (คน)"]) or 0,
                equipment=row["อุปกรณ์และลักษณะห้อง"],
            )
        )
    db.add_all(rooms_objs)
    counts["rooms"] = len(rooms_objs)
    db.flush()

    # 4. Study Plans
    plans_objs = []
    for _, row in dfs["study_plans"].iterrows():
        plans_objs.append(
            StudyPlan(
                plan_sheet=row["แผ่นงานแผนการเรียน"],
                major=row["สาขาวิชา"],
                vocational_year=row["ชั้นปี ปวช."],
                semester=row["ภาคเรียน"],
                academic_year=row["ปีการศึกษา"],
                course_key=row["คีย์รายวิชา"],
                plan_course_code=row["รหัสวิชาตามแผน"],
                course_name=row["รายวิชา"],
                category=row["หมวดวิชา"],
                theory_hours=_parse_int(row["ทฤษฎี (ชม./สัปดาห์)"]) or 0,
                practice_hours=_parse_int(row["ปฏิบัติ (ชม./สัปดาห์)"]) or 0,
                credits=_parse_float(row["หน่วยกิต"]) or 0.0,
            )
        )
    db.add_all(plans_objs)
    counts["study_plans"] = len(plans_objs)

    # 5. Student Groups
    groups_objs = []
    for _, row in dfs["student_groups"].iterrows():
        groups_objs.append(
            StudentGroup(
                group_id=row["รหัสกลุ่มเรียน"],
                major=row["สาขาวิชา"],
                vocational_year=row["ชั้นปี ปวช."],
                group_no=row["กลุ่มที่"],
                student_count=_parse_int(row["จำนวนผู้เรียน (คน)"]) or 0,
                plan_sheet=row["แผ่นงานแผนการเรียน"],
                activity_room_id=row["รหัสพื้นที่กิจกรรม"],
            )
        )
    db.add_all(groups_objs)
    counts["student_groups"] = len(groups_objs)

    # 6. Teacher Courses
    tc_objs = []
    for _, row in dfs["teacher_courses"].iterrows():
        tc_objs.append(
            TeacherCourse(
                teacher_id=row["รหัสครู"],
                teacher_name=row[TEACHER_NAME_COL],
                department=row["แผนกวิชา"],
                course_key=row["คีย์รายวิชา"],
                plan_course_code=row["รหัสวิชาตามแผน"],
                course_name=row["รายวิชา"],
                eligible_plans=split_comma_list(row["แผนที่สอนได้"]),
                legacy_code=row["รหัสวิชาเดิมในไฟล์ต้นทาง"],
            )
        )
    db.add_all(tc_objs)
    counts["teacher_courses"] = len(tc_objs)

    # 7. Course Rooms
    cr_objs = []
    for _, row in dfs["course_rooms"].iterrows():
        cr_objs.append(
            CourseRoom(
                course_key=row["คีย์รายวิชา"],
                plan_course_code=row["รหัสวิชาตามแผน"],
                course_name=row["รายวิชา"],
                room_id=row["รหัสห้อง"],
                room_name=row["ชื่อห้องหรือพื้นที่"],
                legacy_code=row["รหัสวิชาเดิมในไฟล์ต้นทาง"],
            )
        )
    db.add_all(cr_objs)
    counts["course_rooms"] = len(cr_objs)

    # 8. Teacher Unavailable (optional)
    if "teacher_unavailable" in dfs:
        tu_objs = []
        for _, row in dfs["teacher_unavailable"].iterrows():
            tu_objs.append(
                TeacherUnavailable(
                    teacher_id=row["รหัสครู"],
                    day_of_week=row["วัน"],
                    start_time=row["เวลาเริ่ม"],
                    end_time=row["เวลาสิ้นสุด"],
                )
            )
        db.add_all(tu_objs)
        counts["teacher_unavailable"] = len(tu_objs)

    db.commit()
    return counts
