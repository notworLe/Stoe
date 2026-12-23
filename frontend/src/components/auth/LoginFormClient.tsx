"use client";

/**
 * LoginFormClient — Biểu mẫu đăng nhập dùng chung (/login) cho mọi vai trò.
 *
 * Lưu ý kỹ thuật & bảo mật:
 * - Không hiển thị gợi ý email/mật khẩu Admin để giữ giao diện trung tính.
 * - Sau khi Backend xác thực và gắn HttpOnly Cookie, điều hướng theo `user.role`:
 *   + "admin" -> /admin (hoặc ?next hợp lệ)
 *   + vai trò khác -> / (chặn tuyệt đối Open Redirect & không cho customer vào /admin).
 * - Component này dùng `useSearchParams()` nên được bọc trong <Suspense> tại `app/login/page.tsx`
 *   để tương thích với Next.js 16 Partial Prerendering (PPR).
 */

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { AlertTriangle, ArrowRight } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { useSiteSettings } from "@/context/SiteSettingsContext";

/** Chỉ chấp nhận đường dẫn nội bộ an toàn (chống lỗ hổng Open Redirect) */
function getSafeRedirectPath(rawNext: string | null, isAdmin: boolean): string {
  if (
    rawNext &&
    rawNext.startsWith("/") &&
    !rawNext.startsWith("//") &&
    !rawNext.includes("://")
  ) {
    if (rawNext.startsWith("/admin") && !isAdmin) {
      return "/";
    }
    return rawNext;
  }
  return isAdmin ? "/admin" : "/";
}

export default function LoginFormClient() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const nextParam = searchParams.get("next");

  const { user, isLoading, isAdmin, login } = useAuth();
  const { settings } = useSiteSettings();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Nếu người dùng đã có phiên hợp lệ thì điều hướng thẳng theo role
  useEffect(() => {
    if (!isLoading && user) {
      router.replace(getSafeRedirectPath(nextParam, isAdmin));
    }
  }, [isLoading, user, isAdmin, nextParam, router]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setIsSubmitting(true);
    try {
      const signedInUser = await login(email.trim(), password);
      setPassword("");
      const signedInIsAdmin = signedInUser.role.trim().toLowerCase() === "admin";
      router.replace(getSafeRedirectPath(nextParam, signedInIsAdmin));
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to sign in right now. Please check your details and try again."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  if (isLoading || user) {
    return (
      <main className="min-h-[calc(100dvh-10rem)] bg-brand-background flex items-center justify-center px-6 py-16">
        <p className="font-sans text-[11px] uppercase tracking-[0.22em] text-brand-muted">
          Checking session...
        </p>
      </main>
    );
  }

  return (
    <main className="min-h-[calc(100dvh-10rem)] bg-brand-background text-brand-foreground flex items-center justify-center px-6 py-16 md:py-24">
      <div className="w-full max-w-md bg-brand-card border border-brand-border p-8 md:p-10 space-y-7">
        {/* Header thương hiệu trung tính */}
        <div className="flex flex-col items-center text-center gap-3">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={settings.logoUrl}
            alt={settings.siteName}
            className="h-12 w-12 object-contain mix-blend-multiply"
          />
          <div className="space-y-1.5">
            <p className="text-[10px] font-sans uppercase tracking-[0.25em] text-brand-muted">
              MEMBER ACCESS
            </p>
            <h1 className="font-serif text-3xl uppercase tracking-[0.16em] text-brand-foreground">
              Sign In
            </h1>
            <p className="text-xs font-sans text-brand-muted leading-relaxed max-w-[320px] mx-auto pt-1">
              Optional sign-in for returning clients and studio members. Guests can browse and
              reserve without an account.
            </p>
          </div>
        </div>

        {/* Thông báo lỗi chung (không lộ thông tin nhạy cảm) */}
        {error && (
          <div
            role="alert"
            className="p-3.5 bg-brand-accent/10 border border-brand-accent text-xs font-sans flex items-start gap-2.5 text-brand-foreground"
          >
            <AlertTriangle size={15} className="text-brand-accent shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-5">
          <div className="flex flex-col gap-1.5">
            <label
              htmlFor="login-email"
              className="text-[11px] font-sans uppercase tracking-[0.18em] text-brand-muted"
            >
              Email Address
            </label>
            <input
              id="login-email"
              type="email"
              required
              autoComplete="username"
              placeholder="you@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full bg-brand-background px-4 py-3 text-sm font-sans text-brand-foreground border border-brand-input-border focus:outline-none focus:border-brand-foreground"
            />
          </div>

          <div className="flex flex-col gap-1.5">
            <label
              htmlFor="login-password"
              className="text-[11px] font-sans uppercase tracking-[0.18em] text-brand-muted"
            >
              Password
            </label>
            <input
              id="login-password"
              type="password"
              required
              autoComplete="current-password"
              placeholder="Enter your password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full bg-brand-background px-4 py-3 text-sm font-sans text-brand-foreground border border-brand-input-border focus:outline-none focus:border-brand-foreground"
            />
          </div>

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full py-3.5 text-xs font-sans uppercase tracking-[0.2em] bg-brand-foreground text-brand-background hover:bg-brand-foreground/90 disabled:opacity-50 transition-colors cursor-pointer"
          >
            {isSubmitting ? "Signing In..." : "Sign In"}
          </button>
        </form>

        {/* Lối quay lại trải nghiệm Guest Checkout */}
        <div className="pt-5 border-t border-brand-border/50 text-center space-y-2.5 text-xs font-sans text-brand-muted">
          <p>Booking for an upcoming event? No account is required.</p>
          <Link
            href="/product"
            className="inline-flex items-center gap-1.5 text-[11px] uppercase tracking-[0.18em] text-brand-foreground underline underline-offset-4 hover:opacity-75 transition-opacity"
          >
            <span>Continue as Guest</span>
            <ArrowRight size={13} aria-hidden="true" />
          </Link>
        </div>
      </div>
    </main>
  );
}
