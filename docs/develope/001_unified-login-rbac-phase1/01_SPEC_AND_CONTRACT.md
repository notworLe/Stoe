---
title: "01 — Technical Spec, DB Options & API Contract (Unified /login Phase 1)"
doc_type: architecture
project: retail-system
layer: all
author: notworLe
ai_assisted: true
ai_agent: Antigravity
created: 2026-12-24
updated: 2026-12-24
last_updated_by: Antigravity
version: 1.0.0
status: draft
reviewers: []
related_docs:
  - README.md
  - 02_TASKS_AND_SECURITY_GATE.md
  - ../../../.agents/rules/AI_DELEGATION_LOOP.md
  - ../../../.agents/rules/SECURITY_PHASE.md
  - ../../../docs/BUSINESS_REQUIREMENT.md
tags: [spec, contract-first, rbac, auth, fastapi, nextjs, postgresql]
---

# 01 — Technical Spec, DB Schema & API Contract (Chặng 1)

## 1. Bối cảnh hiện tại trong mã nguồn (Baseline ngày 2026-12-24)

Trước khi thiết kế Chặng 1, hệ thống đã hoàn tất Security Hardening `#1`–`#10`:
- **Backend** (`backend/app/security.py`, `backend/app/routers/auth.py`, `backend/app/rate_limit.py`):
  - Password hash bằng **Argon2id** (tự rehash PBKDF2 cũ khi login).
  - **PyJWT** Access Token (`15m`, payload gồm `sub`, `email`, `role`, `type="access"`) + **Refresh Token** (`7d`, lưu SHA-256 trong DB, hỗ trợ rotation & revoke khi logout).
  - **3 HttpOnly Cookie** (`mdl_access`, `mdl_refresh`, `mdl_csrf`) + **CSRF Double-Submit** (`X-CSRF-Token` + kiểm tra `Origin`).
  - **Rate limit** cho `/api/v1/auth/login` (`5 req/phút` theo cả IP và email) và `/api/v1/auth/refresh` (`20 req/phút`).
  - **Điểm cần siết chặt cho RBAC:** `_resolve_admin_from_token()` trong `backend/app/security.py` hiện mới kiểm tra bản ghi tồn tại trong DB, **chưa kiểm tra `user.role == "admin"`**.
- **Frontend** (`frontend/src/lib/api.ts`, `frontend/src/app/admin/page.tsx`):
  - Đã chuyển sang `credentials: "include"`, lưu `X-CSRF-Token` trong RAM và tự silent-refresh khi gặp `401` (không còn dùng `localStorage`).
  - **Điểm cần thay đổi ở Chặng 1:** `/admin` đang nhúng form login riêng (`placeholder="admin@maisondelua.com.au"`), chưa có trang `/login` chung, chưa có `AuthContext`, chưa có `robots.ts` và `noindex`.

---

## 2. Mục tiêu & Ranh giới phạm vi (Scope)

### In-Scope (Chặng 1)
1. **Unified `/login` Page**: Một cổng đăng nhập duy nhất cho mọi vai trò, tuân thủ Warm Ivory editorial design (`MASTER.md`, không bo góc, không hardcode màu hex, không lộ chữ "Admin").
2. **Optional Sign-In Entry trên Header & Mobile Menu**: Hiển thị tinh tế nút `SIGN IN` (khi chưa đăng nhập); khi đã đăng nhập hiển thị theo role:
   - `admin`: hiện link `STUDIO` (dẫn tới `/admin`) + nút `SIGN OUT`.
   - `customer` (chuẩn bị sẵn nhánh cho Chặng 2): hiện tên/email gọn + `SIGN OUT`, **tuyệt đối không hiển thị bất kỳ link Admin nào**.
   - **90% khách Guest** không bị bắt buộc đăng nhập ở bất kỳ bước nào trong `/product` hay `/checkout`.
3. **Ẩn hoàn toàn cửa login trên `/admin`**:
   - Gỡ form sign-in khỏi `frontend/src/app/admin/page.tsx`.
   - Khi người chưa đăng nhập hoặc `user.role !== "admin"` truy cập `/admin` → kích hoạt `notFound()` trả giao diện **404 Not Found** chuẩn của storefront.
