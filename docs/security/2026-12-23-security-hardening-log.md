---
title: "Security Hardening Log (#1–#10) — Maison de Lua (Stoe)"
doc_type: report
project: retail-system
layer: all
author: notworLe
ai_assisted: true
ai_agent: Antigravity
created: 2026-12-23
updated: 2026-12-24
last_updated_by: Antigravity
version: 1.0.1
status: active
reviewers: []
related_docs:
  - ../../.agents/rules/SECURITY_PHASE.md
  - ../../.agents/rules/AI_DELEGATION_LOOP.md
  - ../../docs/DEPLOY_RENDER_SUPABASE.md
tags: [security, audit, hardening, owasp, fastapi, nextjs, docker]
---

# Security Hardening Log — Maison de Lua (`#1`–`#10`)

> **Lưu ý bảo mật tài liệu:**
> File này chỉ ghi nhận các hạng mục đã vá và kết quả kiểm chứng — tuyệt đối không ghi secret, password, connection string hay API key thật vào đây.

**Ngày thực hiện:** `2026-12-23`
**Chuẩn đối chiếu:** [`.agents/rules/SECURITY_PHASE.md`](../../.agents/rules/SECURITY_PHASE.md) (Phê duyệt L1 trực tiếp bởi Kỹ sư)

---

## 1. Bảng tổng hợp 10 hạng mục bảo mật đã vá (`#1`–`#10`)

