---
title: "Deployment Guide — Render (Docker Backend) + Vercel (Frontend) + Supabase"
doc_type: guide
project: retail-system
layer: ops
author: notworLe
ai_assisted: true
ai_agent: Antigravity
created: 2026-11-22
updated: 2026-12-22
last_updated_by: Antigravity
version: 1.2.0
status: active
reviewers: []
related_docs:
  - ../render.yaml
  - ../README.md
  - ../backend/docs/README.md
  - ../frontend/docs/README.md
tags: [deploy, render, vercel, docker, supabase, postgresql, storage, production]
---

# Hướng Dẫn Deploy Production: Render (Docker Backend) + Vercel (Frontend) + Supabase

Kiến trúc chuẩn cho **Maison de Lua** (`maisondelua`, Melbourne — AUD):
* **Frontend (Next.js 16)**: **Vercel** (`Root Directory: frontend`)
* **Backend (FastAPI)**: **Render Web Service** chạy **Docker** ([`backend/Dockerfile`](../backend/Dockerfile) + [`render.yaml`](../render.yaml))
* **Database & Media**: **Supabase** — PostgreSQL (Session Pooler IPv4) + Supabase Storage Public Bucket (CDN)
* **Biến Production cục bộ**: lưu trong `.env.production` *(đã được `.gitignore` chặn tuyệt đối, không bao giờ đẩy lên Git; dùng để copy/import vào Render & Vercel)*.

---

## Kiến trúc Production

```mermaid
flowchart LR
    User["Khách hàng & Admin (Melbourne, AU)"] --> Vercel["Frontend Next.js (Vercel — Root: frontend)"]
    Vercel -->|HTTPS API| Render["Backend FastAPI Docker (Render — Root: backend)"]
    Render -->|Session Pooler IPv4 SSL| PG[("Supabase PostgreSQL — ap-southeast-2 Sydney")]
    Render -->|REST Upload HTTPS| Bucket["Supabase Storage (Public Bucket CDN)"]
    Vercel -->|Load Logo & Garment Photos| Bucket
    Render -->|SMTP STARTTLS| Mail["Email Invoice AUD"]
```

---

## Bước 1: Thiết lập Supabase (Database + Storage)

