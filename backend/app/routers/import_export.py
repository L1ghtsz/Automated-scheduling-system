from typing import Dict
from fastapi import APIRouter, Depends, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import (
    Course,
    CourseRoom,
    NotificationLog,
    Room,
    ScheduleBlock,
    ScheduleRun,
    StudentGroup,
    StudyPlan,
    Teacher,
    TeacherCourse,
    TeacherUnavailable,
)
from ..schemas import ImportValidationResponse
from ..services.csv_exporter import (
    export_all_db_zip,
    export_db_table_csv,
    generate_all_templates_zip,
    generate_template_csv,
)
from ..services.csv_importer import (
    CSV_SPECS,
    commit_dataframes_to_db,
    validate_csv_bundle,
)

router = APIRouter(prefix="/api", tags=["Import & Export"])


async def _extract_uploaded_files(request: Request) -> Dict[str, bytes]:
    form = await request.form()
    files_bytes: Dict[str, bytes] = {}
    for key in CSV_SPECS.keys():
        item = form.get(key)
        if item is not None and hasattr(item, "read"):
            content = await item.read()
            if content:
                files_bytes[key] = content
    return files_bytes


@router.post("/import/validate", response_model=ImportValidationResponse)
async def validate_import(
    request: Request,
    mode: str = Form("replace"),
    db: Session = Depends(get_db),
):
    files_bytes = await _extract_uploaded_files(request)
    report, _ = validate_csv_bundle(files_bytes, db=db, mode=mode)
    if not report.valid:
        first_err = next((i for i in report.issues if i.severity == "error"), None)
        if first_err:
            db.add(
                NotificationLog(
                    level="error",
                    title="ตรวจสอบไฟล์ CSV ไม่ผ่าน",
                    message=first_err.message,
                    remedy=first_err.remedy,
                )
            )
            db.commit()
    return report


@router.post("/import/commit")
async def commit_import(
    request: Request,
    mode: str = Form("replace"),
    db: Session = Depends(get_db),
):
    files_bytes = await _extract_uploaded_files(request)
    report, dfs = validate_csv_bundle(files_bytes, db=db, mode=mode)
    if not report.valid:
        for issue in report.issues[:5]:
            db.add(
                NotificationLog(
                    level="error",
                    title="นำเข้าข้อมูลไม่สำเร็จ",
                    message=issue.message,
                    remedy=issue.remedy,
                )
            )
        db.commit()
        raise HTTPException(status_code=400, detail=report.model_dump())

    counts = commit_dataframes_to_db(db, dfs, mode=mode)
    db.add(
        NotificationLog(
            level="success",
            title="นำเข้าข้อมูลสำเร็จ",
            message=f"บันทึกข้อมูลลงฐานข้อมูลเรียบร้อย (โหมด: {mode})",
            remedy="",
        )
    )
    db.commit()
    return {"success": True, "counts": counts, "validation": report}


@router.delete("/import/reset")
def reset_all_data(db: Session = Depends(get_db)):
    """Clear all imported master data and generated schedules."""
    db.query(ScheduleBlock).delete()
    db.query(ScheduleRun).delete()
    db.query(TeacherUnavailable).delete()
    db.query(TeacherCourse).delete()
    db.query(CourseRoom).delete()
    db.query(StudyPlan).delete()
    db.query(StudentGroup).delete()
    db.query(Teacher).delete()
    db.query(Course).delete()
    db.query(Room).delete()
    db.add(
        NotificationLog(
            level="info",
            title="ล้างข้อมูลทั้งหมดแล้ว",
            message="ลบข้อมูลที่นำเข้าและประวัติตารางสอนออกจากฐานข้อมูลเรียบร้อย",
            remedy="",
        )
    )
    db.commit()
    return {"reset": True}


@router.get("/templates/{file_key}")
def download_template(file_key: str):
    if file_key not in CSV_SPECS:
        raise HTTPException(status_code=404, detail="Unknown CSV template key")
    data = generate_template_csv(file_key)
    filename = CSV_SPECS[file_key]["filename"]
    return Response(
        content=data,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/templates-zip")
def download_all_templates():
    data = generate_all_templates_zip()
    return Response(
        content=data,
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="csv_templates.zip"'},
    )


@router.get("/export/csv/{file_key}")
def export_table_csv(file_key: str, db: Session = Depends(get_db)):
    if file_key not in CSV_SPECS:
        raise HTTPException(status_code=404, detail="Unknown CSV key")
    data = export_db_table_csv(db, file_key)
    filename = CSV_SPECS[file_key]["filename"]
    return Response(
        content=data,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/export/csv-zip")
def export_all_csv(db: Session = Depends(get_db)):
    data = export_all_db_zip(db)
    return Response(
        content=data,
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="vocational_data_export.zip"'},
    )