| # | Mức độ cũ | Hạng mục & Rủi ro trước khi sửa | Giải pháp đã triển khai | File đã sửa / tạo mới |
| :-: | :---: | :--- | :--- | :--- |
| **#1** | 🔴 Cao | **Thanh toán thẻ giả lập tự đánh dấu `paid`:** `POST /api/v1/checkout` tin `payment_method="card"` từ client để chốt `paid` + `confirmed` miễn phí, đồng thời form FE thu thập 16 số thẻ + CVC thô (rủi ro PCI-DSS). | Khóa toàn bộ checkout ở trạng thái `pending` cho tới khi cổng thanh toán có webhook xác thực hoặc Admin đối chiếu (`PAYMENT_PROVIDER=manual`). Gỡ các ô nhập số thẻ/CVC thô khỏi `checkout/page.tsx`, thay bằng hướng dẫn thanh toán qua link/máy EFTPOS xác thực. | `backend/app/routers/public.py`, `backend/app/config.py`, `frontend/src/app/checkout/page.tsx`, `render.yaml` |
| **#2** | 🔴 Cao | **Secret & mật khẩu mặc định Fail-Open ở Production:** `config.py` có fallback `admin123` và chuỗi `JWT_SECRET` công khai; quên set env trên server sẽ cho phép kẻ tấn công tự ký JWT Admin. | Chuyển cấu hình sang **`pydantic-settings`** + `SecretStr`; thêm `validate_production_settings()` **fail-fast** (từ chối khởi động) khi `APP_ENV=production` / `RENDER=true` nếu `JWT_SECRET < 32` ký tự, `ADMIN_PASSWORD < 12` ký tự hoặc dùng mật khẩu/secret mặc định, hoặc `CORS_ORIGINS=*`. | `backend/app/config.py`, `backend/main.py`, `render.yaml`, `.env.example`, `compose.yml` |
| **#3** | 🔴 Cao | **Lộ PII & dò mã hóa đơn công khai:** `GET /api/v1/invoices/{invoice_number}` trả tên, email, SĐT, địa chỉ ship, HTML hóa đơn không cần xác thực; mã đơn cũ chỉ có 32-bit random / số thứ tự. | Nâng entropy mã đơn lên 64-bit (`secrets.token_hex(8)`); sinh thêm **192-bit HMAC-SHA256 `invoice_access_token`** (stateless, không cần `ALTER TABLE` trên Supabase hiện có). `GET /api/v1/invoices/{id}` bắt buộc `?token=<valid>` hoặc phiên Admin, trả `404` nếu sai/thiếu để chống cả rò rỉ PII lẫn dò mã đơn. | `backend/app/security.py`, `backend/app/routers/public.py`, `backend/app/schemas.py`, `frontend/src/lib/api.ts`, `frontend/src/types/index.ts` |
| **#4** | 🔴 Cao | **Thiếu Rate Limiting:** `/api/v1/auth/login`, `/api/v1/checkout`, `/api/v1/invoices/*` dễ bị brute-force mật khẩu Admin hoặc spam khóa lịch kho áo. | Triển khai `SlidingWindowLimiter` (hỗ trợ `X-Forwarded-For` sau reverse proxy Render, trả `HTTP 429` + `Retry-After`): Login `5/phút` (theo IP & email), Refresh `20/phút`, Checkout `10/phút`, Invoice `15/phút`, Availability `60/phút`. | `backend/app/rate_limit.py`, `backend/app/routers/auth.py`, `backend/app/routers/public.py`, `backend/app/config.py` |
| **#5** | 🟠 Trung bình | **Tự viết JWT & PBKDF2 120k vòng; Access Token 24h không có Refresh/Revoke:** Vi phạm nguyên tắc không tự viết crypto; đăng xuất không thu hồi token ở server. | Chuyển sang **`argon2-cffi` (Argon2id)** (kèm cơ chế tự động nâng cấp hash PBKDF2 cũ sang Argon2id khi admin đăng nhập); dùng **`PyJWT`** (`HS256`, `require=["exp","sub","iat","type"]`) với **Access Token 15 phút** + **Refresh Token 7 ngày** lưu SHA-256 trong bảng `admin_refresh_tokens` (tự xoay vòng khi refresh & thu hồi thật khi logout). | `backend/pyproject.toml`, `backend/app/models.py`, `backend/app/security.py`, `backend/app/routers/auth.py` |
| **#6** | 🟠 Trung bình | **Admin Token lưu trong `localStorage`:** Dễ bị đánh cắp nếu dính XSS. | Xóa hoàn toàn `TOKEN_STORAGE_KEY` & `localStorage` cho auth. Chuyển sang **3 cookie `HttpOnly`** (`mdl_access`, `mdl_refresh`, `mdl_csrf`) tự bật `Secure` + `SameSite=None` cho cross-site HTTPS (Vercel ↔ Render) / `SameSite=Lax` cho localhost, kết hợp **CSRF Double-Submit (`X-CSRF-Token` giữ trong RAM + kiểm tra `Origin`)** và tự silent-refresh trên `401`. | `backend/app/security.py`, `backend/app/routers/auth.py`, `frontend/src/lib/api.ts`, `frontend/src/app/admin/page.tsx`, `frontend/src/components/admin/*.tsx` |
| **#7** | 🟠 Trung bình | **Container chạy bằng `root` & build chưa khóa lockfile:** Cả `backend/Dockerfile` và `frontend/dockerfile` đều chạy quyền root, cài gói thả nổi. | `backend/Dockerfile` cài qua `uv sync --frozen` từ `uv.lock`, tạo user hệ thống non-root `USER appuser`. `frontend/dockerfile` build multi-stage Node 22 với `npm ci`, `npm run build`, chạy dưới `USER node` + bổ sung `frontend/.dockerignore`. | `backend/Dockerfile`, `frontend/dockerfile`, `frontend/.dockerignore` |
| **#8** | 🟠 Trung bình | **Thiếu giới hạn input, đọc upload hết vào RAM & Race Condition đặt trùng lịch:** Trường text không `max_length`, URL chưa chặn `javascript:`, upload gọi `file.read()` 1 lần, checkout chưa khóa row DB. | Đặt `max_length` cho `shipping_address`, `notes`, `description`, `items` (≤20), `images` (≤20), chặn URL `javascript:`/`data:` qua validator; đọc upload theo chunk `64 KB` dừng ngay khi vượt `8 MB`; thêm `with_for_update()` theo thứ tự ID cố định trên PostgreSQL khi checkout để chống đặt trùng 1-day gap. | `backend/app/schemas.py`, `backend/app/routers/admin.py`, `backend/app/routers/public.py` |
| **#9** | 🟠 Trung bình | **Chưa quét CVE thư viện định kỳ (`pip-audit`, `npm audit`):** Thiếu tự động hóa trong CI và tồn tại CVE mức critical ở `cross-spawn` (frontend). | Cài `pip-audit`, chạy quét thật & xử lý sạch bằng `npm audit fix` (vá `cross-spawn` critical và `minimatch` moderate); thêm bước `uv run pip-audit` và `npm audit --audit-level=high` vào GitHub Actions CI. | `backend/pyproject.toml`, `backend/uv.lock`, `frontend/package-lock.json`, `.github/workflows/ci.yml` |
| **#10** | 🟡 Thấp | **CORS rộng & thiếu HTTP Security Headers / Global Error Handler:** `allow_methods=["*"]`, `allow_headers=["*"]`, chưa có `X-Content-Type-Options`, `X-Frame-Options`, `HSTS`, giới hạn body, ẩn OpenAPI docs ở prod. | Thu hẹp `allow_methods` & `allow_headers` rõ ràng; thêm middleware gắn `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, `Strict-Transport-Security` (HTTPS/prod), giới hạn `Content-Length` (1 MB JSON / 10 MB upload → `413`), tắt `/docs`/`/redoc` ở production, và global exception handler trả lỗi chung không lộ stack trace. Gắn security headers tương tự trong `frontend/next.config.ts`. | `backend/main.py`, `frontend/next.config.ts` |

