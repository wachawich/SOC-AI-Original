# SOC AI Suggestion — AI-Powered Security Observability

[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688?style=flat-square&logo=fastapi)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/Frontend-React-61DAFB?style=flat-square&logo=react)](https://reactjs.org/)
[![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL-336791?style=flat-square&logo=postgresql)](https://www.postgresql.org/)
[![Docker](https://img.shields.io/badge/Deployment-Docker-2496ED?style=flat-square&logo=docker)](https://www.docker.com/)

**SOC AI Suggestion** คือระบบ Middleware ที่เปลี่ยนการวิเคราะห์ Alert จากคนเป็น AI โดยใช้ Local LLM (Ollama) เพื่อความปลอดภัยของข้อมูลสูงสุด ช่วยให้ทีม SOC Tier 1 ทำงานได้เร็วขึ้นและแม่นยำขึ้น

---

## 🚀 Key Features

- **AI Analysis Pipeline:** รับ Alert จาก SOAR ผ่าน API และวิเคราะห์ด้วย `qwen2.5` หรือ `llama3.1`
- **JSON Response Mode:** รองรับการตอบกลับแบบ Structured JSON เพื่อเชื่อมต่อระบบ Automation ของ SOAR
- **Admin Dashboard:** ติดตามสถานะงาน, ปริมาณ Token ที่ใช้ (Total/Avg), และความเร็วในการวิเคราะห์
- **Audit Traceability:** บันทึกประวัติการใช้งานทุกขั้นตอน (Login, API Call, Deletion)
- **Automated Data Retention:** ระบบล้างข้อมูลเก่าอัตโนมัติ (Jobs/Logs) กำหนดได้จาก `.env`
- **Security First:** รองรับ API Key Auth, JWT Session และสิทธิ์การใช้งานแยกตาม Role (Admin/Analyst/Read-only)

---

## 🛠 Tech Stack

- **Backend:** FastAPI (Python 3.11+) + SQLAlchemy (Async)
- **Worker:** ARQ (Redis-based queue)
- **Frontend:** React + Vite + Tailwind/Modern CSS
- **AI Engine:** Ollama (Local API)
- **Infrastructure:** Docker Compose (PostgreSQL, Redis, Nginx)

---

## 📦 Getting Started (Production)

### 1. Prerequisites
- Docker & Docker Compose v2.x
- RAM: Minimum 16GB (Recommended 32GB for 7B+ models)
- Disk: 20GB+ (For models and logs)

### 2. Deployment
```bash
# Clone the repository
git clone <your-repo-url>
cd "SOC AI"

# Configure environment
cp .env.example .env
# Edit .env and change: POSTGRES_PASSWORD, JWT_SECRET_KEY, DEFAULT_ADMIN_PASSWORD

# Start the system
docker compose up -d --build

# Pull the model
docker compose exec soc-ollama ollama pull qwen2.5:7b

# Initialize Database
docker compose exec soc-backend python scripts/init_db.py
```

### 3. Monitoring
- **Dashboard:** `http://localhost:3000`
- **API Documentation:** `http://localhost:8000/docs`
- **Logs:** `docker compose logs -f soc-worker`

---

## 📖 Documentation
สำหรับรายละเอียดการตั้งค่าแบบเจาะลึก, การเชื่อมต่อกับ SOAR, และการดูแลรักษาระบบ (Maintenance):
- [Developer & Operator Manual (Markdown)](SOC_AI_Manual.md)
- [Project Blueprint (Blueprint)](SOC_AI_Project_Blueprint.md)

---

## ⚠️ Important for Production
- **Change Default Password:** เข้าไปที่หน้า Users และเปลี่ยนรหัสผ่านของ `admin` ทันที
- **Firewall:** เปิดเฉพาะ Port 3000 (Frontend) และ 8000 (API) ให้กับ IP ที่ได้รับอนุญาตเท่านั้น
- **SSL/TLS:** แนะนำให้รันหลัง Reverse Proxy (เช่น Nginx Proxy Manager หรือ Cloudflare Tunnel) เพื่อความปลอดภัย

---
**Version:** 1.3.0 | **Last Updated:** 2026-05-14
