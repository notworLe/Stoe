import type { Metadata } from "next";
import type { ReactNode } from "react";

/**
 * Metadata trung tính + chặn hoàn toàn công cụ tìm kiếm lập chỉ mục /admin.
 * Không dùng từ khóa "Admin" trong <title> để tránh lộ thông tin qua HTML tĩnh.
 */
export const metadata: Metadata = {
  title: "Maison de Lua",
  robots: {
    index: false,
    follow: false,
    nocache: true,
  },
};

export default function AdminLayout({ children }: { children: ReactNode }) {
  return <>{children}</>;
}
