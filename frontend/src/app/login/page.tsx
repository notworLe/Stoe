import { Suspense } from "react";
import type { Metadata } from "next";
import LoginFormClient from "@/components/auth/LoginFormClient";

export const metadata: Metadata = {
  title: "Sign In — Maison de Lua",
  description: "Optional member sign-in for Maison de Lua, Melbourne.",
  robots: {
    index: false,
    follow: false,
  },
};

function LoginFallback() {
  return (
    <main className="min-h-[calc(100dvh-10rem)] bg-brand-background flex items-center justify-center px-6 py-16">
      <p className="font-sans text-[11px] uppercase tracking-[0.22em] text-brand-muted">
        Loading...
      </p>
    </main>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<LoginFallback />}>
      <LoginFormClient />
    </Suspense>
  );
}
