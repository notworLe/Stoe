"use client";

/**
 * AdminPage — Bảng điều khiển Studio Console (/admin).
 *
 * Bảo mật & Phân quyền (Chặng 1 — Unified /login + RBAC):
 * - ĐÃ GỠ BỎ hoàn toàn màn hình đăng nhập tại /admin; nhân viên/quản trị đăng nhập chung ở /login.
 * - Khi người chưa đăng nhập hoặc tài khoản không có role "admin" truy cập trực tiếp /admin,
 *   trang kích hoạt `notFound()` trả về giao diện 404 Not Found giống hệt mọi đường dẫn không tồn tại.
 * - Trong lúc đang kiểm tra phiên đăng nhập, chỉ hiển thị nền trống `bg-brand-background`
 *   (không in chữ "Admin" / "Verifying studio session").
 */

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { notFound, useRouter } from "next/navigation";
import {
  LayoutDashboard,
  Settings,
  Shirt,
  CalendarCheck,
  Receipt,
  LogOut,
  ExternalLink,
  RefreshCw,
} from "lucide-react";
import {
  type AdminOverview,
  type BookingRecord,
  type Product,
  type SiteSettings,
  type TransactionRecord,
} from "@/types";
import {
  adminListBookings,
  adminListGarments,
  adminListTransactions,
  fetchAdminOverview,
  fetchSiteSettings,
} from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { useSiteSettings } from "@/context/SiteSettingsContext";
import { DELIVERY_METHOD_LABELS, formatAud } from "@/lib/constants";
import { cn } from "@/lib/utils";
import AdminSettingsTab from "@/components/admin/AdminSettingsTab";
import AdminGarmentsTab from "@/components/admin/AdminGarmentsTab";
import AdminBookingsTab from "@/components/admin/AdminBookingsTab";
import AdminTransactionsTab from "@/components/admin/AdminTransactionsTab";

type AdminTab = "overview" | "settings" | "garments" | "bookings" | "transactions";

