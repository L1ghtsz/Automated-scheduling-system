# HANDOFF — ระบบจัดตารางสอนอัตโนมัติ (ปวช.)

> อัปเดตล่าสุด: 2026-12-09 10:30 (+07:00)
> ตำแหน่งโปรเจกต์: `C:\Users\user\.gemini\antigravity\scratch\vocational-timetable`

---

## 1. สถานะปัจจุบัน (สรุปสั้น)

| ส่วน | สถานะ |
|---|---|
| Backend (FastAPI + OR-Tools CP-SAT + SQLite/PostgreSQL) | ✅ เสร็จ, `pytest` ผ่าน 4/4 |
| Frontend (React + Vite + Tailwind + i18n ไทย/EN) | ✅ เสร็จ, `npm run build` ผ่าน |
| หน้านำเข้า CSV แบบช่องเดียว + แยกไฟล์อัตโนมัติจากหัวคอลัมน์ | ✅ เสร็จ |
| ปรับมือถือ: หน้าดูตารางสอน (การ์ดรายวัน + ปุ่ม "ย้าย") และหน้านำเข้า | ✅ เสร็จ (ยังไม่ได้ทดสอบบนมือถือจริง) |
| ทดสอบกับไฟล์ CSV จริง 7 ไฟล์ของผู้ใช้ | ⏳ ผู้ใช้จะทดสอบเองผ่านเว็บ |
| Deploy ขึ้น GitHub Pages + Render + Neon | ⏳ ยังไม่ได้ทำ (ผู้ใช้ต้องสมัคร/ล็อกอินเอง) |
| ติดตั้ง Git บนเครื่อง | ❌ ไม่สำเร็จ (`winget` ต้องการสิทธิ์ Admin/UAC) |

---

## 2. สภาพแวดล้อมบนเครื่องผู้ใช้ (Windows)

- Python 3.12.10 → `%LOCALAPPDATA%\Programs\Python\Python312\python.exe`
- Node.js v26.14.0 → `C:\Program Files\nodejs\` (**ยังไม่อยู่ใน PATH ของ shell เดิม** ให้ใส่ `$env:PATH = "C:\Program Files\nodejs;" + $env:PATH` ก่อน)
- PowerShell ปิด execution policy → ใช้ `npm.cmd` แทน `npm`
- Backend venv: `backend\.venv` (ติดตั้งครบแล้ว)
- Frontend: `frontend\node_modules` (ติดตั้งครบแล้ว)
- Git: **ยังไม่มี** — ผู้ใช้ต้องติดตั้ง Git for Windows หรือ GitHub Desktop เอง

### คำสั่งที่ใช้บ่อย
```powershell
# ทดสอบ Backend
cd backend; .\.venv\Scripts\python.exe -m pytest -v

# Build Frontend
$env:PATH = "C:\Program Files\nodejs;" + $env:PATH; cd frontend; npm.cmd run build

# รันเซิร์ฟเวอร์ (หรือดับเบิลคลิก start_local.bat)
cd backend; .\.venv\Scripts\uvicorn.exe app.main:app --port 8000
cd frontend; npm.cmd run dev -- --port 5173
```
ขณะ handoff นี้ เซิร์ฟเวอร์ทั้งสองกำลังรันอยู่ (นอก sandbox): http://localhost:5173 และ http://127.0.0.1:8000/docs

---

## 3. โครงสร้างไฟล์สำคัญ

```
backend/app/
  models.py, schemas.py, database.py, config.py, main.py
  services/
    csv_importer.py      ← อ่าน/ตรวจ CSV (utf-8-sig → cp874), cross-file FK, commit ลง DB
    plan_matching.py     ← จับคู่ "แผนที่สอนได้" กับแผนของกลุ่มเรียน
    feasibility.py       ← ตรวจความเป็นไปได้ก่อนจัด + แบ่งบล็อกปฏิบัติ
    scheduler_cpsat.py   ← โมเดล CP-SAT (Hard 1–6, Soft 7–10)
    manual_validator.py  ← ตรวจ Hard Constraint ตอนย้ายคาบด้วยมือ
    reports.py           ← ชม.สอน, SD รายแผนก, เปลี่ยนตึก, ช่องว่าง, audit
    pdf_exporter.py      ← PDF A4 แนวนอน ฝังฟอนต์ไทย (fpdf2 + uharfbuzz)
    csv_exporter.py      ← CSV ต้นแบบ, export DB, Excel/CSV ตารางสอน
  routers/               ← import_export, entities, settings, schedule, reports, notifications
backend/sample_data/valid/    ← CSV ตัวอย่างถูกต้อง 7+2 ไฟล์ (ภาค 2/2569)
backend/sample_data/invalid/  ← CSV ผิดโดยตั้งใจ (ทดสอบการแจ้งเตือน)
backend/tests/                ← test_validation.py, test_scheduler.py
frontend/src/
  pages/ImportPage.tsx   ← ช่องวางไฟล์เดียว + detectFileKey() จากหัวคอลัมน์
  pages/TimetablePage.tsx← ตาราง (เดสก์ท็อป) / การ์ดรายวัน (มือถือ) + modal ย้ายคาบ
  i18n/th.json, en.json
