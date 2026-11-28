"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import { fetchStudentDashboard } from "@/lib/api";
import { Bell, Search, User as UserIcon, LogOut, LogIn, Menu } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";

interface HeaderProps {
  onOpenMobileMenu?: () => void;
}

export function Header({ onOpenMobileMenu }: HeaderProps) {
  const { user, accessToken, logout } = useAuth();
  const router = useRouter();
  const [searchTerm, setSearchTerm] = useState("");
  const [notifOpen, setNotifOpen] = useState(false);
  const searchInputRef = useRef<HTMLInputElement>(null);

  const { data: studentDash } = useQuery({
    queryKey: ["header-notifications", user?.id],
    queryFn: () => fetchStudentDashboard(accessToken || ""),
    enabled: Boolean(user && accessToken),
  });

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        searchInputRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const q = searchTerm.trim();
    if (q) {
      router.push(`/courses?search=${encodeURIComponent(q)}`);
    } else {
      router.push("/courses");
    }
  };

  const profileHref =
    user?.role === "admin"
      ? "/admin"
      : user?.role === "instructor"
      ? "/instructor"
      : "/student";

  const notifications = studentDash?.notifications || [];
  const unreadCount = notifications.filter((n) => !n.is_read).length;

  return (
    <header className="h-16 bg-[#0B1220]/90 backdrop-blur-md border-b border-[rgba(255,255,255,0.08)] px-4 md:px-6 flex items-center justify-between gap-3 sticky top-0 z-20">
      <div className="flex items-center gap-3 flex-1 max-w-md">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          className="md:hidden p-2 rounded-xl text-slate-300 hover:text-white hover:bg-[#131D31]"
          aria-label="Navigatsiya menyusini ochish"
        >
          <Menu className="w-5 h-5" />
        </button>

        <form onSubmit={handleSearchSubmit} className="relative flex-1">
          <Input
            ref={searchInputRef}
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Kurs, dars yoki lab qidiring..."
            icon={<Search className="w-4 h-4 text-slate-400" />}
            className="text-xs bg-[#111827] border-slate-800 pr-16"
          />
          <span className="hidden sm:inline-block absolute right-3 top-2.5 px-1.5 py-0.5 rounded text-[10px] font-mono bg-slate-800 text-slate-400 border border-slate-700 pointer-events-none">
            Ctrl + K
          </span>
        </form>
      </div>

      <div className="flex items-center gap-3">
        {user ? (
          <>
            <div className="relative">
              <button
                type="button"
                onClick={() => setNotifOpen((prev) => !prev)}
                className="p-2 rounded-xl text-slate-400 hover:text-white hover:bg-[#131D31] relative transition-colors"
                aria-label="Bildirishnomalar"
              >
                <Bell className="w-5 h-5" />
                {unreadCount > 0 && (
                  <span className="w-2 h-2 rounded-full bg-[#00E5FF] absolute top-2 right-2" />
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 rounded-2xl bg-[#111827] border border-slate-800 shadow-2xl p-4 z-50 space-y-3">
                  <div className="flex items-center justify-between border-b border-slate-800 pb-2">
                    <span className="text-xs font-semibold text-white">Bildirishnomalar</span>
                    <button
                      type="button"
                      onClick={() => setNotifOpen(false)}
                      className="text-[11px] text-slate-400 hover:text-white"
                    >
                      Yopish
                    </button>
                  </div>
                  {notifications.length === 0 ? (
                    <p className="text-xs text-slate-400 py-3 text-center">
                      Hozircha yangi bildirishnomalar yo'q.
                    </p>
                  ) : (
                    <div className="space-y-2 max-h-60 overflow-y-auto">
                      {notifications.slice(0, 5).map((n) => (
                        <div key={n.id} className="p-2.5 rounded-xl bg-[#0B1220] border border-slate-800/80">
                          <p className="text-xs font-medium text-white">{n.title}</p>
                          <p className="text-[11px] text-slate-400 mt-0.5">{n.message}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>

            <div className="flex items-center gap-2.5 pl-2 border-l border-slate-800">
              <Link href={profileHref} className="flex items-center gap-2.5 group">
                <div className="w-9 h-9 rounded-full bg-[#111827] border border-[#00E5FF40] flex items-center justify-center text-slate-300 group-hover:border-[#00E5FF]">
                  <UserIcon className="w-4 h-4 text-[#00E5FF]" />
                </div>
                <div className="hidden md:block text-left">
                  <p className="text-xs font-semibold text-white group-hover:text-[#00E5FF]">
                    {user.full_name}
                  </p>
                  <p className="text-[10px] text-slate-400 capitalize">{user.role}</p>
                </div>
              </Link>

              <button
                type="button"
                onClick={() => logout()}
                title="Tizimdan chiqish"
                aria-label="Tizimdan chiqish"
                className="p-2 rounded-xl text-slate-400 hover:text-[#EF4444] hover:bg-[#EF444415] transition-colors"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          </>
        ) : (
          <div className="flex items-center gap-2">
            <Link href="/login">
              <Button variant="ghost" size="sm">
                <LogIn className="w-4 h-4 mr-1.5" />
                Kirish
              </Button>
            </Link>
            <Link href="/register">
              <Button variant="cyan" size="sm">
                Ro'yxatdan o'tish
              </Button>
            </Link>
          </div>
        )}
      </div>
    </header>
  );
}