1. Tạo Project trên [Supabase](https://supabase.com), chọn region **Sydney (`ap-southeast-2`)**.
2. **Database URL (cho Render IPv4)**:
   * Vào **Connect → Connection String → Method: Session pooler** (cổng `5432`) hoặc **Transaction pooler** (cổng `6543` — Backend tự tắt prepared statements cho Supavisor và ép `sslmode=require`).
   * Copy **nguyên văn** chuỗi kết nối từ Supabase Dashboard (không tự gõ cụm `aws-0` hay `aws-1`, vì mỗi project được cấp một cluster cố định). Backend tự chuẩn hóa `postgresql://` / `postgres://` → `postgresql+psycopg://`.
3. **Storage Bucket cho ảnh Admin upload**:
   * Vào **Storage → New bucket**: đặt tên `maison-de-lua-media` (hoặc tên khác rồi khai báo vào `SUPABASE_STORAGE_BUCKET`), bật **Public bucket = ON**.
4. Lấy `SUPABASE_URL` và `SUPABASE_SERVICE_ROLE_KEY` tại **Project Settings → API** *(chỉ đặt ở Render Backend, tuyệt đối không đưa lên Vercel Frontend)*.

---

## Bước 2: Deploy Backend Docker lên Render

Dự án có sẵn [`render.yaml`](../render.yaml) khai báo duy nhất service Docker `maison-de-lua-backend` (`rootDir: backend`, `dockerfilePath: ./Dockerfile`, `healthCheckPath: /health`).

1. Đẩy code lên GitHub (`git push origin main`).
2. Vào [Render Dashboard](https://dashboard.render.com) → **New → Blueprint** (hoặc **New → Web Service → Docker** với Root Directory = `backend`).
3. Copy các biến Backend từ file `.env.production` của bạn vào **Render → Environment** *(Render hỗ trợ nút "Add from .env" — chỉ paste các biến Backend bên dưới)*:

| Biến trên Render (Backend) | Ghi chú |
| :--- | :--- |
| `DATABASE_URL` | Chuỗi **Session pooler** của Supabase (`?sslmode=require`) |
| `CORS_ORIGINS` | Domain Vercel của bạn, vd: `https://maisondelua.vercel.app` (nhiều domain cách nhau bằng dấu phẩy, không có `/` cuối) |
| `ADMIN_EMAIL` | Email đăng nhập `/admin` |
| `ADMIN_PASSWORD` | Mật khẩu đăng nhập `/admin` |
| `JWT_SECRET` | Chuỗi bí mật ≥ 32 ký tự |
| `SUPABASE_URL` | `https://<project-ref>.supabase.co` |
| `SUPABASE_SERVICE_ROLE_KEY` | Secret `service_role` key từ Supabase |
| `SUPABASE_STORAGE_BUCKET` | `maison-de-lua-media` *(hoặc tên bucket bạn đã tạo)* |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | *(Tùy chọn)* SMTP gửi hóa đơn email AUD thật |

4. Chờ Docker build xong và kiểm tra `https://<render-backend-url>/health` → `{"status": "healthy", "database": "connected"}`.

---

## Bước 3: Deploy Frontend lên Vercel

1. Vào [Vercel Dashboard](https://vercel.com) → **Add New → Project** → chọn repo `Stoe`.
2. **Root Directory**: chọn **`frontend`** *(quan trọng!)*.
3. Framework Preset: **Next.js** (Vercel tự nhận diện `next.config.ts` và `postcss.config.mjs`).
4. **Environment Variables** trên Vercel (chỉ cần đúng 2 biến sau từ `.env.production`, **KHÔNG** paste `DATABASE_URL` hay `SUPABASE_SERVICE_ROLE_KEY` lên Vercel!):

| Biến trên Vercel (Frontend) | Giá trị |
| :--- | :--- |
| `NEXT_PUBLIC_API_URL` | `https://<render-backend-url>` *(không có `/` cuối)* |
| `INTERNAL_API_URL` | `https://<render-backend-url>` *(không có `/` cuối)* |

5. Bấm **Deploy**. Sau khi Vercel cấp domain thật (vd `https://maisondelua.vercel.app`), nhớ quay lại **Render → `CORS_ORIGINS`** cập nhật khớp chính xác domain Vercel đó (và redeploy nếu cần).

---

## Bước 4: Kiểm tra bảo mật & nghiệm thu Production

* [ ] `.env.production` nằm trong `.gitignore` (không bao giờ commit lên Git).
* [ ] Không có biến `SUPABASE_SERVICE_ROLE_KEY`, `DATABASE_URL`, `JWT_SECRET` nào bị khai báo trên Vercel.
* [ ] `GET https://<render-backend-url>/api/v1/site-settings` trả về `Maison de Lua` và `AUD`.
* [ ] Mở `https://<vercel-domain>/admin` → đăng nhập → thử upload 1 ảnh mới → kiểm tra URL trả về trỏ tới `https://<project-ref>.supabase.co/storage/v1/object/public/...`.

---

## Bước 5: Xử lý sự cố thường gặp (Troubleshooting)

### Lỗi `FATAL: (ENOTFOUND) tenant/user postgres.<ref> not found`
Lỗi này đến từ **Supabase Supavisor Pooler** (thường **không phải** do sai mật khẩu) và xảy ra do một trong 3 nguyên nhân:
1. **Project Supabase Free Tier bị tự động PAUSE (phổ biến nhất)**: Sau **7 ngày không có truy vấn DB**, Supabase tự tạm dừng project, gỡ bỏ DNS (`<ref>.supabase.co` trả về `NXDOMAIN`) và đóng routing trên pooler.
   * **Cách sửa**: Mở [Supabase Dashboard](https://supabase.com/dashboard) → chọn project → bấm **Restore project** → chờ 2–3 phút tới khi trạng thái là **Active** → quay lại Render bấm **Manual Deploy / Restart**.
2. **Project cũ đã bị xóa hoặc đổi sang Project mới**:
   * **Cách sửa**: Lấy lại đồng bộ 3 biến mới trên Supabase (`DATABASE_URL` từ **Connect → Session pooler**, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`), tạo bucket public `maison-de-lua-media`, rồi cập nhật lại trên **Render → Environment** và `.env.production`.
3. **Sai cụm host pooler (`aws-0` vs `aws-1`) hoặc thiếu `<project-ref>` trong username**:
   * **Cách sửa**: Không tự gõ hostname; copy nguyên văn URI trong **Connect → Session pooler (5432)** hoặc **Transaction pooler (6543)** (username phải có dạng `postgres.<project-ref>`).

> **Mẹo chống Supabase Free Tier tự Pause**: Endpoint `GET /health` của Backend thực hiện ping nhẹ `SELECT 1` vào PostgreSQL. Bạn có thể đặt lịch ping `https://<render-backend-url>/health` mỗi 3–5 ngày (bằng [cron-job.org](https://cron-job.org) hoặc UptimeRobot miễn phí) để Supabase luôn ghi nhận có hoạt động DB.

---

## Lịch sử thay đổi

| Version | Ngày | Người sửa | Agent | Mô tả thay đổi |
| :--- | :--- | :--- | :--- | :--- |
| 1.2.0 | 2026-12-22 | notworLe | Antigravity | Bổ sung hỗ trợ Supavisor Transaction Pooler, `/health` DB ping, và mục Troubleshooting lỗi `ENOTFOUND tenant/user not found` |
| 1.1.0 | 2026-11-22 | notworLe | Antigravity | Chốt kiến trúc Render (Docker Backend only) + Vercel (Frontend) + Supabase và hướng dẫn dùng `.env.production` |
| 1.0.0 | 2026-11-22 | notworLe | Antigravity | Khởi tạo hướng dẫn deploy Render + Supabase |
