"use client";

import React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ProtectedRoute } from "@/components/auth/protected-route";
import { useAuth } from "@/lib/auth-context";
import { fetchAdminDashboard, AdminDashboardResponse } from "@/lib/api";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { LoadingSpinner } from "@/components/ui/loading";
import {
  Users,
  BookOpen,
  Terminal,
  Activity,
  PlusCircle,
  ShieldCheck,
  Server,
  Database,
  Cpu,
  RefreshCw,
  CheckCircle2,
  XCircle,
  FileText,
  UserCheck,
  Calendar,
  Layers,
} from "lucide-react";

export default function AdminDashboardPage() {
  const { user, accessToken } = useAuth();

  const {
    data,
    isLoading,
    isError,
    error,
    refetch,
  } = useQuery<AdminDashboardResponse>({
    queryKey: ["admin-dashboard", user?.id],
    queryFn: () => fetchAdminDashboard(accessToken || ""),
    enabled: !!accessToken && user?.role === "admin",
  });

  return (
    <ProtectedRoute allowedRoles={["admin"]}>
      <div className="max-w-7xl mx-auto space-y-8 pb-12">
        {/* Loading State */}
        {isLoading && (
          <div className="flex h-[60vh] w-full flex-col items-center justify-center gap-4">
            <LoadingSpinner size="lg" />
            <p className="text-sm font-mono tracking-widest text-[#00E5FF] uppercase animate-pulse">
              Administrator boshqaruv paneli yuklanmoqda...
            </p>
          </div>
        )}

        {/* Error State */}
        {isError && (
          <Card className="border-[#EF444450] bg-[#EF444410] p-6 text-center">
            <h3 className="text-lg font-bold text-white mb-2">Ma'lumotlarni yuklashda xatolik</h3>
            <p className="text-sm text-slate-300 mb-4">
              {(error as Error)?.message || "Server bilan aloqa o'rnatib bo'lmadi"}
            </p>
            <Button variant="cyan" size="sm" onClick={() => refetch()}>
              <RefreshCw className="w-4 h-4 mr-2" />
              Qayta urinish
            </Button>
          </Card>
        )}

        {/* Main Admin Dashboard */}
        {data && (
          <>
            {/* 1. Admin Studio Header Banner */}
            <div className="relative overflow-hidden rounded-3xl bg-gradient-to-r from-[#121927] via-[#162137] to-[#1E142B] border border-[rgba(139,92,246,0.2)] p-6 md:p-8 shadow-2xl">
              <div className="absolute top-0 right-0 w-96 h-96 bg-[#8B5CF60a] rounded-full blur-3xl pointer-events-none" />

              <div className="relative z-10 flex flex-col md:flex-row items-start md:items-center justify-between gap-6">
                <div className="space-y-3 max-w-2xl">
                  <div className="flex items-center gap-2">
                    <Badge variant="destructive" className="font-mono text-xs">
                      Admin Studio
                    </Badge>
                    <Badge variant="cyan" className="font-mono text-xs">
                      RBAC Himoyalangan
                    </Badge>
                    <span className="text-xs text-slate-400 font-mono">
                      Administrator: {user?.full_name}
                    </span>
                  </div>

                  <h1 className="text-2xl md:text-4xl font-extrabold text-white tracking-tight">
                    Platforma boshqaruvi va umumiy statistika
                  </h1>
                  <p className="text-sm text-slate-300 leading-relaxed">
                    Personal Cyber Academy asosiy infratuzilmasi, o'quv kurslari, faol laboratoriya muhitlari va talabalar faolligini real vaqt rejimida nazorat qilish paneli.
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-3">
                  <Link href="/admin/courses">
                    <Button variant="secondary" size="md" className="text-xs font-mono">
                      <PlusCircle className="w-4 h-4 mr-2" />
                      Kurslar
                    </Button>
                  </Link>
                  <Link href="/admin/roadmaps">
                    <Button variant="secondary" size="md" className="text-xs font-mono">
                      <Layers className="w-4 h-4 mr-2" />
                      Roadmaplar
                    </Button>
                  </Link>
                  <Link href="/admin/labs">
                    <Button variant="secondary" size="md" className="text-xs font-mono text-[#00E5FF] border border-[#00E5FF]/40">
                      <Terminal className="w-4 h-4 mr-2 text-[#00E5FF]" />
                      Lab Builder
                    </Button>
                  </Link>
                  <Button variant="cyan" size="md" onClick={() => refetch()}>
                    <RefreshCw className="w-4 h-4 mr-2" />
                    Yangilash
                  </Button>
                </div>
              </div>
            </div>

            {/* 2. Platform Overview Metric Cards */}
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              <Card className="border-[rgba(255,255,255,0.06)] bg-[#111827]/80 hover:border-[#00E5FF40] transition-all">
                <CardHeader className="flex flex-row items-center justify-between pb-2">
                  <CardTitle className="text-xs font-medium text-slate-400">
                    Jami o'quvchilar
                  </CardTitle>
                  <Users className="w-4 h-4 text-[#00E5FF]" />
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold text-white">
                    {data.metrics.total_students} <span className="text-sm font-normal text-slate-400">nafar</span>
                  </div>
                  <p className="text-[11px] text-[#22C55E] mt-1 font-mono">
                    {data.metrics.active_students} ta faol talaba
                  </p>
                </CardContent>
              </Card>

              <Card className="border-[rgba(255,255,255,0.06)] bg-[#111827]/80 hover:border-[#8B5CF640] transition-all">
                <CardHeader className="flex flex-row items-center justify-between pb-2">
                  <CardTitle className="text-xs font-medium text-slate-400">
                    Kurslar soni
                  </CardTitle>
                  <BookOpen className="w-4 h-4 text-[#8B5CF6]" />
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold text-white">
                    {data.metrics.total_courses} <span className="text-sm font-normal text-slate-400">ta</span>
                  </div>
                  <p className="text-[11px] text-slate-400 mt-1 font-mono">
                    {data.metrics.published_courses} ta chop etilgan
                  </p>
                </CardContent>
              </Card>

              <Card className="border-[rgba(255,255,255,0.06)] bg-[#111827]/80 hover:border-[#00E5FF40] transition-all">
                <CardHeader className="flex flex-row items-center justify-between pb-2">
                  <CardTitle className="text-xs font-medium text-slate-400">
                    Jami darslar
                  </CardTitle>
                  <FileText className="w-4 h-4 text-[#00E5FF]" />
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold text-white">
                    {data.metrics.total_lessons} <span className="text-sm font-normal text-slate-400">ta</span>
                  </div>
                  <p className="text-[11px] text-slate-400 mt-1">
                    Barcha modullar bo'yicha
                  </p>
                </CardContent>
              </Card>

              <Card className="border-[rgba(255,255,255,0.06)] bg-[#111827]/80 hover:border-[#22C55E40] transition-all">
                <CardHeader className="flex flex-row items-center justify-between pb-2">
                  <CardTitle className="text-xs font-medium text-slate-400">
                    Faol Lab Sessiyalari
                  </CardTitle>
                  <Terminal className="w-4 h-4 text-[#22C55E]" />
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold text-white">
                    {data.metrics.active_lab_sessions} <span className="text-sm font-normal text-slate-400">VM/pod</span>
                  </div>
                  <p className="text-[11px] text-[#22C55E] mt-1 font-mono">
                    Running holatida
                  </p>
                </CardContent>
              </Card>
            </div>

            {/* 3. Platform Health Monitor */}
            <Card className="border-[rgba(255,255,255,0.06)] bg-[#111827] p-6">
              <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 border-b border-slate-800 pb-4 mb-4">
                <div className="flex items-center gap-3">
                  <div className={`w-3 h-3 rounded-full ${data.platform_health.database_connected ? "bg-[#22C55E] animate-pulse" : "bg-[#EF4444]"}`} />
                  <h3 className="text-base font-bold text-white flex items-center gap-2">
                    <Server className="w-4 h-4 text-[#00E5FF]" />
                    Infratuzilma va platforma holati (Health Monitor)
                  </h3>
                </div>
                <Badge
                  variant={data.platform_health.status === "healthy" ? "success" : "warning"}
                  className="font-mono text-xs uppercase"
                >
                  Holat: {data.platform_health.status}
                </Badge>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-4 flex items-center gap-3">
                  <Database className="w-8 h-8 text-[#00E5FF]" />
                  <div>
                    <div className="text-xs text-slate-400 font-mono">PostgreSQL Baza</div>
                    <div className="text-sm font-bold text-white flex items-center gap-1.5 mt-0.5">
                      {data.platform_health.database_connected ? (
                        <>
                          <CheckCircle2 className="w-4 h-4 text-[#22C55E]" />
                          Uланган (Online)
                        </>
                      ) : (
                        <>
                          <XCircle className="w-4 h-4 text-[#EF4444]" />
                          Aloqa uzilgan
                        </>
                      )}
                    </div>
                  </div>
                </div>

                <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-4 flex items-center gap-3">
                  <Cpu className="w-8 h-8 text-[#EF4444]" />
                  <div>
                    <div className="text-xs text-slate-400 font-mono">Redis Cache & Limiter</div>
                    <div className="text-sm font-bold text-white flex items-center gap-1.5 mt-0.5">
                      {data.platform_health.redis_connected ? (
                        <>
                          <CheckCircle2 className="w-4 h-4 text-[#22C55E]" />
                          Faol (Online)
                        </>
                      ) : (
                        <>
                          <span className="text-xs text-[#F59E0B] font-mono">Lokal xotira fallback rejimida</span>
                        </>
                      )}
                    </div>
                  </div>
                </div>

                <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-4 flex items-center gap-3">
                  <Activity className="w-8 h-8 text-[#8B5CF6]" />
                  <div>
                    <div className="text-xs text-slate-400 font-mono">Celery Lab Queue</div>
                    <div className="text-sm font-bold text-white mt-0.5 font-mono">
                      {data.platform_health.celery_status}
                    </div>
                  </div>
                </div>
              </div>
            </Card>

            {/* 4. Course Enrollment & Completion Statistics */}
            <div>
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-lg font-bold text-white flex items-center gap-2">
                  <Layers className="w-5 h-5 text-[#8B5CF6]" />
                  Kurslar bo'yicha o'quvchilar statistikasi
                </h2>
                <span className="text-xs text-slate-400 font-mono">
                  Jami kurslar: {data.enrollment_stats.length} ta
                </span>
              </div>

              {data.enrollment_stats.length > 0 ? (
                <div className="overflow-x-auto rounded-2xl border border-[rgba(255,255,255,0.06)] bg-[#111827]">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-slate-800 bg-slate-900/50 font-mono text-slate-400">
                      <tr>
                        <th className="p-4">Kurs nomi</th>
                        <th className="p-4">Kategoriya</th>
                        <th className="p-4">Yozilgan talabalar</th>
                        <th className="p-4">Tugatganlar</th>
                        <th className="p-4">Yakunlash ko'rsatkichi</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800 text-slate-200">
                      {data.enrollment_stats.map((stat) => {
                        const completionRate =
                          stat.enrollments_count > 0
                            ? Math.round((stat.completions_count / stat.enrollments_count) * 100)
                            : 0;

                        return (
                          <tr key={stat.course_id} className="hover:bg-slate-900/30 transition-colors">
                            <td className="p-4 font-semibold text-white">
                              {stat.course_title}
                            </td>
                            <td className="p-4">
                              <Badge variant="violet" className="text-[10px]">
                                {stat.category}
                              </Badge>
                            </td>
                            <td className="p-4 font-mono font-bold text-white">
                              {stat.enrollments_count} nafar
                            </td>
                            <td className="p-4 font-mono text-[#22C55E]">
                              {stat.completions_count} nafar
                            </td>
                            <td className="p-4">
                              <div className="flex items-center gap-2">
                                <div className="w-24 bg-slate-800 h-1.5 rounded-full overflow-hidden">
                                  <div
                                    className="bg-gradient-to-r from-[#8B5CF6] to-[#00E5FF] h-full"
                                    style={{ width: `${completionRate}%` }}
                                  />
                                </div>
                                <span className="font-mono text-xs">{completionRate}%</span>
                              </div>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              ) : (
                <Card className="border-dashed border-slate-800 bg-[#111827]/40 p-8 text-center">
                  <p className="text-xs text-slate-400">
                    Hozircha tizimda birorta kurs mavjud emas. Yangi kurs yaratish uchun yuqoridagi "Yangi kurs" tugmasidan foydalaning.
                  </p>
                </Card>
              )}
            </div>

            {/* 5. Two-column grid: Recent Registrations & Live Student Activity Feed */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
              {/* Recent Student Registrations */}
              <div>
                <div className="flex items-center justify-between mb-4">
                  <h2 className="text-lg font-bold text-white flex items-center gap-2">
                    <UserCheck className="w-5 h-5 text-[#00E5FF]" />
                    So'nggi ro'yxatdan o'tganlar
                  </h2>
                  <span className="text-xs text-slate-400 font-mono">
                    {data.recent_registrations.length} nafar
                  </span>
                </div>

                {data.recent_registrations.length > 0 ? (
                  <Card className="border-[rgba(255,255,255,0.06)] bg-[#111827] divide-y divide-slate-800 overflow-hidden">
                    {data.recent_registrations.map((st) => (
                      <div key={st.id} className="p-4 flex items-center justify-between text-xs">
                        <div className="space-y-0.5">
                          <div className="font-bold text-white flex items-center gap-2">
                            <span>{st.full_name}</span>
                            {st.is_verified && (
                              <Badge variant="success" className="text-[9px] py-0 px-1.5">
                                Tasdiqlangan
                              </Badge>
                            )}
                          </div>
                          <div className="text-slate-400 font-mono">{st.email}</div>
                        </div>

                        <div className="text-right">
                          <span className={`inline-block px-2 py-0.5 rounded-full text-[10px] font-mono ${st.is_active ? "bg-[#22C55E15] text-[#22C55E]" : "bg-[#EF444415] text-[#EF4444]"}`}>
                            {st.is_active ? "Faol" : "Nofaol"}
                          </span>
                          <div className="text-[10px] text-slate-500 font-mono mt-0.5">
                            {new Date(st.created_at).toLocaleDateString("uz-UZ")}
                          </div>
                        </div>
                      </div>
                    ))}
                  </Card>
                ) : (
                  <Card className="border-dashed border-slate-800 bg-[#111827]/40 p-8 text-center">
                    <p className="text-xs text-slate-400">
                      Hozircha ro'yxatdan o'tgan o'quvchilar mavjud emas.
                    </p>
                  </Card>
                )}
              </div>

              {/* Student Activity Live Feed */}
              <div>
                <div className="flex items-center justify-between mb-4">
                  <h2 className="text-lg font-bold text-white flex items-center gap-2">
                    <Activity className="w-5 h-5 text-[#22C55E]" />
                    Talabalar faolligi (Live Activity)
                  </h2>
                </div>

                {data.recent_activities.length > 0 ? (
                  <Card className="border-[rgba(255,255,255,0.06)] bg-[#111827] p-5 space-y-4">
                    {data.recent_activities.map((act) => (
                      <div key={act.id} className="flex items-start gap-3 text-xs border-b border-slate-800/60 pb-3 last:border-b-0 last:pb-0">
                        <div className="w-2 h-2 rounded-full bg-[#22C55E] mt-1 shrink-0" />
                        <div className="flex-1">
                          <div className="flex items-center justify-between">
                            <span className="font-semibold text-white">
                              {act.user_name}
                            </span>
                            <span className="text-[10px] text-slate-500 font-mono">
                              {new Date(act.created_at).toLocaleTimeString("uz-UZ", {
                                hour: "2-digit",
                                minute: "2-digit",
                              })}
                            </span>
                          </div>
                          <p className="text-slate-300 mt-0.5">{act.title}</p>
                          <span className="text-[10px] text-slate-500 font-mono">
                            {act.user_email}
                          </span>
                        </div>
                      </div>
                    ))}
                  </Card>
                ) : (
                  <Card className="border-dashed border-slate-800 bg-[#111827]/40 p-8 text-center">
                    <p className="text-xs text-slate-400">
                      Hozircha talabalar faolligi qayd etilmagan.
                    </p>
                  </Card>
                )}
              </div>
            </div>
          </>
        )}
      </div>
    </ProtectedRoute>
  );
}
