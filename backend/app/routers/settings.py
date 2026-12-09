from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Teacher
from ..schemas import SystemSettingSchema
from ..services.feasibility import get_or_create_settings

router = APIRouter(prefix="/api/settings", tags=["Settings"])


@router.get("", response_model=SystemSettingSchema)
def read_settings(db: Session = Depends(get_db)):
    return get_or_create_settings(db)


@router.put("", response_model=SystemSettingSchema)
def update_settings(
    payload: SystemSettingSchema,
    apply_max_hours_to_all: bool = Query(False),
    db: Session = Depends(get_db),
):
    setting = get_or_create_settings(db)
    for k, v in payload.model_dump().items():
        setattr(setting, k, v)
    if apply_max_hours_to_all:
        db.query(Teacher).update({Teacher.max_weekly_hours: payload.default_max_teacher_hours})
    db.commit()
    db.refresh(setting)
    return setting
