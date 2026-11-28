"use client";

import React, { useEffect } from "react";
import { useRouter, usePathname } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { LoadingSpinner } from "@/components/ui/loading";
import { ShieldAlert, ArrowLeft } from "lucide-react";
import { Button } from "@/components/ui/button";
import Link from "next/link";

interface ProtectedRouteProps {
  children: React.ReactNode;
  allowedRoles?: Array<"student" | "instructor" | "admin">;
}

export function ProtectedRoute({
  children,
  allowedRoles,
}: ProtectedRouteProps) {
  const { user, isLoading } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (!isLoading && !user) {
      router.push(`/login?redirect=${encodeURIComponent(pathname)}`);
    }
  }, [user, isLoading, router, pathname]);

  if (isLoading) {
    return (
      <div className="flex h-[70vh] w-full items-center justify-center">
        <div className="flex flex-col items-center gap-3">
          <LoadingSpinner size="lg" />
          <p className="text-xs text-slate-400 font-mono tracking-widest uppercase animate-pulse">
            Ruxsat tekshirilmoqda...
          </p>
        </div>
      </div>
    );
  }

  if (!user) {
    return null;
  }

  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] max-w-md mx-auto text-center p-6">
        <div className="w-16 h-16 rounded-2xl bg-[#EF444415] border border-[#EF444440] flex items-center justify-center text-[#EF4444] mb-4">
          <ShieldAlert className="w-8 h-8" />
        </div>
        <h2 className="text-2xl font-bold text-white mb-2">403 — Ruxsat cheklangan</h2>
        <p className="text-sm text-slate-400 mb-6">
          Sizning akkauntingiz (rolingiz: <span className="font-mono text-[#00E5FF] uppercase">{user.role}</span>) ushbu bo'limga kirish huquqiga ega emas. Ushbu sahifa faqat quyidagi rollar uchun: {allowedRoles.join(", ")}.
        </p>
        <Link href="/">
          <Button variant="cyan" size="md">
            <ArrowLeft className="w-4 h-4 mr-2" />
            Asosiy sahifaga qaytish
          </Button>
        </Link>
      </div>
    );
  }

  return <>{children}</>;
}
