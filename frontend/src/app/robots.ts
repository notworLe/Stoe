import type { MetadataRoute } from "next";

/**
 * Cấu hình robots.txt — cho phép lập chỉ mục trang công khai và chặn bot tìm kiếm
 * truy cập/lập chỉ mục các đường dẫn nội bộ (/admin, /login).
 */
export default function robots(): MetadataRoute.Robots {
  return {
    rules: [
      {
        userAgent: "*",
        allow: "/",
        disallow: ["/admin", "/login"],
      },
    ],
  };
}