---

## 2. Kết quả kiểm chứng (Security Gate — Mục 10)

- **Backend Lint:** `cd backend && uv run ruff check .` → **PASS (`All checks passed!`)**
- **Backend Tests (gồm `test_security_hardening_suite`):** `cd backend && uv run pytest -v` → **PASS (`10 passed`)**
  - Đã kiểm thử tự động: Security Headers, `413` payload limit, Argon2id + nâng cấp tự động PBKDF2 cũ, Cookie `HttpOnly` + bắt buộc `X-CSRF-Token` & `Origin`, chặn `javascript:` URL, Invoice access token `404`/`200`, Refresh Token Rotation + chống replay + thu hồi khi Logout, Rate Limit `429` + `Retry-After`, và Fail-Fast Production Config.
- **Backend Dependency Audit:** `cd backend && uv run pip-audit` → **PASS (`No known vulnerabilities found`)**
- **Frontend Dependency Audit:** `cd frontend && npm audit --audit-level=high` (sau `npm audit fix`) → **PASS (`found 0 vulnerabilities`)**
- **Frontend Lint, Typecheck & Build:** `eslint` + `tsc --noEmit` + `next build --webpack` → **PASS (`0 errors`, 11/11 routes)**

---

## 3. Lưu ý QUAN TRỌNG trước khi Deploy Production lên Render

Do Fix **#2 (Fail-Fast Production Secrets)** đã bật trong `render.yaml` (`APP_ENV: production`):
1. Trên **Render Dashboard → Environment**, hãy đảm bảo:
   - **`ADMIN_PASSWORD`** có ít nhất **12 ký tự** và **KHÔNG** để `admin123` (nếu còn để `admin123`, Backend sẽ chủ động từ chối khởi động để bảo vệ tài khoản Admin!).
   - **`JWT_SECRET`** là chuỗi ngẫu nhiên ≥ **32 ký tự**.
   - **`CORS_ORIGINS`** ghi đúng domain HTTPS của Vercel (vd: `https://luamelbourne.vercel.app`, không dấu `/` cuối, không dùng `*`).
2. Nếu Admin đã từng tồn tại trong PostgreSQL Supabase từ trước với hash PBKDF2 cũ: bạn vẫn đăng nhập bình thường (nhưng nên đổi mật khẩu mạnh trên Supabase/Render) — ngay lần login đầu tiên hệ thống sẽ **tự nâng cấp hash trong DB sang Argon2id**.

---

## Lịch sử thay đổi

| Version | Ngày | Người sửa | Agent | Mô tả thay đổi |
| :--- | :--- | :--- | :--- | :--- |
| 1.0.1 | 2026-12-24 | notworLe | Antigravity | Mở theo dõi Git cho log bảo mật theo yêu cầu người dùng |
| 1.0.0 | 2026-12-23 | notworLe | Antigravity | Ghi nhận toàn bộ quá trình vá bảo mật #1–#10 theo `SECURITY_PHASE.md`, kết quả audit & lưu ý deploy production |