export default function AdminPage() {
  const router = useRouter();
  const { user: adminUser, isLoading: isAuthLoading, isAdmin, logout } = useAuth();
  const { settings: liveStorefrontSettings, setSettingsLocally } = useSiteSettings();

  const [isSigningOut, setIsSigningOut] = useState(false);

  // Dashboard state
  const [activeTab, setActiveTab] = useState<AdminTab>("overview");
  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [siteSettings, setSiteSettings] = useState<SiteSettings>(liveStorefrontSettings);
  const [garments, setGarments] = useState<Product[]>([]);
  const [bookings, setBookings] = useState<BookingRecord[]>([]);
  const [transactions, setTransactions] = useState<TransactionRecord[]>([]);
  const [isLoadingData, setIsLoadingData] = useState(false);
  const [dataError, setDataError] = useState<string | null>(null);

  const loadAllAdminData = useCallback(async () => {
    setIsLoadingData(true);
    setDataError(null);
    try {
      const [ov, st, gm, bk, tx] = await Promise.all([
        fetchAdminOverview(),
        fetchSiteSettings(),
        adminListGarments(),
        adminListBookings(),
        adminListTransactions(),
      ]);
      setOverview(ov);
      setSiteSettings(st);
      setSettingsLocally(st);
      setGarments(gm);
      setBookings(bk);
      setTransactions(tx);
    } catch (err) {
      setDataError(err instanceof Error ? err.message : "Failed to load admin data.");
    } finally {
      setIsLoadingData(false);
    }
  }, [setSettingsLocally]);

  useEffect(() => {
    if (isAuthLoading || isSigningOut || !adminUser || !isAdmin) {
      return;
    }
    let active = true;
    const bootstrap = async () => {
      await Promise.resolve();
      if (active) {
        await loadAllAdminData();
      }
    };
    void bootstrap();
    return () => {
      active = false;
    };
  }, [isAuthLoading, isSigningOut, adminUser, isAdmin, loadAllAdminData]);

  const handleSignOut = async () => {
    setIsSigningOut(true);
    await logout();
    router.replace("/");
  };

  // Không in văn bản "Admin" / "Studio" khi đang kiểm tra phiên hoặc đang đăng xuất
  if (isAuthLoading || isSigningOut) {
    return <main className="min-h-screen bg-brand-background" aria-busy="true" />;
  }

  // Người chưa đăng nhập hoặc không phải role "admin" -> trả trang 404 Not Found
  if (!adminUser || !isAdmin) {
    notFound();
  }

  // ── AUTHENTICATED ADMIN CONSOLE ────────────────────────────────────────────
  const navItems: Array<{ id: AdminTab; label: string; icon: React.ReactNode }> = [
    { id: "overview", label: "Overview", icon: <LayoutDashboard size={15} /> },
    { id: "settings", label: "Website Info", icon: <Settings size={15} /> },
    { id: "garments", label: `Ao Dai (${garments.length})`, icon: <Shirt size={15} /> },
    { id: "bookings", label: `Bookings (${bookings.length})`, icon: <CalendarCheck size={15} /> },
    { id: "transactions", label: `Transactions (${transactions.length})`, icon: <Receipt size={15} /> },
  ];

  return (
    <div className="min-h-screen bg-brand-background text-brand-foreground flex flex-col lg:flex-row">
      {/* Sidebar: trên desktop cố định đúng chiều cao màn hình (100dvh) để phần đáy View Storefront / Sign Out luôn ghim cố định */}
      <aside className="lg:w-64 lg:sticky lg:top-0 lg:h-[100dvh] shrink-0 bg-brand-surface border-b lg:border-b-0 lg:border-r border-brand-border flex flex-col">
        {/* Vùng đầu + danh mục tab: tự cuộn độc lập nếu màn hình thấp */}
        <div className="p-6 space-y-6 lg:flex-1 lg:min-h-0 lg:overflow-y-auto">
          <div className="flex items-center gap-3 pb-4 border-b border-brand-border">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={siteSettings.logoUrl}
              alt={siteSettings.siteName}
              className="h-10 w-10 object-contain mix-blend-multiply"
            />
            <div>
              <p className="font-serif text-sm uppercase tracking-[0.18em] text-brand-foreground">
                {siteSettings.siteName}
              </p>
              <p className="text-[10px] font-sans uppercase tracking-widest text-brand-muted">
                Admin · {siteSettings.currency}
              </p>
            </div>
          </div>

          <nav className="flex lg:flex-col gap-1.5 overflow-x-auto pb-1 lg:pb-0">
            {navItems.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => setActiveTab(item.id)}
                className={cn(
                  "flex items-center gap-2.5 px-3.5 py-2.5 text-xs font-sans uppercase tracking-wider whitespace-nowrap transition-colors cursor-pointer border",
                  activeTab === item.id
                    ? "bg-brand-foreground text-brand-background border-brand-foreground"
                    : "bg-transparent text-brand-foreground border-transparent hover:bg-brand-background/50"
                )}
              >
                {item.icon}
                <span>{item.label}</span>
              </button>
            ))}
          </nav>
        </div>

        {/* Phần đáy ghim cố định ở bottom-left của viewport (không bị kéo trôi theo nội dung trang) */}
        <div className="shrink-0 bg-brand-surface p-6 border-t border-brand-border hidden lg:flex flex-col gap-3 text-xs font-sans">
          <div className="text-brand-muted">
            <p className="font-medium text-brand-foreground truncate">{adminUser.fullName}</p>
            <p className="text-[11px] truncate">{adminUser.email}</p>
          </div>
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 uppercase tracking-wider text-brand-foreground hover:opacity-75"
          >
            <ExternalLink size={13} />
            <span>View Storefront</span>
          </Link>
          <button
            type="button"
            onClick={handleSignOut}
            className="inline-flex items-center gap-1.5 uppercase tracking-wider text-brand-muted hover:text-brand-accent cursor-pointer text-left"
          >
            <LogOut size={13} />
            <span>Sign Out</span>
          </button>
        </div>
      </aside>

      {/* Main Content Canvas */}
      <main className="flex-1 min-w-0 p-6 md:p-10 max-w-6xl w-full mx-auto space-y-6">
        <div className="flex items-center justify-between gap-4">
          <p className="text-[11px] font-sans uppercase tracking-[0.22em] text-brand-muted">
            @{siteSettings.siteHandle} · STUDIO CONSOLE
          </p>
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={() => loadAllAdminData()}
              disabled={isLoadingData}
              className="px-3 py-1.5 text-[11px] font-sans uppercase tracking-widest border border-brand-border hover:border-brand-foreground inline-flex items-center gap-1.5 cursor-pointer"
            >
              <RefreshCw size={12} className={isLoadingData ? "animate-spin" : ""} />
              <span>Refresh</span>
            </button>
            <Link
              href="/"
              className="lg:hidden px-3 py-1.5 text-[11px] font-sans uppercase tracking-widest border border-brand-border text-brand-foreground inline-flex items-center gap-1.5"
            >
              <ExternalLink size={12} />
              <span>Storefront</span>
            </Link>
            <button
              type="button"
              onClick={handleSignOut}
              className="lg:hidden px-3 py-1.5 text-[11px] font-sans uppercase tracking-widest border border-brand-border text-brand-muted cursor-pointer"
            >
              Sign Out
            </button>
          </div>
        </div>

        {dataError && (
          <div className="p-4 bg-brand-accent/10 border border-brand-accent text-xs font-sans">
            {dataError}
          </div>
        )}

        {/* OVERVIEW TAB */}
        {activeTab === "overview" && (
          <div className="space-y-8">
            <div>
              <h1 className="font-serif text-3xl uppercase tracking-wider">Studio Overview</h1>
              <p className="text-xs font-sans text-brand-muted mt-1">
                Live metrics across bookings, garment inventory, and AUD transactions.
              </p>
            </div>

            {overview && (
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <KpiCard
                  label="Paid Revenue (AUD)"
                  value={formatAud(overview.paidRevenueAud)}
                  sub={`Pending: ${formatAud(overview.pendingRevenueAud)}`}
                />
                <KpiCard
                  label="Active Bookings"
                  value={String(overview.activeBookings)}
                  sub={`Total records: ${overview.totalBookings}`}
                />
                <KpiCard
                  label="Archive Garments"
                  value={String(overview.activeGarments)}
                  sub={`Total catalog: ${overview.totalGarments}`}
                />
                <KpiCard
                  label="Invoices Issued"
                  value={String(overview.totalTransactions)}
                  sub={`Currency: ${overview.currency}`}
                />
              </div>
            )}

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Recent Bookings */}
              <div className="p-5 bg-brand-card border border-brand-border space-y-4">
                <div className="flex items-center justify-between border-b border-brand-border/50 pb-2">
                  <h2 className="font-serif text-lg uppercase tracking-wider">Recent Bookings</h2>
                  <button
                    type="button"
                    onClick={() => setActiveTab("bookings")}
                    className="text-[11px] uppercase tracking-widest underline underline-offset-4 cursor-pointer"
                  >
                    View All
                  </button>
                </div>
                <div className="divide-y divide-brand-border/40 text-xs font-sans">
                  {bookings.slice(0, 5).map((b) => (
                    <div key={b.id} className="py-3 flex items-center justify-between gap-3">
                      <div>
                        <p className="font-medium text-brand-foreground">
                          <span className="font-mono mr-1.5">{b.garmentCode}</span>
                          {b.customerName}
                        </p>
                        <p className="text-[11px] text-brand-muted">
                          {DELIVERY_METHOD_LABELS[b.deliveryMethod]} · {b.startDate} → {b.endDate}
                        </p>
                      </div>
                      <div className="text-right">
                        <p className="font-mono font-medium">{formatAud(b.totalAud)}</p>
                        <p className="text-[10px] uppercase tracking-wider text-brand-muted">
                          {b.status}
                        </p>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Recent Transactions */}
              <div className="p-5 bg-brand-card border border-brand-border space-y-4">
                <div className="flex items-center justify-between border-b border-brand-border/50 pb-2">
                  <h2 className="font-serif text-lg uppercase tracking-wider">
                    Recent Transactions
                  </h2>
                  <button
                    type="button"
                    onClick={() => setActiveTab("transactions")}
                    className="text-[11px] uppercase tracking-widest underline underline-offset-4 cursor-pointer"
                  >
                    View All
                  </button>
                </div>
                <div className="divide-y divide-brand-border/40 text-xs font-sans">
                  {transactions.slice(0, 5).map((tx) => (
                    <div key={tx.id} className="py-3 flex items-center justify-between gap-3">
                      <div>
                        <p className="font-mono font-medium text-brand-foreground">
                          {tx.invoiceNumber}
                        </p>
                        <p className="text-[11px] text-brand-muted">
                          {tx.customerName} · {tx.paymentMethod.replace("_", " ")}
                        </p>
                      </div>
                      <div className="text-right">
                        <p className="font-mono font-medium">{formatAud(tx.totalAud)}</p>
                        <p className="text-[10px] uppercase tracking-wider text-brand-muted">
                          {tx.status}
                        </p>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        )}

        {activeTab === "settings" && (
          <AdminSettingsTab
            initialSettings={siteSettings}
            onSaved={(updated) => {
              setSiteSettings(updated);
              setSettingsLocally(updated);
            }}
          />
        )}

        {activeTab === "garments" && (
          <AdminGarmentsTab
            garments={garments}
            onRefresh={() => loadAllAdminData()}
          />
        )}

        {activeTab === "bookings" && (
          <AdminBookingsTab
            bookings={bookings}
            onRefresh={() => loadAllAdminData()}
          />
        )}

        {activeTab === "transactions" && (
          <AdminTransactionsTab
            transactions={transactions}
            onRefresh={() => loadAllAdminData()}
          />
        )}
      </main>
    </div>
  );
}

function KpiCard({
  label,
  value,
  sub,
}: {
  label: string;
  value: string;
  sub: string;
}) {
  return (
    <div className="p-5 bg-brand-card border border-brand-border flex flex-col gap-1.5">
      <span className="text-[10px] font-sans uppercase tracking-[0.2em] text-brand-muted">
        {label}
      </span>
      <span className="font-serif text-3xl text-brand-foreground">{value}</span>
      <span className="text-[11px] font-sans text-brand-muted">{sub}</span>
    </div>
  );
}
