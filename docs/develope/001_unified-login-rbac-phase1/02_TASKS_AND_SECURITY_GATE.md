---
title: "02 — Tasks, Target Files, Security Gate & Test Plan (Unified /login Phase 1)"
doc_type: plan
project: retail-system
layer: all
author: notworLe
ai_assisted: true
ai_agent: Antigravity
created: 2026-12-24
updated: 2026-12-24
last_updated_by: Antigravity
version: 1.1.0
status: active
reviewers: []
related_docs:
  - README.md
  - 01_SPEC_AND_CONTRACT.md
  - ../../../.agents/rules/AI_DELEGATION_LOOP.md
  - ../../../.agents/rules/SECURITY_PHASE.md
tags: [tasks, delegation-brief, security-gate, testing, phase1]
---

# 02 — Kế hoạch Task, Target Files & Security Gate (Chặng 1)

Triển khai theo đúng thứ tự **Contract-First** trong [AI_DELEGATION_LOOP.md](../../../.agents/rules/AI_DELEGATION_LOOP.md):
`Database (nếu chọn Option 1) ──► Backend (Auth & RBAC) ──► Frontend (/login, Header, /admin 404, robots)`

---

## 1. Chia Task theo Vertical Slice (Kanban: chỉ 1 task `In Progress` tại một thời điểm)

| Thứ tự | Layer | Task | Autonomy | Trạng thái |
| :---: | :--- | :--- | :---: | :---: |
| **T1** | `database` | Chốt phương án DB: **Option 2 (Zero-Migration)** giữ `admin_users.role` ở Chặng 1; tạm hoãn Chặng 2 tới mốc ~100 users | **L1** | `Done` |
| **T2** | `backend` | Tách `get_current_user` và `require_admin` (`role == "admin"` → `403` nếu sai role), khóa `get_optional_admin` chỉ nhận admin, cập nhật `auth.py` + `schemas.py` (`AuthUserResponse` / `LoginResponse.user`), viết test RBAC | **L1 → L2** | `Done` |
| **T3** | `frontend` | Đồng bộ types (`AuthUser`, `UserRole`) và `api.ts` (`authLogin`, `authLogout`, `fetchCurrentUser`), tạo `AuthContext` & gắn vào `layout.tsx` | **L2** | `Done` |
| **T4** | `frontend` | Xây trang `/login` chung (`LoginFormClient` + `<Suspense>` PPR, chống Open Redirect `?next=`) và gắn nút `SIGN IN` / `STUDIO` / `SIGN OUT` tùy chọn trên `Header` + `MobileMenu` | **L2** | `Done` |
| **T5** | `frontend` | Gỡ form login khỏi `/admin`, trả `notFound()` khi chưa login hoặc `role !== "admin"`, tạo `not-found.tsx`, `admin/layout.tsx` (`noindex`), và `robots.ts` | **L2** | `Done` |
| **T6** | `qa / security` | Chạy full verify (`ruff`, `pytest`, `eslint`, `tsc`, `next build`, smoke HTTP probe `/robots.txt`, `/admin`, `/login`, `/`), rà Security Gate và dừng trước commit (`R-05`) | **L2** | `Done` |

---

## 2. Danh sách Target Files dự kiến

### Backend
- `backend/app/models.py` *(chỉ sửa nếu Kỹ sư chọn Option 1 DB)*
- `backend/app/seed.py` *(chỉ sửa nếu chọn Option 1; vẫn giữ idempotent)*
- `backend/app/schemas.py` *(bổ sung `AuthUserResponse`, cập nhật `LoginResponse`)*
- `backend/app/security.py` *(tách `get_current_user` & `require_admin` kiểm tra cứng `role == "admin"`)*
- `backend/app/routers/auth.py` *(dùng `get_current_user` cho `/me`, trả `user` trong `LoginResponse`)*
- `backend/app/routers/admin.py` *(đảm bảo mọi endpoint phụ thuộc `require_admin`)*
- `backend/test/test_api.py` *(thêm test cases RBAC Chặng 1)*

### Frontend
- `frontend/src/types/index.ts` *(thêm `UserRole`, `AuthUser`)*
- `frontend/src/lib/api.ts` *(cập nhật hàm auth dùng chung `authLogin`, `authLogout`, `fetchCurrentUser`)*
- `frontend/src/context/AuthContext.tsx` *(tạo mới)*
- `frontend/src/app/layout.tsx` *(bọc `AuthProvider`)*
- `frontend/src/app/login/page.tsx` *(tạo mới — trang đăng nhập chung)*
- `frontend/src/components/layout/Header.tsx` *(thêm link `SIGN IN` / `STUDIO` / `SIGN OUT`)*
- `frontend/src/components/layout/MobileMenu.tsx` *(đồng bộ menu mobile)*
- `frontend/src/app/admin/layout.tsx` *(tạo mới — metadata `noindex, nofollow`)*
- `frontend/src/app/admin/page.tsx` *(gỡ form login, chuyển thành `notFound()` khi không phải admin)*
- `frontend/src/app/not-found.tsx` *(tạo mới — trang 404 chuẩn Warm Ivory)*
- `frontend/src/app/robots.ts` *(tạo mới — chặn index `/admin`, `/login`)*
- *(Tùy chọn nếu Kỹ sư duyệt First-Party Proxy)* `frontend/next.config.ts`

