---
title: "001 — Unified /login & Role-Based Admin Access (Phase 1)"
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
  - 01_SPEC_AND_CONTRACT.md
  - 02_TASKS_AND_SECURITY_GATE.md
  - ../../../.agents/rules/AI_DELEGATION_LOOP.md
  - ../../../.agents/rules/SECURITY_PHASE.md
  - ../../../.agents/log/DECISION_LOG.md
tags: [develop, auth, rbac, unified-login, admin, phase1, l1-proposal]
---

# 001 — Unified `/login` & Role-Based Admin Access (Chặng 1)

> **Trạng thái:** `Approved & Implemented (Chặng 1 — Option 2 Zero-Migration DB)`
> **Chặng 2 (`/register`, `/account`):** **On Hold** — tạm dừng theo chỉ đạo Kỹ sư cho tới khi hệ thống đạt mốc **~100 users**.
> **Mức tự chủ:** **L1 Approved → L2 Implement** (dừng trước commit).

---

## 1. Tóm tắt nhanh (1 phút đọc)

- **Vấn đề:** Hiện tại truy cập trực tiếp `/admin` sẽ hiện màn hình đăng nhập dành riêng cho Admin (kèm gợi ý email `admin@maisondelua.com.au`), dễ gây chú ý khi khách hoặc bot gõ thử đường dẫn quản trị; trong khi tương lai shop muốn có tùy chọn đăng nhập nhẹ cho ~10% khách hàng (90% vẫn Guest Checkout).
- **Giải pháp Chặng 1:**
  1. Xây dựng trang đăng nhập chung **`/login`** (UI editorial chuẩn Maison de Lua) kèm nút `Sign In` / `Account` tùy chọn, tinh tế trên Header & Mobile Menu.
  2. **Gỡ bỏ hoàn toàn form login trên `/admin`**: người chưa đăng nhập hoặc không có `role = "admin"` gõ `/admin` sẽ nhận trang **404 Not Found** (không lộ giao diện hay thông tin quản trị).
  3. **Khóa chặt RBAC ở Backend**: tách rõ `get_current_user` (mọi user đã login) và `require_admin` (`user.role == "admin"`, trả `403` nếu sai role, `401` nếu chưa login), kế thừa trọn vẹn nền **Argon2id + HttpOnly Cookie + Refresh Rotation + CSRF + Rate Limit** vừa được hardening ngày `2026-12-23`.
  4. **Chặn Google index `/admin`**: bổ sung `robots.ts` (`Disallow: /admin`) và metadata `noindex, nofollow`.
- **Ngoài phạm vi Chặng 1 (để Chặng 2):** `/register` cho khách hàng, trang `/account` (lịch sử thuê áo), tự điền thông tin `/checkout`, email verification, mã ưu đãi thành viên, 2FA cho admin.

---

## 2. Danh mục tài liệu trong thư mục

| File | Nội dung |
| :--- | :--- |
| [`README.md`](README.md) | Tóm tắt điều hành, trạng thái L1 và 3 điểm cần Kỹ sư chốt trước khi code |
| [`01_SPEC_AND_CONTRACT.md`](01_SPEC_AND_CONTRACT.md) | Luồng hoạt động (Mermaid), phương án DB Schema, API Contract-First, thiết kế UI/UX & lưu ý cross-site cookie Vercel ↔ Render |
| [`02_TASKS_AND_SECURITY_GATE.md`](02_TASKS_AND_SECURITY_GATE.md) | Chia task từng layer (`db` → `be` → `fe`), Target Files, Delegation Brief, Security Gate & kế hoạch kiểm thử |

---

## 3. Quyết định đã chốt (L1 Approved)

1. **DB Schema Chặng 1 → Option 2 (Zero-Migration):** Giữ nguyên bảng `admin_users` (đã có cột `role`) + `admin_refresh_tokens`, siết cứng kiểm tra `role == "admin"` ở Backend (`require_admin`, `get_optional_admin`). Không `ALTER TABLE` trên Supabase ở Chặng 1; việc tách bảng `users` + thêm `user_id` sẽ thực hiện khi mở Chặng 2 (mốc ~100 users).
2. **Hành vi khi người chưa login / không phải admin vào `/admin` → `404 Not Found`:** Gỡ hoàn toàn form đăng nhập trên `/admin`, gọi `notFound()` hiển thị `app/not-found.tsx` chuẩn Warm Ivory.
3. **Cookie Vercel ↔ Render:** Giữ nguyên cấu hình cross-site `SameSite=None; Secure` + CSRF hiện hành để không ảnh hưởng deploy production; ghi nhận phương án First-Party Proxy cho đợt tối ưu hạ tầng sau.
4. **Chặng 2:** Tạm dừng (`On Hold`) tới khi đạt mốc **~100 users**.

---

## Lịch sử thay đổi

| Version | Ngày | Người sửa | Agent | Mô tả thay đổi |
| :--- | :--- | :--- | :--- | :--- |
| 1.1.0 | 2026-12-24 | notworLe | Antigravity | Chốt Chặng 1 (Option 2 Zero-Migration DB, `/admin` trả 404), đặt Chặng 2 trạng thái On Hold tới mốc ~100 users |
| 1.0.0 | 2026-12-24 | notworLe | Antigravity | Khởi tạo L1 Proposal và mục lục tài liệu phát triển Chặng 1 (Unified `/login` & RBAC Admin) |
