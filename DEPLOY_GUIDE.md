# คู่มือเปิดเว็บออนไลน์ฟรี (มีลิงก์ใช้งานจริง + ดูโค้ดใน GitHub ได้)

ตอนนี้โปรเจกต์รองรับ **All-in-One Docker (`Dockerfile` หลัก)** แล้ว หมายความว่า **เว็บเดียวเปิดได้ทั้งหน้าเว็บ (Frontend) และระบบจัดตาราง (Backend)** โดยไม่ต้องแยกตั้งค่า `VITE_API_URL` หรือกลัวติดปัญหา CORS เลยครับ

---

## วิธีที่ 1 (แนะนำที่สุด — เร็วและแรงกว่า Render มาก): **Hugging Face Spaces (RAM 16 GB ฟรี)** + GitHub

เหมาะมากสำหรับระบบจัดตาราง OR-Tools เพราะแพ็กเกจฟรีได้ **RAM 16 GB + 2 vCPU** (ไม่หน่วง ไม่ค้างเหมือน 512 MB)

1. เอาโค้ดขึ้น GitHub (`https://github.com/L1ghtsz/Automated-scheduling-system`) ตามปกติเพื่อให้คนตรวจดูโค้ดได้
2. สมัคร/ล็อกอินที่ [https://huggingface.co](https://huggingface.co)
3. กด **+ New -> Space**:
   - Name: `automated-scheduling-system`
   - License: `mit`
   - Select the Space SDK: **Docker -> Blank**
   - Visibility: **Public** -> กด **Create Space**
4. เชื่อมข้อมูลฐานข้อมูล (ถ้าต้องการเก็บข้อมูลถาวรเวลา Space รีสตาร์ท):
   - สร้าง PostgreSQL ฟรีที่ [https://neon.tech](https://neon.tech) (Region: Singapore) -> คัดลอก `DATABASE_URL`
   - ในหน้า Space ไปที่ **Settings -> Variables and secrets -> New secret** เพิ่ม `DATABASE_URL` (ถ้าไม่ใส่จะใช้ SQLite ใน Space แทน)
5. ซิงค์โค้ดจาก GitHub ไปที่ Space (เลือกวิธีใดวิธีหนึ่ง):
   - **แบบง่ายในเครื่อง:** เพิ่ม remote ของ HF Space แล้วสั่ง `git push`:
     ```bash
     git remote add hf https://huggingface.co/spaces/<HF_USER>/automated-scheduling-system
     git push hf main
     ```
   - **หรือแบบอัตโนมัติทุกครั้งที่ Push GitHub:** เพิ่ม Secret `HF_TOKEN` ใน GitHub Repo Settings แล้วใช้ GitHub Action sync ไป Space
6. รอ Build ~3–5 นาที -> จะได้ลิงก์เว็บใช้งานจริงที่ `https://<HF_USER>-automated-scheduling-system.hf.space` (ลิงก์เดียวจบ เร็วมาก!)

---

## วิธีที่ 2: รันครบจบในลิงก์เดียวบน **Render.com** (Blueprint All-in-One)

ตอนนี้ `render.yaml` ถูกปรับให้ใช้ `Dockerfile` หลัก (เสิร์ฟทั้ง Frontend + Backend ในเว็บเดียว) แล้ว:

1. สร้างฐานข้อมูล PostgreSQL ฟรีบน [https://neon.tech](https://neon.tech) (เลือก **Singapore** ให้เร็วที่สุด) -> คัดลอก `DATABASE_URL`
2. ไปที่ [https://render.com](https://render.com) -> **New + -> Blueprint** -> เลือก GitHub Repo `Automated-scheduling-system`
3. ใส่ Environment Variable `DATABASE_URL` = ลิงก์จาก Neon
4. กด Deploy -> รอ Build เสร็จ จะได้ลิงก์เว็บเดียวเปิดใช้งานได้ทันทีโดยไม่ต้องใช้ GitHub Pages แยกครับ
   *(หมายเหตุ: Render Free จะพักเครื่องเมื่อไม่มีคนใช้นาน การเปิดครั้งแรกต้องรอ ~40–50 วินาที แต่หน้าเว็บมีแถบแจ้งเตือนบอกสถานะให้แล้ว)*

---

## วิธีที่ 3: ถ้าต้องการส่งลิงก์ด่วนจากเครื่องตัวเอง (เร็ว 100% เท่าเครื่องคอม)

หากต้องการเปิดให้คนตรวจดูเดี๋ยวนี้โดยไม่อยากรอ Cloud Build/Cold Start:
1. เปิด Backend + Frontend บนเครื่องตัวเอง (`start_local.bat`)
2. ติดตั้ง/รัน Cloudflare Tunnel (`cloudflared tunnel --url http://localhost:5173`)
3. จะได้ลิงก์ `https://xxxx.trycloudflare.com` ส่งให้เปิดใช้งานจากที่ไหนก็ได้ทันที (เปิดไว้เฉพาะช่วงให้คนตรวจครับ)