4. **Siết chặt RBAC tại Backend**:
   - Tách dependency `get_current_user` (chỉ yêu cầu phiên đăng nhập hợp lệ) và `get_current_admin` / `require_admin` (bắt buộc `role == "admin"`, trả `403 Forbidden` nếu đã login nhưng sai role).
   - Mọi route trong `backend/app/routers/admin.py` tiếp tục bảo vệ bằng `require_admin`.
5. **Chống index & chống lộ email admin**:
   - Tạo `frontend/src/app/robots.ts` (`Disallow: /admin`) và `frontend/src/app/admin/layout.tsx` (`robots: { index: false, follow: false }`).
   - Không hiển thị email admin thật trong placeholder form `/login` (dùng placeholder trung tính như `you@example.com`).

### Out-of-Scope (Chuyển sang Chặng 2)
- Trang đăng ký tài khoản khách hàng (`/register`) và API `POST /api/v1/auth/register`.
- Trang tài khoản khách hàng (`/account`) xem lịch sử thuê áo & hóa đơn.
- Tự điền thông tin từ profile vào `/checkout`.
- Xác thực email (Email Verification), Quên mật khẩu (Forgot Password), 2FA/TOTP cho Admin, Mã giảm giá thành viên.

---

## 3. Luồng hoạt động (User & Admin Flow)

```mermaid
flowchart TD
    V["Khach / Nhan vien truy cap website"] --> G{"Duong dan?"}

    G -->|"/, /product, /checkout"| SF["Storefront + Guest Checkout (khong bat login)"]
    G -->|"/login"| LP["Trang /login chung (UI trung tinh)"]
    G -->|"/admin"| AG["Kiem tra phien qua GET /api/v1/auth/me"]

    LP --> SUB["POST /api/v1/auth/login (Email + Password)"]
    SUB -->|Sai thong tin / Rate limit| ERR["401 Invalid email or password / 429"]
    SUB -->|Hop le: Set HttpOnly Cookies + CSRF| ROLE{"Kiem tra user.role tu Backend"}

    ROLE -->|"role == admin"| TOA["Dieu huong toi /admin (Studio Console)"]
    ROLE -->|"role == customer"| TOC["Dieu huong toi / (hoac ?next hop le, Chặng 2 la /account)"]

    AG -->|"Chua login (401) hoac role != admin"| NF["Tra trang 404 Not Found (khong lo form admin)"]
    AG -->|"Hop le & role == admin"| CONSOLE["Render Admin Studio Console"]
```

### Quy tắc điều hướng an toàn (Chống Open Redirect)
- Nếu `/login` nhận query `?next=...`, chỉ chấp nhận **đường dẫn nội bộ bắt đầu bằng một dấu `/`** (không bắt đầu bằng `//`, không chứa `http://` hay `https://`).
- Không bao giờ tự động đưa `customer` vào `?next=/admin` (nếu `role !== "admin"` và `next` bắt đầu bằng `/admin`, ép chuyển về `/`).

---

## 4. Thiết kế Database (L1 — Hai phương án để Kỹ sư duyệt)

> **Lưu ý hạ tầng thực tế:** Backend hiện khởi tạo bảng bằng `Base.metadata.create_all()` trong `backend/main.py` và **chưa cài đặt Alembic**. `create_all()` chỉ tạo bảng mới, **không tự chạy `ALTER TABLE`** trên bảng đã tồn tại ở PostgreSQL/Supabase.

### Phương án 1: Nâng cấp sạch sang bảng `users` ngay ở Chặng 1 (Khuyên dùng nếu muốn kiến trúc sạch dài hạn)
- Tạo bảng `users` (`id`, `email` UNIQUE, `full_name`, `password_hash`, `role` CHECK IN `('customer', 'staff', 'admin')`, `is_active` BOOLEAN DEFAULT TRUE, `created_at`, `updated_at`).
- Tạo bảng `user_refresh_tokens` (`id`, `user_id` FK `users.id` ON DELETE CASCADE, `token_hash` UNIQUE, `expires_at`, `revoked_at`, `created_at`).
- Thêm cột nullable `user_id` (`INTEGER NULL REFERENCES users(id) ON DELETE SET NULL`, có index) vào `bookings` và `transactions` để sẵn sàng cho Chặng 2 (Guest checkout giữ `user_id = NULL`).
- Có script migration SQL (`upgrade` + `downgrade`) copy toàn bộ tài khoản từ `admin_users` → `users` giữ nguyên `password_hash` (Argon2id/PBKDF2), **không xóa bảng cũ ngay** để an toàn rollback.
- **Đánh đổi:** Cần chạy bước migration có kiểm soát trên DB local & Supabase trước khi deploy bản mới.

