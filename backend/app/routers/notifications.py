from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import NotificationLog
from ..schemas import NotificationOut

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


@router.get("", response_model=List[NotificationOut])
def list_notifications(db: Session = Depends(get_db)):
    return db.query(NotificationLog).order_by(NotificationLog.id.desc()).limit(100).all()


@router.post("/{notif_id}/read")
def mark_read(notif_id: int, db: Session = Depends(get_db)):
    n = db.query(NotificationLog).filter(NotificationLog.id == notif_id).first()
    if n:
        n.is_read = True
        db.commit()
    return {"ok": True}


@router.post("/read-all")
def mark_all_read(db: Session = Depends(get_db)):
    db.query(NotificationLog).update({NotificationLog.is_read: True})
    db.commit()
    return {"ok": True}


@router.delete("")
def clear_notifications(db: Session = Depends(get_db)):
    db.query(NotificationLog).delete()
    db.commit()
    return {"ok": True}
