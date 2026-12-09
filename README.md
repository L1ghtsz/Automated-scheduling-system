# ระบบจัดตารางสอนอัตโนมัติสำหรับวิทยาลัยอาชีวศึกษา (ระดับ ปวช.)
**Vocational College Automated Timetabling System (OR-Tools CP-SAT + FastAPI + React)**

---

## ความสามารถหลักของระบบ
1. **นำเข้าและตรวจสอบ CSV 7 ไฟล์หลัก + 2 ไฟล์เสริม (UTF-8 BOM / CP874)**
   - รองรับ `teachers.csv`, `teacher_courses.csv`, `courses.csv`, `study_plans.csv`, `student_groups.csv`, `rooms.csv`, `course_rooms.csv` (+ `teacher_settings.csv`, `teacher_unavailable.csv`)
   - ตรวจสอบหัวคอลัมน์ตรงตัว (รวมถึง en-dash `–` ใน `ชื่อ–นามสกุลครู (สมมติ)`), ค่าว่าง, รหัสซ้ำ, ตัวเลข, ความสอดคล้องข้ามไฟล์ (Cross-file FK), ความจุห้อง และการมีครู/ห้องพร้อมสอน
   - แสดง Preview, เลือก Replace / Append, ดาวน์โหลด CSV ต้นแบบ และส่งออกข้อมูลกลับเป็น CSV
2. **อัลกอริทึมจัดตาราง OR-Tools CP-SAT + Pre-flight Feasibility Check**
   - **Hard Constraints 1–6:** ไม่ซ้อนทับ, ครูตรงแผนและสอนคนเดียวทั้งสัปดาห์, ห้องตรงวิชาและความจุพอ, แบ่งบล็อกปฏิบัติ 1–2 ชม. ติดกัน / ≥3 ชม. บล็อกละ 3–4 ชม. (6 ชม. เลือก `3+3` หรือ `6`) / ไม่คร่อมพักเที่ยง, กิจกรรมวันพุธ 14:00–16:00 (เลือกรวมกลุ่มตามแผนได้), ไม่เกินชั่วโมงสูงสุดและไม่ทับเวลาไม่ว่าง
   - **Soft Constraints 7–10 (ปรับน้ำหนักได้):** ลดการเปลี่ยนตึก, ลดช่องว่างระหว่างคาบ, สมดุลภาระงานครูรายแผนก (ลด SD), ไม่เรียนวิชาเดิมซ้ำวัน และจัดทฤษฎีติดปฏิบัติ
3. **UI/UX & Export**
   - แถบเมนูซ้าย 11 หน้า, ธีมขาว–ดำ (Light/Dark mode), สลับภาษา ไทย / English, แจ้งเตือน Toast มุมขวาบน + ศูนย์รวมแจ้งเตือน (กระดิ่ง)
   - แก้ไขตารางแบบ Drag & Drop พร้อมตรวจ Hard Constraints ทันที
   - Export **PDF A4 แนวนอน ฝังฟอนต์ไทย** (รายกลุ่ม/รายครู/รายห้อง/รวมทั้งหมด), **Excel (.xlsx)** และ **CSV**

---

## วิธีที่ 1: ติดตั้งและรันบนเครื่องตัวเอง (Windows)

### สิ่งที่ต้องมี
- **Python 3.11 หรือ 3.12** (`python --version`)
- **Node.js 18 หรือ 20 LTS** (`node --version`)

### ขั้นตอนติดตั้ง (ทำครั้งแรก)
1. **Backend:**
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
   *(หมายเหตุสำหรับ PDF ภาษาไทยบน Windows: ระบบจะค้นหาฟอนต์ใน `backend/fonts/NotoSansThai-Regular.ttf` หรือฟอนต์ `Tahoma`/`Leelawadee UI` ใน `C:\Windows\Fonts\` อัตโนมัติ)*

2. **Frontend:**
   ```powershell
   cd frontend
   npm install
   ```

### การเปิดใช้งาน
- ดับเบิลคลิกไฟล์ `start_local.bat` หรือเปิด 2 เทอร์มินัล:
  - Terminal 1: `cd backend; uvicorn app.main:app --reload --port 8000`
  - Terminal 2: `cd frontend; npm run dev`
- เปิดเบราว์เซอร์ที่ `http://localhost:5173`

### รันทดสอบอัตโนมัติ (Pytest)
```powershell
cd backend
pytest -v
```

---

## วิธีที่ 2: รันด้วย Docker Desktop
```bash
docker compose up --build
```
- Frontend: `http://localhost:5173`
- Backend API: `http://localhost:8000/docs`

---

## วิธีที่ 3: เอาขึ้น GitHub เพื่อรันเป็นเว็บออนไลน์ (ส่งเป็นลิงก์ได้ฟรี)

1. **นำโค้ดขึ้น GitHub**
   ```bash
   git init
   git add .
   git commit -m "Initial commit: Vocational Timetable System"
   git branch -M main
   git remote add origin https://github.com/<USERNAME>/<REPO_NAME>.git
   git push -u origin main
   ```

2. **สร้างฐานข้อมูล PostgreSQL ฟรี (เช่น [Neon.tech](https://neon.tech) หรือ Supabase)**
   - คัดลอก `DATABASE_URL` (เช่น `postgresql://user:pass@host/dbname?sslmode=require`)

3. **Deploy Backend (FastAPI + OR-Tools) บน [Render.com](https://render.com)**
   - กด **New -> Blueprint** (หรือ Web Service) เลือก Repo จาก GitHub (ไฟล์ `render.yaml` พร้อมใช้งานแล้ว)
   - ใส่ Environment Variable:
     - `DATABASE_URL` = URL จาก Neon/Supabase
     - `CORS_ORIGINS` = `*` (หรือ URL ของ GitHub Pages)
   - หลัง Deploy เสร็จ จะได้ลิงก์ Backend เช่น `https://vocational-timetable-api.onrender.com`

4. **เปิด GitHub Pages สำหรับ Frontend**
   - ใน GitHub Repo ไปที่ **Settings -> Secrets and variables -> Actions -> Variables**
   - เพิ่ม Variable ชื่อ `VITE_API_URL` = `https://vocational-timetable-api.onrender.com` (ห้ามมี `/` ท้าย URL)
   - ไปที่ **Settings -> Pages -> Source** เลือก **GitHub Actions**
   - กด Re-run workflow ในแท็บ **Actions** (หรือ Push โค้ดใหม่) -> ได้ลิงก์เว็บพร้อมใช้งานทันทีที่ `https://<USERNAME>.github.io/<REPO_NAME>/`
   *(ผู้ใช้สามารถเปลี่ยน Backend URL ชั่วคราวในหน้า "ตั้งค่า" ของเว็บได้ด้วย)*