### Phương án 2: Zero-Migration cho Chặng 1 (Nhanh nhất, không đụng Supabase ngay)
- Giữ nguyên bảng `admin_users` (đã có cột `role: String(40)`) và `admin_refresh_tokens` ở Chặng 1.
- Chỉ bổ sung kiểm tra cứng `role == "admin"` trong `get_current_admin` + trả schema chuẩn hóa `AuthUserResponse` (`id`, `email`, `full_name`, `role`, `csrf_token`).
- Toàn bộ việc đổi sang bảng `users`, thêm `is_active`, thêm `bookings.user_id` thực hiện một lần duy nhất cùng Alembic ở Chặng 2 (khi mở `/register` & `/account`).
- **Đánh đổi:** Tên bảng trong DB vẫn là `admin_users` trong suốt Chặng 1, nhưng **0 rủi ro downtime trên Supabase** và triển khai rất gọn.

---

## 5. Hợp đồng API (Contract-First)

Áp dụng nhất quán cho cả Phương án 1 & 2, tương thích ngược tối đa với Backend vừa hardening:

| Method & Path | Auth | Request | Response (`200`) | Lỗi cần xử lý |
| :--- | :--- | :--- | :--- | :--- |
| `POST /api/v1/auth/login` | Public + Rate limit (`5/min` IP & email) | `{ "email": EmailStr, "password": str }` | Set 3 HttpOnly cookies (`mdl_access`, `mdl_refresh`, `mdl_csrf`) + JSON `{ "token_type": "cookie", "csrf_token": str, "user": AuthUserResponse, "admin": AuthUserResponse \| null }` *(giữ alias `admin` tạm thời nếu cần tránh vỡ test cũ, hoặc đổi đồng bộ sang `user`)* | `401` (thông báo chung `"Invalid email or password."`), `403` (nếu `is_active=false`), `422`, `429` |
| `POST /api/v1/auth/refresh` | `mdl_refresh` cookie + `Origin` check + Rate limit (`20/min`) | (empty body) | Rotate refresh cookie + set access/csrf cookies + JSON giống `/login` | `401`, `403`, `429` |
| `POST /api/v1/auth/logout` | Cookie + `X-CSRF-Token` (nếu có cookie CSRF) | (empty body) | Revoke refresh token trong DB + clear 3 cookies + `{ "message": "Signed out successfully." }` | `403` (sai CSRF/Origin) |
| `GET /api/v1/auth/me` | `get_current_user` (`mdl_access` cookie hoặc Bearer) | — | `AuthUserResponse`: `{ "id": int, "email": str, "full_name": str, "role": "customer" \| "staff" \| "admin", "csrf_token": str \| null }` | `401` |
| `GET/POST/PUT/PATCH/DELETE /api/v1/admin/*` | `require_admin` (`get_current_user` + `role == "admin"` + CSRF cho mutation) | Giữ nguyên contract hiện có | Giữ nguyên | `401` (chưa login), `403` (đăng nhập bằng `customer` cố gọi API admin) |

### Lưu ý về Contract `LoginResponse`
- Đề xuất dùng field chính là **`user: AuthUserResponse`** (thay vì `admin`), vì cổng `/login` giờ phục vụ chung cho mọi vai trò.
- Mọi kiểm tra role trên Backend dựa trên **DB record hiện tại** (không chỉ tin claim `role` trong JWT cũ), đảm bảo nếu thu hồi quyền admin trong DB thì có hiệu lực ngay.

---

## 6. Thiết kế Frontend & Lưu ý Hạ tầng (Next.js 16 + Vercel ↔ Render)

### 6.1. Thành phần mới & cập nhật
1. **`AuthContext` (`frontend/src/context/AuthContext.tsx`)**:
   - Gọi `fetchCurrentUser()` (`GET /api/v1/auth/me`, có silent refresh khi `401`) một lần khi app khởi chạy.
   - Cung cấp `{ user, isLoading, isAdmin, login, logout, refreshUser }` cho toàn ứng dụng (`Header`, `MobileMenu`, `/login`, `/admin`).
