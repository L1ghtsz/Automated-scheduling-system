from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import ScheduleBlock
from app.services.csv_importer import OPTIONAL_FILES, REQUIRED_FILES, commit_dataframes_to_db, validate_csv_bundle
from app.services.csv_exporter import export_schedule_csv, export_schedule_excel
from app.services.manual_validator import validate_block_move
from app.services.pdf_exporter import export_schedule_pdf
from app.services.reports import generate_schedule_report
from app.services.scheduler_cpsat import solve_schedule


SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample_data" / "valid"


def _make_memory_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)()


def _seed_valid_db(db):
    bundle = {}
    for k in REQUIRED_FILES + OPTIONAL_FILES:
        p = SAMPLE_DIR / f"{k}.csv"
        if p.exists():
            bundle[k] = p.read_bytes()
    rep, dfs = validate_csv_bundle(bundle)
    assert rep.valid
    commit_dataframes_to_db(db, dfs, mode="replace")


def test_end_to_end_cpsat_scheduling_and_exports():
    db = _make_memory_db()
    _seed_valid_db(db)

    run = solve_schedule(db, semester="2", academic_year="2569", time_limit_sec=20)
    assert run.status in ("optimal", "feasible"), run.message
    assert run.hard_constraints_passed is True

    report = generate_schedule_report(db, run.id)
    assert report["run"]["hard_constraints_passed"] is True
    for hc in report["hard_constraints"]:
        assert hc["passed"] is True, f"{hc['code']} failed: {hc['details']}"

    # Verify Wednesday activity block is locked to Wed (index 2) 14:00-16:00
    act_blocks = (
        db.query(ScheduleBlock)
        .filter(ScheduleBlock.run_id == run.id, ScheduleBlock.block_type == "activity")
        .all()
    )
    assert len(act_blocks) == 3
    for ab in act_blocks:
        assert ab.day_index == 2
        assert ab.start_hour == 14
        assert ab.duration == 2

    # Verify Drag & Drop validator rejects moving activity off Wednesday 14:00
    violations = validate_block_move(db, act_blocks[0].id, new_day_index=0, new_start_hour=8)
    assert len(violations) > 0

    # Verify Drag & Drop validator rejects crossing lunch (12:00-13:00)
    pr_block = (
        db.query(ScheduleBlock)
        .filter(ScheduleBlock.run_id == run.id, ScheduleBlock.block_type == "practice", ScheduleBlock.duration >= 3)
        .first()
    )
    assert pr_block is not None
    lunch_violations = validate_block_move(db, pr_block.id, new_day_index=0, new_start_hour=10)
    assert any("พักเที่ยง" in v.message for v in lunch_violations)

    # Verify zero idle gaps and morning-first compaction on valid sample set
    assert report["summary_kpis"]["zero_gap_groups"] == report["summary_kpis"]["total_scheduled_groups"]

    # Verify exports (PDF, Excel, CSV)
    pdf_bytes = export_schedule_pdf(db, run.id, view_type="all")
    assert pdf_bytes.startswith(b"%PDF")
    xlsx_bytes = export_schedule_excel(db, run.id)
    assert len(xlsx_bytes) > 500
    csv_bytes = export_schedule_csv(db, run.id)
    assert "ภาษาไทยเพื่ออาชีพ".encode("utf-8") in csv_bytes


def test_pdf_handles_long_thai_labels_without_overflow():
    from app.models import Course, Room, Teacher

    db = _make_memory_db()
    _seed_valid_db(db)

    # Inject very long Thai labels on a 1-hour block course/teacher/room
    c = db.query(Course).filter(Course.course_key == "COMP-201").first()
    c.course_name = "การประยุกต์ใช้คอมพิวเตอร์และเทคโนโลยีสารสนเทศเพื่องานอาชีพขั้นสูง"
    t = db.query(Teacher).filter(Teacher.teacher_id == "T002").first()
    t.full_name = "อ.สมหญิง รักเรียนมากที่สุดในวิทยาลัย"
    r = db.query(Room).filter(Room.room_id == "COM-201").first()
    r.building = "อาคารปฏิบัติการคอมพิวเตอร์และสารสนเทศ"
    db.commit()

    run = solve_schedule(db, semester="2", academic_year="2569", time_limit_sec=15)
    assert run.status in ("optimal", "feasible")
    pdf_bytes = export_schedule_pdf(db, run.id, view_type="group")
    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 1000


def test_thai_word_wrapping_keeps_words_intact():
    from app.services.pdf_exporter import TimetablePDF, _wrap_text_thai

    pdf = TimetablePDF()
    pdf.add_page()
    pdf.set_font(pdf.font_family_name, "", 7.5)
    lines = _wrap_text_thai(
        pdf,
        "20100-1007 งานนิวส์เมติกส์และไฮดรอลิกส์เบื้องต้น\nห้อง: ELE-02 (อาคารปฏิบัติการช่างไฟฟ้า)",
        26.0,
    )
    joined_check = "\n".join(lines)
    # Leading vowel ไ must never be stranded at end of a line before ฟฟ้า
    assert "ไ\nฟฟ้า" not in joined_check
    assert "เทค\nนิค" not in joined_check
    assert "ไฟฟ้า" in joined_check
