# คู่มืออัปโหลดขึ้น GitHub และเปิดเว็บออนไลน์ฟรี (ส่งเป็นลิงก์ได้ทันที)

ทำตาม 4 ขั้นตอนด้านล่างนี้ ใช้เวลาประมาณ 10–15 นาที ไม่มีค่าใช้จ่ายครับ

---

## ขั้นที่ 1: นำโค้ดขึ้น GitHub

1. สมัคร/ล็อกอินที่ [https://github.com](https://github.com)
2. กดปุ่ม **New repository** (มุมขวาบน `+`)
   - ตั้งชื่อ เช่น `vocational-timetable`
   - เลือก **Public** (เพื่อให้ใช้ GitHub Pages ฟรีได้) แล้วกด **Create repository**
3. อัปโหลดโฟลเดอร์โปรเจกต์ `C:\Users\user\.gemini\antigravity\scratch\vocational-timetable` ขึ้น Repo:
   - **วิธีง่ายสุด (แนะนำ):** โหลด **[GitHub Desktop](https://desktop.github.com/)** -> Sign in -> **Add Existing Repository** (หรือ Create repository ในโฟลเดอร์นั้น) -> **Publish repository**
   - *(สำคัญ: ไฟล์ `.gitignore` ที่สร้างไว้จะช่วยไม่ให้อัปโหลด `.venv/`, `node_modules/` และไฟล์ `.db` ขึ้นไปโดยอัตโนมัติ)*

---

## ขั้นที่ 2: สร้างฐานข้อมูล PostgreSQL ฟรีบน Neon

1. ไปที่ [https://neon.tech](https://neon.tech) แล้วกด **Sign in with GitHub**
2. สร้าง Project ใหม่ (เลือก Region เป็น Singapore เพื่อความเร็วในไทย)
3. คัดลอก **Connection string (`DATABASE_URL`)** หน้าตาประมาณนี้:
   ```text
   postgresql://neondb_owner:xxxx@ep-xxxx.ap-southeast-1.aws.neon.tech/neondb?sslmode=require
   ```
   เก็บลิงก์นี้ไว้ใช้ในขั้นที่ 3

---

## ขั้นที่ 3: เปิด Backend (Python + OR-Tools) ออนไลน์บน Render

1. ไปที่ [https://render.com](https://render.com) แล้วกด **Get Started -> GitHub**
2. กด **New +** -> เลือก **Blueprint** (หรือ **Web Service**) -> เชื่อมต่อกับ Repo `vocational-timetable` ของคุณ
   *(ในโปรเจกต์มีไฟล์ `render.yaml` และ `backend/Dockerfile` เตรียมไว้ให้แล้ว)*
3. ในหน้าตั้งค่า **Environment Variables** ให้เพิ่ม 2 ค่า:
   - `DATABASE_URL` = วางลิงก์จาก Neon ในขั้นที่ 2
   - `CORS_ORIGINS` = `*`
4. กด **Deploy** แล้วรอประมาณ 3–5 นาทีจนขึ้นสถานะ **Live**
5. คัดลอกลิงก์ Backend ที่ได้ เช่น `https://vocational-timetable-api.onrender.com`
   *(ลองเปิด `https://.../api/health` ถ้าขึ้น `{"status":"ok",...}` แปลว่าพร้อมใช้งาน!)*

---

## ขั้นที่ 4: เปิดหน้าเว็บ Frontend บน GitHub Pages

1. กลับไปที่หน้า GitHub Repo ของคุณ -> กดแท็บ **Settings**
2. เมนูซ้ายเลือก **Secrets and variables** -> **Actions** -> แท็บ **Variables**
3. กด **New repository variable**:
   - Name: `VITE_API_URL`
   - Value: ลิงก์ Backend จาก Render (เช่น `https://vocational-timetable-api.onrender.com` — **ห้ามมี `/` ปิดท้าย**)
4. เมนูซ้ายเลือก **Pages**:
   - ตรง **Source** เปลี่ยนจาก `Deploy from a branch` เป็น **GitHub Actions**
5. ไปที่แท็บ **Actions** ด้านบน -> คลิก workflow `Deploy Frontend to GitHub Pages` -> กด **Run workflow** (หรือ Push โค้ดใหม่)
6. รอ ~1–2 นาที จะได้ลิงก์เว็บพร้อมส่งให้คนอื่นใช้งานที่:
   ```text
   https://<ชื่อผู้ใช้-GitHub>.github.io/vocational-timetable/
   ```

---

## ข้อควรทราบเมื่อใช้งานลิงก์ออนไลน์ (Free Tier)
* **เปิดครั้งแรกหลังไม่ได้ใช้งานนาน:** Render แพ็กเกจฟรีจะพักเครื่องอัตโนมัติ ดังนั้นการกดครั้งแรกอาจรอประมาณ 30–50 วินาทีเพื่อปลุก Backend (หลังจากนั้นใช้งานได้เร็วปกติ)
* **กรณีเปลี่ยน Backend URL ภายหลัง:** เปิดหน้าเว็บ -> ไปที่เมนู **ตั้งค่า** -> ช่อง **URL ของ Backend API** สามารถวาง URL ใหม่แล้วกดบันทึกได้ทันทีโดยไม่ต้อง Build ใหม่
