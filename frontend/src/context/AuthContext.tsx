"use client";

/**
 * AuthContext — Quản lý trạng thái đăng nhập chung (Unified Auth + RBAC)
 *
 * Cách hoạt động dành cho người mới bảo trì:
 * - Token phiên đăng nhập được Backend lưu an toàn trong HttpOnly Cookie (KHÔNG dùng localStorage).
 * - Khi ứng dụng tải lên trình duyệt, AuthProvider gọi GET /api/v1/auth/me 1 lần để kiểm tra xem
 *   người dùng hiện có phiên đăng nhập hợp lệ hay không (nếu không có thì user = null -> khách Guest).
 * - Biến `isAdmin` chỉ dùng để ẩn/hiện giao diện; quyền truy cập dữ liệu thật luôn do Backend kiểm tra.
 */

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import { type AuthUser } from "@/types";
import { authLogin, authLogout, fetchCurrentUser } from "@/lib/api";

interface AuthContextValue {
  /** Thông tin tài khoản đang đăng nhập (null nếu là khách Guest) */
  user: AuthUser | null;
  /** Đang kiểm tra phiên đăng nhập lần đầu khi tải trang */
  isLoading: boolean;
  /** True khi người dùng có vai trò quản trị viên studio ("admin") */
  isAdmin: boolean;
  /** Đăng nhập qua cổng chung POST /api/v1/auth/login */
  login: (email: string, password: string) => Promise<AuthUser>;
  /** Đăng xuất, thu hồi refresh token và xóa HttpOnly cookie */
  logout: () => Promise<void>;
  /** Chủ động tải lại trạng thái tài khoản từ Backend */
  refreshUser: () => Promise<AuthUser | null>;
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  isLoading: true,
  isAdmin: false,
  login: async () => {
    throw new Error("AuthProvider is not mounted.");
  },
  logout: async () => {},
  refreshUser: async () => null,
});

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const refreshUser = useCallback(async (): Promise<AuthUser | null> => {
    try {
      const current = await fetchCurrentUser();
      setUser(current);
      return current;
    } catch {
      setUser(null);
      return null;
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    fetchCurrentUser()
      .then((current) => {
        if (active) setUser(current);
      })
      .catch(() => {
        if (active) setUser(null);
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(async (email: string, password: string): Promise<AuthUser> => {
    const res = await authLogin(email, password);
    setUser(res.user);
    setIsLoading(false);
    return res.user;
  }, []);

  const logout = useCallback(async (): Promise<void> => {
    try {
      await authLogout();
    } finally {
      setUser(null);
      setIsLoading(false);
    }
  }, []);

  const isAdmin = (user?.role || "").trim().toLowerCase() === "admin";

  return (
    <AuthContext.Provider
      value={{ user, isLoading, isAdmin, login, logout, refreshUser }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
