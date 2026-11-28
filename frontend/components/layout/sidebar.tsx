"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import {
  LayoutDashboard,
  BookOpen,
  Map,
  Terminal,
  Shield,
  Layers,
  GraduationCap,
  Lock,
  CreditCard,
  DollarSign,
  Server,
  FileCode2,
  X,
} from "lucide-react";
import { cn } from "@/lib/utils";

interface NavItem {
  name: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  badge?: string;
}

interface SidebarProps {
  mobileOpen?: boolean;
  onClose?: () => void;
}

export function Sidebar({ mobileOpen = false, onClose }: SidebarProps) {
  const pathname = usePathname();
  const { user } = useAuth();

  const publicItems: NavItem[] = [
    { name: "Bosh sahifa", href: "/", icon: LayoutDashboard },
    { name: "Kurslar", href: "/courses", icon: BookOpen },
    { name: "Roadmaplar", href: "/roadmaps", icon: Map },
    { name: "Laboratoriyalar", href: "/labs", icon: Terminal },
    { name: "Tariflar", href: "/pricing", icon: CreditCard },
  ];

  const studentItems: NavItem[] = [
    { name: "Bosh sahifa", href: "/", icon: LayoutDashboard },
    { name: "O'quvchi xonasi", href: "/student", icon: GraduationCap },
    { name: "Kurslar", href: "/courses", icon: BookOpen },
    { name: "Mening roadmaplarim", href: "/student/roadmaps", icon: Map },
    { name: "Laboratoriyalar", href: "/labs", icon: Terminal },
    { name: "Advanced Labs", href: "/advanced-labs", icon: Shield, badge: "Pro" },
    { name: "Obuna va to'lovlar", href: "/student/subscription", icon: CreditCard },
  ];

  const instructorItems: NavItem[] = [
    { name: "Bosh sahifa", href: "/", icon: LayoutDashboard },
    { name: "O'qituvchi paneli", href: "/instructor", icon: GraduationCap },
    { name: "Mening kurslarim", href: "/instructor/courses", icon: BookOpen },
    { name: "Roadmaplar", href: "/instructor/roadmaps", icon: Map },
    { name: "Lab Builder", href: "/instructor/labs", icon: Terminal },
    { name: "Lab Shablonlari", href: "/instructor/lab-templates", icon: FileCode2 },
  ];

  const adminItems: NavItem[] = [
    { name: "Bosh sahifa", href: "/", icon: LayoutDashboard },
    { name: "Admin Studio", href: "/admin", icon: Lock, badge: "Admin" },
    { name: "Kurslar boshqaruvi", href: "/admin/courses", icon: BookOpen },
    { name: "Roadmaplar", href: "/admin/roadmaps", icon: Map },
    { name: "Lab Builder", href: "/admin/labs", icon: Terminal },
    { name: "Advanced Labs", href: "/admin/advanced-labs", icon: Layers },
    { name: "Lab Workerlar", href: "/admin/lab-workers", icon: Server },
    { name: "Monetizatsiya", href: "/admin/monetization", icon: DollarSign },
  ];

  let navigationItems = publicItems;
  if (user?.role === "student") navigationItems = studentItems;
  else if (user?.role === "instructor") navigationItems = instructorItems;
  else if (user?.role === "admin") navigationItems = adminItems;

  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 bg-black/60 backdrop-blur-sm z-40 md:hidden"
          onClick={onClose}
        />
      )}

      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-50 w-64 bg-[#0B1220] border-r border-[rgba(255,255,255,0.08)] flex flex-col h-screen select-none transition-transform duration-200 md:sticky md:top-0 md:translate-x-0",
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        )}
      >
        <div className="h-16 flex items-center justify-between px-5 border-b border-[rgba(255,255,255,0.06)]">
          <Link href="/" onClick={onClose} className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-[#00E5FF26] to-[#8B5CF626] border border-[#00E5FF40] flex items-center justify-center text-[#00E5FF]">
              <Shield className="w-5 h-5" />
            </div>
            <div>
              <span className="font-extrabold text-base tracking-tight text-white">
                Cyber<span className="text-[#00E5FF]">Academy</span>
              </span>
              <p className="text-[10px] text-slate-400 uppercase tracking-widest">
                LMS Platform
              </p>
            </div>
          </Link>

          <button
            type="button"
            onClick={onClose}
            className="md:hidden p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-[#131D31]"
            aria-label="Menyuni yopish"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 py-5 px-3 space-y-1 overflow-y-auto">
          {navigationItems.map((item) => {
            const isActive =
              item.href === "/"
                ? pathname === "/"
                : pathname === item.href || pathname.startsWith(`${item.href}/`);
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={onClose}
                className={cn(
                  "flex items-center justify-between px-3.5 py-2.5 rounded-xl text-sm font-medium transition-colors group",
                  isActive
                    ? "bg-[#131D31] text-[#00E5FF] border border-[#00E5FF33]"
                    : "text-slate-400 hover:text-slate-100 hover:bg-[#131D31]/60"
                )}
              >
                <div className="flex items-center gap-3 min-w-0">
                  <Icon
                    className={cn(
                      "w-4 h-4 shrink-0 transition-colors",
                      isActive ? "text-[#00E5FF]" : "text-slate-500 group-hover:text-slate-300"
                    )}
                  />
                  <span className="truncate">{item.name}</span>
                </div>
                {item.badge && (
                  <span className="text-[10px] uppercase font-semibold tracking-wider px-2 py-0.5 rounded-full bg-[#00E5FF1A] text-[#00E5FF] border border-[#00E5FF33] shrink-0">
                    {item.badge}
                  </span>
                )}
              </Link>
            );
          })}
        </nav>

        <div className="p-4 border-t border-[rgba(255,255,255,0.06)] bg-[#0B1220]">
          <div className="p-3 rounded-xl bg-[#111827] border border-[rgba(255,255,255,0.08)] flex items-center gap-3">
            <div className="w-9 h-9 rounded-full bg-[#8B5CF626] border border-[#8B5CF640] flex items-center justify-center text-[#8B5CF6] font-bold text-xs shrink-0">
              {user ? user.full_name.substring(0, 2).toUpperCase() : "CA"}
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-xs font-semibold text-white truncate">
                {user ? user.full_name : "Mehmon rejimi"}
              </p>
              <p className="text-[11px] text-slate-400 capitalize truncate">
                {user ? user.role : "Kiberxavfsizlik akademiyasi"}
              </p>
            </div>
          </div>
        </div>
      </aside>
    </>
  );
}
