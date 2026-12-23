import Link from "next/link";

/**
 * Trang 404 Not Found chuẩn phong cách Warm Ivory của Maison de Lua.
 * Hiển thị đồng nhất cho mọi đường dẫn không tồn tại (bao gồm cả khi người không có quyền truy cập /admin).
 */
export default function NotFound() {
  return (
    <main className="min-h-screen bg-brand-background text-brand-foreground flex items-center justify-center px-6 py-20">
      <div className="w-full max-w-md bg-brand-card border border-brand-border p-10 text-center space-y-6">
        <div className="space-y-2">
          <p className="text-[10px] font-sans uppercase tracking-[0.28em] text-brand-muted">
            ERROR 404
          </p>
          <h1 className="font-serif text-3xl md:text-4xl uppercase tracking-[0.14em] text-brand-foreground">
            Page Not Found
          </h1>
          <p className="text-xs font-sans text-brand-muted leading-relaxed pt-2">
            The page you are looking for may have moved or is no longer available.
          </p>
        </div>

        <div className="pt-2 flex flex-col sm:flex-row items-center justify-center gap-3">
          <Link
            href="/"
            className="w-full sm:w-auto px-6 py-3 text-[11px] font-sans uppercase tracking-[0.2em] bg-brand-foreground text-brand-background hover:bg-brand-foreground/90 transition-colors"
          >
            Return Home
          </Link>
          <Link
            href="/product"
            className="w-full sm:w-auto px-6 py-3 text-[11px] font-sans uppercase tracking-[0.2em] border border-brand-border text-brand-foreground hover:border-brand-foreground transition-colors"
          >
            Browse Archive
          </Link>
        </div>
      </div>
    </main>
  );
}
