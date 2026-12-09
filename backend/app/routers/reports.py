from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..services.reports import generate_schedule_report

router = APIRouter(prefix="/api/reports", tags=["Reports"])


@router.get("/{run_id}")
def get_report(run_id: int, db: Session = Depends(get_db)):
    rep = generate_schedule_report(db, run_id)
    if "error" in rep:
        raise HTTPException(status_code=404, detail=rep["error"])
    return rep
