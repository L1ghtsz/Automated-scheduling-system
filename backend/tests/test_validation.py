from pathlib import Path
from app.services.csv_importer import REQUIRED_FILES, OPTIONAL_FILES, decode_csv_bytes, validate_csv_bundle


SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample_data"


def _load_bundle(folder: Path, include_optional: bool = True):
    files = {}
    keys = REQUIRED_FILES + (OPTIONAL_FILES if include_optional else [])
    for k in keys:
        p = folder / f"{k}.csv"
        if p.exists():
            files[k] = p.read_bytes()
    return files


def test_valid_csv_bundle_passes():
    bundle = _load_bundle(SAMPLE_DIR / "valid")
    report, dfs = validate_csv_bundle(bundle)
    assert report.valid is True, f"Expected valid=True, got issues: {report.issues}"
    assert len(report.issues) == 0
    assert len(dfs["teachers"]) == 8
    assert len(dfs["student_groups"]) == 3


def test_cp874_encoding_supported():
    raw_cp874 = "รหัสครู,ชื่อ–นามสกุลครู (สมมติ)\nT001,สมชาย".encode("cp874")
    text, enc = decode_csv_bytes(raw_cp874)
    assert enc == "cp874"
    assert "สมชาย" in text


def test_invalid_csv_bundle_reports_filename_row_reason():
    # Start from valid bundle and swap in invalid files selectively to test all checks
    valid = _load_bundle(SAMPLE_DIR / "valid", include_optional=False)

    # 1. En-dash header check in teachers.csv
    invalid_teachers = dict(valid)
    invalid_teachers["teachers"] = (SAMPLE_DIR / "invalid" / "teachers.csv").read_bytes()
    rep1, _ = validate_csv_bundle(invalid_teachers)
    assert rep1.valid is False
    assert any("teachers.csv" in i.message and "en-dash" in i.remedy for i in rep1.issues)

    # 2. Cross-reference & numeric & capacity errors
    invalid_rest = dict(valid)
    invalid_rest["courses"] = (SAMPLE_DIR / "invalid" / "courses.csv").read_bytes()
    invalid_rest["course_rooms"] = (SAMPLE_DIR / "invalid" / "course_rooms.csv").read_bytes()
    invalid_rest["study_plans"] = (SAMPLE_DIR / "invalid" / "study_plans.csv").read_bytes()
    invalid_rest["teacher_courses"] = (SAMPLE_DIR / "invalid" / "teacher_courses.csv").read_bytes()
    invalid_rest["rooms"] = (SAMPLE_DIR / "invalid" / "rooms.csv").read_bytes()
    invalid_rest["student_groups"] = (SAMPLE_DIR / "invalid" / "student_groups.csv").read_bytes()

    rep2, _ = validate_csv_bundle(invalid_rest)
    assert rep2.valid is False
    msgs = "\n".join(i.message for i in rep2.issues)
    assert "courses.csv แถว 2" in msgs
    assert "course_rooms.csv แถว 2" in msgs and "XYZ-01" in msgs
    assert "study_plans.csv แถว 3" in msgs and "MISSING-COURSE" in msgs
    assert "teacher_courses.csv แถว 2" in msgs and "T999" in msgs
    assert "student_groups.csv แถว 2" in msgs


def test_duplicate_rows_inside_file_are_reported():
    bundle = _load_bundle(SAMPLE_DIR / "valid", include_optional=False)

    # Same teacher + same course twice -> warning only (still importable)
    tc = bundle["teacher_courses"].decode("utf-8-sig").rstrip("\n").split("\n")
    bundle_tc = dict(bundle)
    bundle_tc["teacher_courses"] = ("\n".join(tc + [tc[1]]) + "\n").encode("utf-8-sig")
    rep, _ = validate_csv_bundle(bundle_tc)
    assert rep.valid is True
    assert any(i.severity == "warning" and "teacher_courses.csv" in i.message for i in rep.issues)

    # Same course twice in one study plan -> error (hours would be doubled)
    sp = bundle["study_plans"].decode("utf-8-sig").rstrip("\n").split("\n")
    bundle_sp = dict(bundle)
    bundle_sp["study_plans"] = ("\n".join(sp + [sp[1]]) + "\n").encode("utf-8-sig")
    rep2, _ = validate_csv_bundle(bundle_sp)
    assert rep2.valid is False
    assert any(i.severity == "error" and "study_plans.csv" in i.message for i in rep2.issues)


def test_append_mode_warns_on_existing_ids():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.database import Base
    from app.services.csv_importer import commit_dataframes_to_db

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(bind=engine)()

    full = _load_bundle(SAMPLE_DIR / "valid")
    rep, dfs = validate_csv_bundle(full)
    commit_dataframes_to_db(db, dfs)

    # Re-upload only teachers.csv in append mode: every ID already exists -> warning, not error
    rep2, dfs2 = validate_csv_bundle({"teachers": full["teachers"]}, db=db, mode="append")
    assert rep2.valid is True
    assert any(i.severity == "warning" and "มีอยู่แล้วในระบบ" in i.message for i in rep2.issues)
    assert len(dfs2["teachers"]) == 8  # no duplicates created

    # Re-upload course_rooms in append mode -> duplicate link rows are not added twice
    rep3, dfs3 = validate_csv_bundle({"course_rooms": full["course_rooms"]}, db=db, mode="append")
    assert rep3.valid is True
    assert len(dfs3["course_rooms"]) == 10
