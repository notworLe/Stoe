# ERROR LOG

## [ERR-20261222-01] Supabase Pooler `FATAL: (ENOTFOUND) tenant/user postgres.qwcmeqjuyrdcyufcwdiv not found`
- Thời gian phát hiện: 2026-12-22 (Render Docker Backend startup)
- Môi trường: Python 3.12 Docker (`backend/Dockerfile`), SQLAlchemy 2.x + `psycopg` v3, Supabase Session Pooler (`aws-1-ap-southeast-2.pooler.supabase.com:5432`)

### 1. Hiện tượng lỗi
Backend crash ngay bước `lifespan` (`Base.metadata.create_all`) khi khởi chạy trên Render:
```text
sqlalchemy.exc.OperationalError: (psycopg.OperationalError) connection failed:
FATAL:  (ENOTFOUND) tenant/user postgres.qwcmeqjuyrdcyufcwdiv not found
host: 'aws-1-ap-southeast-2.pooler.supabase.com', port: 5432
```

### 2. Nguyên nhân
Kiểm tra trực tiếp DNS qua `1.1.1.1` và kết nối tới tất cả cụm pooler Supabase xác nhận:
- `qwcmeqjuyrdcyufcwdiv.supabase.co` và `db.qwcmeqjuyrdcyufcwdiv.supabase.co` đều trả về `NXDOMAIN` (`DNS name does not exist`).
- Cả `aws-0` và `aws-1` pooler ở `ap-southeast-2` & `ap-southeast-1` (port `5432` & `6543`) đều phản hồi `FATAL: (ENOTFOUND) tenant/user postgres.qwcmeqjuyrdcyufcwdiv not found`.
- **Kết luận**: Project Supabase `qwcmeqjuyrdcyufcwdiv` đang ở trạng thái **PAUSED** (gói Free Tier tự pause sau 7 ngày không có truy vấn DB và gỡ DNS/tenant routing) hoặc **đã bị xóa**. Ngoài ra `/health` trước đó không query DB nên kể cả khi ping `/health` vẫn không giữ Supabase hoạt động.

### 3. Cách khắc phục
- **Phía hạ tầng (bắt buộc thao tác trên Supabase & Render)**:
  1. Vào Supabase Dashboard → **Restore project** `qwcmeqjuyrdcyufcwdiv` (hoặc tạo project mới và cập nhật đồng bộ `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, bucket `maison-de-lua-media` trên Render & `.env.production`).
  2. Copy nguyên văn chuỗi **Connect → Session pooler / Transaction pooler** rồi **Redeploy** Render.
- **Phía mã nguồn Backend đã gia cố**:
  - `backend/app/config.py`: Chuẩn hóa thêm `postgresql+psycopg2://` và loại bỏ dấu ngoặc kép thừa khi dán `DATABASE_URL`.
  - `backend/app/database.py`: Bổ sung `build_engine_connect_args()` (`prepare_threshold=None` cho Supavisor/port 6543, tự ép `sslmode=require` cho host Supabase, `connect_timeout=10`, `pool_size=5, max_overflow=5`) và `diagnose_db_operational_error()` in thông báo chẩn đoán rõ ràng không lộ mật khẩu.
  - `backend/main.py`: Thêm retry lỗi mạng thoáng qua + log chẩn đoán khi startup DB lỗi; cập nhật `GET /health` chạy `SELECT 1` để vừa kiểm tra kết nối DB thật vừa giúp ping định kỳ giữ Supabase Free Tier không bị tự Pause.
  - `docs/DEPLOY_RENDER_SUPABASE.md`: Bổ sung mục Troubleshooting & mẹo chống auto-pause.

### 4. Kết quả kiểm thử
- `cd backend && uv run ruff check .`: PASS (0 lỗi).
- `cd backend && uv run pytest -v`: PASS (9/9 tests passed, bao gồm `/health`, `build_engine_connect_args`, `diagnose_db_operational_error`).

---

## [ERR-20261109-01] Next.js Prerender Error on `/shop/[slug]`
- Thời gian phát hiện: 2026-11-09 12:56 (Vercel Build)
- Môi trường: Next.js 16.4.5, Vercel Build (Node.js, App Router with PPR/cacheComponents)
- Commit: `2f0ac82`

### 1. Hiện tượng lỗi
Vercel build fail ở bước `npm run build`:
```text
Error: Route "/shop/[slug]": Next.js encountered uncached or runtime data during prerendering.
`fetch(...)`, `cookies()`, `headers()`, `params`, `searchParams`, or `connection()` accessed outside of `<Suspense>` prevents the route from being prerendered.
Export encountered an error on /shop/[slug]/page: /shop/[slug], exiting the build.
⨯ Next.js build worker exited with code: 1 and signal: null
Error: [BUILD_UTILS_SPAWN_1] Command "npm run build" exited with 1
```

### 2. Nguyên nhân
Trong Next.js 15/16 và cấu hình Partial Prerendering (`cacheComponents: true`, `partialPrefetching: true` trong `next.config.ts`), `params` của dynamic route (`/shop/[slug]`) là runtime/dynamic data.
Việc `await params` trực tiếp trong component chính của page mà không có `<Suspense>` boundary chặn quá trình static prerender của Next.js, dẫn đến lỗi prerender-error.

### 3. Cách khắc phục
- Tách phần xử lý đọc `params` thành component con async (`ProductContent`).
- Ở component chính (`ProductPage`), bọc component con trong `<Suspense fallback={<... />}>`.
- File đã sửa: `frontend/src/app/shop/[slug]/page.tsx`.

### 4. Kết quả kiểm thử
- `cd frontend && npm run build`: Exit code 0 (thành công).
- Route `/shop/[slug]` hiển thị trạng thái `◐ (Partial Prerender)` đúng chuẩn.
- `npm run lint` & `npx tsc --noEmit`: 0 lỗi.