### Ràng buộc (Constraints)
- **Không thêm dependency mới** (dùng toàn bộ thư viện hiện có: FastAPI, PyJWT, argon2-cffi, Next.js, Tailwind, lucide-react).
- **Không đụng file `.env` thật** và không thay đổi luồng Guest Checkout (`/product`, `/checkout`) đang hoạt động.
- **Không hardcode hex màu** (`R-06`), **không để sót tiến trình nền** (`R-09`), **dừng trước `git commit`** (`R-05`).

---

## 3. Kế hoạch kiểm thử (Test Plan)

### Backend (`cd backend && uv run ruff check . && uv run pytest -v`)
1. **Anonymous → `/api/v1/auth/me`**: trả `401`.
2. **Anonymous → `/api/v1/admin/overview`**: trả `401`.
3. **Customer user (tạo trong test DB) login tại `POST /api/v1/auth/login`**:
   - Trả `200`, set đủ 3 HttpOnly cookie, trả `user.role == "customer"`.
   - Gọi `GET /api/v1/auth/me` → trả `200` với `role == "customer"`.
   - Gọi `GET /api/v1/admin/overview` và `PUT /api/v1/admin/site-settings` (kể cả có CSRF hợp lệ) → **bắt buộc trả `403 Forbidden`**.
4. **Admin user login tại `POST /api/v1/auth/login`**:
   - Trả `200`, `user.role == "admin"`.
   - Gọi `GET /api/v1/admin/overview` → trả `200`.
   - Mutating admin API không có `X-CSRF-Token` → trả `403`.
5. **Sai mật khẩu / email không tồn tại**: đều trả chung `401` + `"Invalid email or password."` (không lộ email admin).
6. **Rate limit**: gửi quá giới hạn login → trả `429` + header `Retry-After`.
7. **Logout + Replay Refresh Token**: logout xong gọi `/auth/refresh` hoặc `/auth/me` → trả `401`.

### Frontend (`cd frontend && npm run lint && npx tsc --noEmit && npm run build`)
1. **Build & PPR check**: `next build` pass sạch không lỗi `useSearchParams` / `usePathname` ngoài `<Suspense>`.
2. **Manual Sanity Check (local — dọn sạch port 3000/8000 sau khi test xong theo R-09)**:
   - Khách ẩn danh vào `/admin` → thấy ngay trang **404 Not Found**, không lộ chữ "Admin" hay form login.
   - Khách ẩn danh vào `/product` → thêm áo vào bag → `/checkout` đặt đơn bình thường không bị hỏi login.
   - Truy cập `/login` → đăng nhập bằng tài khoản admin → tự động chuyển tới `/admin` và load đầy đủ 5 tab.
   - Quay lại `/` khi đang đăng nhập admin → Header hiện `STUDIO` + `SIGN OUT`.
   - Bấm `SIGN OUT` → về `/`, truy cập lại `/admin` → trả **404 Not Found**.
   - Kiểm tra `/robots.txt` hiển thị `Disallow: /admin`.

---

## 4. Security Gate Checklist (theo `SECURITY_PHASE.md`)

Chỉ đánh dấu Chặng 1 `Done` khi toàn bộ mục sau đạt **PASS**:
- [x] Không commit secret, không đọc/in `.env` thật, không để placeholder email admin hay mật khẩu mặc định trong UI.
- [x] Mật khẩu hash bằng Argon2id, token ngắn hạn trong HttpOnly Cookie + Refresh Rotation + CSRF protection.
- [x] Mọi endpoint `/api/v1/admin/*` kiểm tra cứng `role == "admin"` ở Backend (test xác nhận `customer` bị chặn `403`, và `get_optional_admin` chặn `customer` đọc hóa đơn người khác bằng `404`).
- [x] Không có lỗ hổng Open Redirect tại `/login?next=...` (kiểm tra trong `getSafeRedirectPath`).
- [x] Không lộ form login hoặc text "Verifying studio session" khi người thường truy cập `/admin` (đã xác minh qua smoke probe HTML `/admin`: `ADMIN_HAS_LOGIN_FORM=False`).
- [x] `robots.ts` + `noindex, nofollow` đã kích hoạt cho `/admin` và `/login` (đã xác minh `/robots.txt` và `ADMIN_NOINDEX=True`, `LOGIN_NOINDEX=True`).
- [x] Không thêm dependency mới nào trong Chặng 1 (`pyproject.toml` / `package.json` giữ nguyên sau đợt audit sạch ngày `2026-12-23`).
- [x] Toàn bộ tiến trình nền (port 3099, 3000, 8000) đã tắt sạch sau khi kiểm thử (`R-09`).

---

## Lịch sử thay đổi

| Version | Ngày | Người sửa | Agent | Mô tả thay đổi |
| :--- | :--- | :--- | :--- | :--- |
| 1.2.0 | 2026-12-24 | notworLe | Antigravity | Hoàn tất T6 (pass `ruff`, `pytest 11/11`, `eslint`, `tsc`, `next build 13/13`, smoke probe & Security Gate) |
| 1.1.0 | 2026-12-24 | notworLe | Antigravity | Cập nhật tiến độ triển khai T1–T5 cho Chặng 1 (Option 2 DB) và chuyển sang T6 kiểm chứng |
| 1.0.0 | 2026-12-24 | notworLe | Antigravity | Lập danh sách task, target files, kế hoạch kiểm thử và Security Gate cho Chặng 1 |