2. **Trang `/login` (`frontend/src/app/login/page.tsx`)**:
   - Bọc phần đọc `useSearchParams()` trong `<Suspense>` (bắt buộc cho Next.js 16 PPR — xem `AI_THINKING.md` Bẫy 2).
   - Thiết kế editorial: nền `bg-brand-background`, card `bg-brand-card border border-brand-border`, không bo góc, không shadow, font `Cormorant Garamond` + `Jost`, hoàn toàn dùng token Tailwind (`R-06`).
   - Tiêu đề trung tính: **`MEMBER SIGN IN`** / phụ đề *"Optional sign-in for returning clients and studio team. Guests may continue checkout without an account."*
   - Nút quay lại Storefront (`Continue as Guest →`). Không có gợi ý email/mật khẩu admin.
3. **Header & Mobile Menu (`Header.tsx`, `MobileMenu.tsx`, `StorefrontShell.tsx`)**:
   - Desktop: thêm link chữ nhỏ tinh tế `SIGN IN` bên cạnh nút `BAG (n)` (giữ bố cục thoáng, không làm nặng Header). Khi đã login:
     - Nếu `user.role === "admin"`: hiện `STUDIO` (`/admin`) và `SIGN OUT`.
     - Nếu `user.role === "customer"`: hiện tên gọn + `SIGN OUT` (Chặng 2 gắn link `/account`).
   - Mobile Menu: thêm mục tương ứng trong danh sách điều hướng.
4. **Cổng `/admin` (`frontend/src/app/admin/page.tsx` + `layout.tsx`)**:
   - Tạo `frontend/src/app/admin/layout.tsx` xuất `metadata = { robots: { index: false, follow: false } }`.
   - Trong `AdminPage`:
     - Đang kiểm tra auth (`isLoading`): hiển thị nền trống tối giản `bg-brand-background` (KHÔNG hiện dòng chữ `"Verifying studio session..."` để không lộ đây là trang admin!).
     - Không có `user` hoặc `user.role !== "admin"`: gọi `notFound()` (từ `next/navigation`) để hiển thị trang **404 Not Found** chuẩn.
     - Hợp lệ (`user.role === "admin"`): render Studio Console như hiện tại; khi bấm `Sign Out`, gọi `logout()` rồi điều hướng về `/`.
5. **Trang 404 đồng bộ thương hiệu (`frontend/src/app/not-found.tsx`)** & **`frontend/src/app/robots.ts`**:
   - Tạo `not-found.tsx` chuẩn Warm Ivory để bất kỳ đường dẫn sai nào lẫn `/admin` (khi không có quyền) trông giống hệt nhau 100%.
   - Tạo `robots.ts` cho phép crawl trang công khai và `disallow: ["/admin", "/login"]`.

### 6.2. Lưu ý quan trọng về Cross-Site Cookie (Vercel ↔ Render)
- **Hiện trạng:** Frontend chạy tại `luamelbourne.vercel.app`, Backend chạy tại `*.onrender.com`. Hai domain khác nhau nên cookie `mdl_access` là **third-party cookie** (`SameSite=None; Secure`):
  - Next.js Server Component/Middleware trên Vercel **không đọc được** cookie do `onrender.com` đặt → ở Chặng 1, kiểm tra quyền trên `/admin` chạy ở client (`AuthContext` → `notFound()`), còn lớp bảo mật thật 100% nằm ở Backend (`require_admin`).
  - Trình duyệt **Safari / Brave** có thể chặn third-party cookie theo mặc định.
- **Khuyến nghị nâng cấp (tùy chọn gộp ngay hoặc làm sau Chặng 1):**
  - Thêm rewrite `/api/v1/:path* -> ${INTERNAL_API_URL}/api/v1/:path*` trong `frontend/next.config.ts` và đặt `NEXT_PUBLIC_API_URL=""` (same-origin) trên Vercel. Khi đó cookie trở thành **First-Party (`SameSite=Lax`)**, không bị Safari chặn, đồng thời cho phép Server Component kiểm tra cookie để trả HTTP status `404` thật từ server.

---

## Lịch sử thay đổi

| Version | Ngày | Người sửa | Agent | Mô tả thay đổi |
| :--- | :--- | :--- | :--- | :--- |
| 1.0.0 | 2026-12-24 | notworLe | Antigravity | Viết đặc tả kỹ thuật, 2 phương án DB L1, API Contract, thiết kế Frontend và phân tích cross-site cookie cho Chặng 1 |