.github/workflows/deploy-pages.yml, render.yaml, docker-compose.yml, start_local.bat, README.md
```

---

## 4. การตัดสินใจทางเทคนิคที่ควรรู้

1. **การจับคู่ `แผนที่สอนได้`** (`plan_matching.py`): ตรงตัวกับ `แผ่นงานแผนการเรียน` ของกลุ่ม, หรือ prefix + ตัวคั่น (`ชย.2` ↔ `ชย.2-1`), หรือ `*` / `ทุกแผน` — **ยังไม่ได้ยืนยันกับไฟล์จริงของผู้ใช้** ถ้าไฟล์จริงใช้รูปแบบอื่น ต้องแก้ที่ไฟล์นี้จุดเดียว
2. **ตรวจจับประเภทไฟล์อัตโนมัติ** (`ImportPage.tsx → detectFileKey`): อ่านหัวคอลัมน์แถวแรก ไม่ขึ้นกับชื่อไฟล์ ถ้าหัวคอลัมน์ไม่ตรงจะ fallback ไปดูชื่อไฟล์
3. **ฝั่ง validation**: ไฟล์ที่มีแค่ error ระดับแถว (เช่น ตัวเลขผิด) ยังถูกส่งเข้า cross-file check ต่อ เพื่อให้รายงานปัญหาครบในรอบเดียว; ไฟล์ที่หัวคอลัมน์ขาดจะถูกข้าม
4. **ปฏิบัติ 5 ชม. / 7+ ชม.**: แบ่งเป็นบล็อก 3–4 ชม. (5 ชม. → บล็อกเดียว 5 ชม. ถ้าครึ่งวันยาวพอ, ไม่งั้น 3+2) — ข้อกำหนดเดิมไม่ระบุชัด ควรยืนยันกับผู้ใช้
5. **ชั่วโมงกิจกรรม** นับในภาระครู 2 ชม. ต่อครู (ถ้ารวมกลุ่ม นับครั้งเดียว)
6. **Soft 9 (SD)**: ใน CP-SAT ใช้ `max − min` ต่อแผนกเป็นตัวแทน SD (เพราะ SD ไม่เป็นเชิงเส้น) ส่วนหน้ารายงานคำนวณ SD จริง
7. **Job progress**: เก็บใน memory (`_JOBS` ใน `routers/schedule.py`) — ถ้า deploy หลาย instance ต้องเปลี่ยนเป็น Redis/DB
8. **หน้าดูตาราง/รายงาน**: dropdown แสดงเฉพาะ "รอบที่จัดสำเร็จ" (ถ้ามี) และแปลสถานะเป็นภาษาไทย

---

## 5. คำถามล่าสุดของผู้ใช้ (ตอบแล้ว)

- **รูป dropdown "Run #3 — ภาค 2/2569 (optimal)" คืออะไร?** → ประวัติแต่ละครั้งที่กด "เริ่มจัดตารางอัตโนมัติ" (`optimal` = สำเร็จดีที่สุด, `infeasible` = จัดไม่ได้เพราะเงื่อนไขขัดกัน) แก้แล้วให้แสดงเป็น "รอบที่ #3 … • สำเร็จ (ดีที่สุด)" และซ่อนรอบที่ล้มเหลว
- **ชื่อไฟล์ไม่ตรงกับที่ระบุ อ่านได้ไหม?** → ได้ ระบบดูจากหัวคอลัมน์ในไฟล์ ชื่อในวงเล็บเป็นแค่ป้ายอ้างอิง (ซ่อนบนมือถือแล้ว และมีข้อความอธิบายในหน้า)

---

## 6. งานถัดไป (ลำดับแนะนำ)

1. ให้ผู้ใช้ทดสอบ CSV จริง 7 ไฟล์ → แก้ `plan_matching.py` / `CSV_SPECS` ถ้าคอลัมน์หรือรูปแบบต่างจากที่คาด
2. ทดสอบหน้าเว็บบนมือถือจริง (หน้านำเข้า, ดูตารางสอน, sidebar drawer, หน้ารายงานที่เป็นตารางกว้าง)
3. ปรับหน้ารายงาน/จัดการข้อมูลให้เป็นการ์ดบนมือถือ (ตอนนี้ยังเป็นตารางเลื่อนแนวนอน)
4. ให้ผู้ใช้ติดตั้ง Git → push ขึ้น GitHub → สร้าง Neon DB → deploy Render → ตั้ง `VITE_API_URL` ใน GitHub Actions Variables (ขั้นตอนอยู่ใน `README.md`)
5. ถ้าข้อมูลจริงใหญ่ (หลายสิบกลุ่ม): ตรวจเวลา CP-SAT, อาจต้องเพิ่ม time limit หรือลด soft constraint 7 (เปลี่ยนตึก) ซึ่งสร้างตัวแปรเยอะที่สุด
6. ล้าง deprecation warnings: `class Config` → `ConfigDict` (Pydantic), `ln=1` → `new_x/new_y` (fpdf2), `datetime.utcnow`

---

## 7. ความเสี่ยง / ข้อจำกัดที่รู้อยู่

- Render free tier: sleep เมื่อไม่มีคนใช้ (เปิดครั้งแรกรอ ~30–50 วินาที) และ RAM 512 MB อาจไม่พอสำหรับโมเดล CP-SAT ใหญ่
- PDF บน Linux ใช้ฟอนต์ `fonts-tlwg` (ติดตั้งใน Dockerfile); บน Windows ใช้ Tahoma/Leelawadee — ถ้าต้องการหน้าตาเหมือนกันทุกที่ ให้วาง `NotoSansThai-Regular.ttf` / `-Bold.ttf` ใน `backend/fonts/`
- โหมด Append: โค้ดจะลบตาราง master แล้ว insert ข้อมูลรวม (เก่า+ใหม่) ใหม่ทั้งหมด — ไม่กระทบผลลัพธ์ แต่ `schedule_blocks` ของรอบเก่าอาจอ้างถึงรายการที่ถูกลบ
- ยังไม่มีระบบล็อกอิน/สิทธิ์ผู้ใช้ — ใครมีลิงก์ก็แก้ข้อมูลได้
