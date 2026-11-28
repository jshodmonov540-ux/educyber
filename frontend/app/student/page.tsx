"use client";

import React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ProtectedRoute } from "@/components/auth/protected-route";
import { useAuth } from "@/lib/auth-context";
import { fetchStudentDashboard, StudentDashboardResponse } from "@/lib/api";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { LoadingSpinner } from "@/components/ui/loading";
import {
  BookOpen,
  Terminal,
  Award,
  PlayCircle,
  Clock,
  Calendar,
  CheckCircle2,
  Circle,
  Bell,
  Activity,
  Layers,
  ArrowRight,
  Flame,
  Zap,
  Server,
  RefreshCw,
  PowerOff,
  Video,
  Sparkles,
} from "lucide-react";

export default function StudentDashboardPage() {
  const { user, accessToken } = useAuth();

  const {
    data,
    isLoading,
    isError,
    error,
    refetch,
  } = useQuery<StudentDashboardResponse>({
    queryKey: ["student-dashboard", user?.id],
    queryFn: () => fetchStudentDashboard(accessToken || ""),
    enabled: !!accessToken && !!user,
  });

  return (
    <ProtectedRoute allowedRoles={["student", "instructor", "admin"]}>
      <div className="max-w-7xl mx-auto space-y-8 pb-12">
        {/* Loading State */}
        {isLoading && (
          <div className="flex h-[60vh] w-full flex-col items-center justify-center gap-4">
            <LoadingSpinner size="lg" />
            <p className="text-sm font-mono tracking-widest text-[#00E5FF] uppercase animate-pulse">
              Talaba profili va o'quv ko'rsatkichlari yuklanmoqda...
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

        {/* Main Dashboard Content */}
        {data && (
          <>
            {/* 1. Personalized Cyber Welcome Banner */}
            <div className="relative overflow-hidden rounded-3xl bg-gradient-to-r from-[#0E1626] via-[#121E36] to-[#1C1A3E] border border-[rgba(0,229,255,0.15)] p-6 md:p-8 shadow-2xl">
              <div className="absolute top-0 right-0 w-96 h-96 bg-[#00E5FF08] rounded-full blur-3xl pointer-events-none" />
              <div className="absolute -bottom-10 right-20 w-80 h-80 bg-[#8B5CF60a] rounded-full blur-2xl pointer-events-none" />

              <div className="relative z-10 flex flex-col md:flex-row items-start md:items-center justify-between gap-6">
                <div className="space-y-3 max-w-2xl">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="cyan" className="font-mono text-xs">
                      Talaba Portali
                    </Badge>
                    <Badge variant="violet" className="font-mono text-xs">
                      {data.overview.level}
                    </Badge>
                    {data.overview.streak_days > 0 && (
                      <span className="flex items-center gap-1 text-xs text-[#F59E0B] font-mono px-2 py-0.5 rounded-full bg-[#F59E0B15] border border-[#F59E0B30]">
                        <Flame className="w-3.5 h-3.5 fill-[#F59E0B]" />
                        {data.overview.streak_days} kunlik streak
                      </span>
                    )}
                  </div>

                  <h1 className="text-2xl md:text-4xl font-extrabold text-white tracking-tight">
                    Assalomu alaykum, <span className="text-[#00E5FF]">{data.full_name}</span>! 👋
                  </h1>
                  <p className="text-sm text-slate-300 leading-relaxed">
                    Bugun ham kiberxavfsizlik amaliyotlarini davom ettiramiz. Tizimli o'qish va muntazam laboratoriya topshiriqlari sizni professional darajaga olib chiqadi.
                  </p>
                </div>

                <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3 w-full md:w-auto">
                  {data.continue_learning ? (
                    <Link href={`/courses/${data.continue_learning.course_slug}/lessons/${data.continue_learning.lesson_slug}`}>
                      <Button variant="cyan" size="lg" className="w-full shadow-lg shadow-[#00E5FF25]">
                        <PlayCircle className="w-5 h-5 mr-2" />
                        Darsni davom ettirish
                      </Button>
                    </Link>
                  ) : (
                    <Link href="/courses">
                      <Button variant="cyan" size="lg" className="w-full">
                        <BookOpen className="w-5 h-5 mr-2" />
                        Kurslarni ko'rish
                      </Button>
                    </Link>
                  )}
                </div>
              </div>
            </div>

            {/* 2. Top Overview Metric Cards */}
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              <Card className="border-[rgba(255,255,255,0.06)] bg-[#111827]/80 hover:border-[#00E5FF40] transition-all">
                <CardHeader className="flex flex-row items-center justify-between pb-2">
                  <CardTitle className="text-xs font-medium text-slate-400">
                    Faol kurslar
                  </CardTitle>
                  <BookOpen className="w-4 h-4 text-[#00E5FF]" />
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold text-white">
                    {data.overview.enrolled_courses_count} <span className="text-sm font-normal text-slate-400">ta</span>
                  </div>
                  <p className="text-[11px] text-slate-400 mt-1">
                    Ro'yxatdan o'tilgan ta'lim kurslari
                  </p>
                </CardContent>
              </Card>

              <Card className="border-[rgba(255,255,255,0.06)] bg-[#111827]/80 hover:border-[#8B5CF640] transition-all">
                <CardHeader className="flex flex-row items-center justify-between pb-2">
                  <CardTitle className="text-xs font-medium text-slate-400">
                    Bajarilgan darslar
                  </CardTitle>
                  <CheckCircle2 className="w-4 h-4 text-[#8B5CF6]" />
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold text-white">
                    {data.overview.completed_lessons_count} <span className="text-sm font-normal text-slate-400">ta</span>
                  </div>
                  <p className="text-[11px] text-[#22C55E] mt-1 font-mono">
                    +{data.overview.xp} XP to'plandi
                  </p>
                </CardContent>
              </Card>

              <Card className="border-[rgba(255,255,255,0.06)] bg-[#111827]/80 hover:border-[#22C55E40] transition-all">
                <CardHeader className="flex flex-row items-center justify-between pb-2">
                  <CardTitle className="text-xs font-medium text-slate-400">
                    Faol laboratoriyalar
                  </CardTitle>
                  <Terminal className="w-4 h-4 text-[#22C55E]" />
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold text-white">
                    {data.overview.active_labs_count} <span className="text-sm font-normal text-slate-400">sessiya</span>
                  </div>
                  <p className="text-[11px] text-slate-400 mt-1">
                    Jonli ishlayotgan VM/konteynerlar
                  </p>
                </CardContent>
              </Card>

              <Card className="border-[rgba(255,255,255,0.06)] bg-[#111827]/80 hover:border-[#F59E0B40] transition-all">
                <CardHeader className="flex flex-row items-center justify-between pb-2">
                  <CardTitle className="text-xs font-medium text-slate-400">
                    Umumiy progress
                  </CardTitle>
                  <Zap className="w-4 h-4 text-[#F59E0B]" />
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold text-white">
                    {data.overview.overall_progress_percentage}%
                  </div>
                  <div className="w-full bg-slate-800 h-1.5 rounded-full mt-2 overflow-hidden">
                    <div
                      className="bg-gradient-to-r from-[#00E5FF] to-[#22C55E] h-full transition-all duration-500"
                      style={{ width: `${data.overview.overall_progress_percentage}%` }}
                    />
                  </div>
                </CardContent>
              </Card>
            </div>

            {/* 3. Main Dashboard Layout: Left (Main Content) & Right (Sidebar Widgets) */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
              {/* Left Column (2 Cols on lg) */}
              <div className="lg:col-span-2 space-y-8">
                {/* Continue Learning Section */}
                <div>
                  <div className="flex items-center justify-between mb-4">
                    <h2 className="text-lg font-bold text-white flex items-center gap-2">
                      <PlayCircle className="w-5 h-5 text-[#00E5FF]" />
                      Davom etayotgan dars
                    </h2>
                    <Link href="/courses" className="text-xs text-[#00E5FF] hover:underline font-mono">
                      Barcha kurslar &rarr;
                    </Link>
                  </div>

                  {data.continue_learning ? (
                    <Card className="border-[rgba(0,229,255,0.2)] bg-gradient-to-br from-[#111827] to-[#141F36] p-6 hover:border-[#00E5FF50] transition-all">
                      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
                        <div className="space-y-2">
                          <div className="flex items-center gap-2">
                            <Badge variant="cyan" className="text-[10px]">
                              {data.continue_learning.course_title}
                            </Badge>
                            <span className="text-xs text-slate-400 flex items-center gap-1 font-mono">
                              <Clock className="w-3.5 h-3.5" />
                              {data.continue_learning.duration_minutes} daqiqa
                            </span>
                          </div>
                          <h3 className="text-xl font-bold text-white">
                            {data.continue_learning.lesson_title}
                          </h3>
                          <div className="flex items-center gap-3">
                            <div className="w-48 bg-slate-800 h-2 rounded-full overflow-hidden">
                              <div
                                className="bg-[#00E5FF] h-full"
                                style={{ width: `${data.continue_learning.course_progress_percentage}%` }}
                              />
                            </div>
                            <span className="text-xs font-mono text-[#00E5FF]">
                              {data.continue_learning.course_progress_percentage}% yakunlandi
                            </span>
                          </div>
                        </div>

                        <Link
                          href={`/courses/${data.continue_learning.course_slug}/lessons/${data.continue_learning.lesson_slug}`}
                        >
                          <Button variant="cyan" size="md">
                            Davom ettirish
                            <ArrowRight className="w-4 h-4 ml-2" />
                          </Button>
                        </Link>
                      </div>
                    </Card>
                  ) : (
                    <Card className="border-dashed border-slate-800 bg-[#111827]/50 p-6 text-center">
                      <p className="text-sm text-slate-400 mb-3">
                        Hozircha davom ettirish uchun faol dars mavjud emas.
                      </p>
                      <Link href="/courses">
                        <Button variant="secondary" size="sm">
                          Yangi kursni tanlash
                        </Button>
                      </Link>
                    </Card>
                  )}
                </div>

                {/* My Enrolled Courses */}
                <div>
                  <div className="flex items-center justify-between mb-4">
                    <h2 className="text-lg font-bold text-white flex items-center gap-2">
                      <BookOpen className="w-5 h-5 text-[#8B5CF6]" />
                      Mening kurslarim
                    </h2>
                    <span className="text-xs text-slate-400 font-mono">
                      Jami: {data.courses.length} ta
                    </span>
                  </div>

                  {data.courses.length > 0 ? (
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                      {data.courses.map((course) => (
                        <Card
                          key={course.id}
                          className="border-[rgba(255,255,255,0.06)] bg-[#111827] hover:border-[#8B5CF650] transition-all flex flex-col justify-between"
                        >
                          <CardHeader className="p-5 pb-3">
                            <div className="flex items-center justify-between mb-2">
                              <Badge variant="violet" className="text-[10px]">
                                {course.category}
                              </Badge>
                              <Badge variant="neutral" className="text-[10px]">
                                {course.difficulty}
                              </Badge>
                            </div>
                            <CardTitle className="text-base font-bold text-white line-clamp-1">
                              {course.title}
                            </CardTitle>
                            <p className="text-xs text-slate-400 line-clamp-2 mt-1">
                              {course.description}
                            </p>
                          </CardHeader>

                          <CardContent className="p-5 pt-0 space-y-4">
                            <div>
                              <div className="flex justify-between text-xs text-slate-400 mb-1 font-mono">
                                <span>Progress</span>
                                <span className="text-[#8B5CF6] font-bold">
                                  {course.completed_lessons}/{course.total_lessons} dars ({course.progress_percentage}%)
                                </span>
                              </div>
                              <div className="w-full bg-slate-800 h-1.5 rounded-full overflow-hidden">
                                <div
                                  className="bg-gradient-to-r from-[#8B5CF6] to-[#00E5FF] h-full"
                                  style={{ width: `${course.progress_percentage}%` }}
                                />
                              </div>
                            </div>

                            <Link href={`/courses/${course.slug}`} className="block">
                              <Button
                                variant={course.progress_percentage > 0 ? "secondary" : "cyan"}
                                size="sm"
                                className="w-full"
                              >
                                {course.progress_percentage > 0 ? "Davom ettirish" : "Kursni boshlash"}
                              </Button>
                            </Link>
                          </CardContent>
                        </Card>
                      ))}
                    </div>
                  ) : (
                    <Card className="border-dashed border-slate-800 bg-[#111827]/40 p-8 text-center">
                      <div className="w-12 h-12 rounded-2xl bg-slate-800 flex items-center justify-center mx-auto mb-3 text-slate-400">
                        <BookOpen className="w-6 h-6" />
                      </div>
                      <h4 className="text-base font-semibold text-white mb-1">
                        Hozircha birorta kursga yozilmagansiz
                      </h4>
                      <p className="text-xs text-slate-400 max-w-sm mx-auto mb-4">
                        Kiberxavfsizlik yo'nalishidagi tizimli kurslar katalogimizdan o'zingizga mos dasturni tanlang.
                      </p>
                      <Link href="/courses">
                        <Button variant="cyan" size="sm">
                          Kurslar katalogini ochish
                        </Button>
                      </Link>
                    </Card>
                  )}
                </div>

                {/* Lab Workspace (Phase 4 / Lab Engine integration placeholder) */}
                <div>
                  <div className="flex items-center justify-between mb-4">
                    <h2 className="text-lg font-bold text-white flex items-center gap-2">
                      <Terminal className="w-5 h-5 text-[#22C55E]" />
                      Laboratoriya muhiti (Lab Workspace)
                    </h2>
                    <Badge variant="neutral" className="text-[10px] font-mono">
                      Phase 4 / Lab Engine
                    </Badge>
                  </div>

                  <Card className="border-dashed border-slate-800 bg-[#111827]/40 p-6 text-center space-y-3">
                    <div className="w-12 h-12 rounded-2xl bg-slate-800/80 border border-slate-700/50 flex items-center justify-center mx-auto text-[#00E5FF]">
                      <Terminal className="w-6 h-6" />
                    </div>
                    <div className="space-y-1">
                      <h4 className="text-sm font-semibold text-white">
                        Lab Engine hali mavjud emas
                      </h4>
                      <p className="text-xs text-slate-400 max-w-md mx-auto">
                        Izolyatsiyalangan Docker va KVM virtual mashinalari, xterm.js veb-terminali hamda SSH Gateway infratuzilmasi keyingi Lab Engine bosqichida to'liq integratsiya qilinadi.
                      </p>
                    </div>
                    <div className="pt-1">
                      <Button variant="secondary" size="sm" disabled className="cursor-not-allowed opacity-60 text-xs font-mono">
                        Terminal Gateway (Kutilmoqda)
                      </Button>
                    </div>
                  </Card>
                </div>

                {/* Upcoming Classes */}
                <div>
                  <div className="flex items-center justify-between mb-4">
                    <h2 className="text-lg font-bold text-white flex items-center gap-2">
                      <Calendar className="w-5 h-5 text-[#00E5FF]" />
                      Yaqinlashib kelayotgan darslar
                    </h2>
                  </div>

                  {data.upcoming_classes.length > 0 ? (
                    <div className="space-y-3">
                      {data.upcoming_classes.map((cls) => (
                        <Card
                          key={cls.id}
                          className="border-[rgba(255,255,255,0.06)] bg-[#111827] p-4 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4"
                        >
                          <div className="space-y-1">
                            <div className="flex items-center gap-2">
                              {cls.is_live && (
                                <span className="inline-flex items-center gap-1 text-[10px] text-[#EF4444] bg-[#EF444415] border border-[#EF444430] px-2 py-0.5 rounded-full font-mono">
                                  <Video className="w-3 h-3" />
                                  Jonli dars
                                </span>
                              )}
                              <span className="text-xs text-slate-400 font-mono">
                                Ustoz: {cls.instructor_name}
                              </span>
                            </div>
                            <h4 className="text-sm font-bold text-white">
                              {cls.title}
                            </h4>
                            <p className="text-xs text-slate-400 font-mono">
                              Vaqt: {new Date(cls.scheduled_at).toLocaleString("uz-UZ")} ({cls.duration_minutes} daqiqa)
                            </p>
                          </div>

                          {cls.meeting_url && (
                            <a href={cls.meeting_url} target="_blank" rel="noopener noreferrer">
                              <Button variant="secondary" size="sm">
                                Havolani ochish
                              </Button>
                            </a>
                          )}
                        </Card>
                      ))}
                    </div>
                  ) : (
                    <Card className="border-dashed border-slate-800 bg-[#111827]/40 p-6 text-center">
                      <p className="text-xs text-slate-400">
                        Yaqin kunlarda rejalashtirilgan ochiq yoki jonli darslar mavjud emas.
                      </p>
                    </Card>
                  )}
                </div>
              </div>

              {/* Right Column / Side Panels (1 Col on lg) */}
              <div className="space-y-8">
                {/* Learning Progress & XP Gauge */}
                <Card className="border-[rgba(255,255,255,0.06)] bg-[#111827] p-6 space-y-5">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-bold text-white flex items-center gap-2">
                      <Sparkles className="w-4 h-4 text-[#00E5FF]" />
                      Mening progressim
                    </h3>
                    <Badge variant="cyan" className="font-mono text-[10px]">
                      {data.overview.level}
                    </Badge>
                  </div>

                  <div className="text-center py-2">
                    <div className="text-3xl font-extrabold text-white font-mono">
                      {data.overview.xp} <span className="text-xs text-slate-400 font-normal">XP</span>
                    </div>
                    <p className="text-xs text-slate-400 mt-1">
                      Keyingi darajagacha: {Math.max(0, data.overview.next_level_xp - data.overview.xp)} XP kerak
                    </p>
                    <div className="w-full bg-slate-800 h-2 rounded-full mt-3 overflow-hidden">
                      <div
                        className="bg-gradient-to-r from-[#00E5FF] via-[#8B5CF6] to-[#22C55E] h-full"
                        style={{
                          width: `${Math.min(100, Math.floor((data.overview.xp / data.overview.next_level_xp) * 100))}%`,
                        }}
                      />
                    </div>
                  </div>

                  <div className="border-t border-slate-800 pt-4 grid grid-cols-2 gap-4 text-center">
                    <div>
                      <div className="text-lg font-bold text-white font-mono">
                        {data.overview.certificates_count}
                      </div>
                      <div className="text-[11px] text-slate-400">Sertifikatlar</div>
                    </div>
                    <div>
                      <div className="text-lg font-bold text-white font-mono">
                        {data.overview.streak_days} kun
                      </div>
                      <div className="text-[11px] text-slate-400">Ketma-ket o'qish</div>
                    </div>
                  </div>
                </Card>

                {/* Roadmaps Widget */}
                <Card className="border-[rgba(255,255,255,0.06)] bg-[#111827] p-6 space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-bold text-white flex items-center gap-2">
                      <Layers className="w-4 h-4 text-[#8B5CF6]" />
                      Roadmap progressi
                    </h3>
                    <Link href="/roadmaps" className="text-xs text-[#00E5FF] hover:underline font-mono">
                      Batafsil
                    </Link>
                  </div>

                  {data.roadmaps.length > 0 ? (
                    <div className="space-y-4">
                      {data.roadmaps.map((rm) => (
                        <div key={rm.id} className="space-y-2">
                          <div className="flex items-center justify-between text-xs font-semibold text-white">
                            <span>{rm.title}</span>
                            <span className="text-[#00E5FF] font-mono">{rm.progress_percentage}%</span>
                          </div>
                          <div className="w-full bg-slate-800 h-1.5 rounded-full overflow-hidden">
                            <div
                              className="bg-[#00E5FF] h-full"
                              style={{ width: `${rm.progress_percentage}%` }}
                            />
                          </div>
                          {rm.stages.length > 0 && (
                            <div className="space-y-1.5 pt-2">
                              {rm.stages.slice(0, 4).map((st, idx) => (
                                <div key={st.id} className="flex items-center gap-2 text-xs text-slate-300">
                                  {idx === 0 ? (
                                    <CheckCircle2 className="w-3.5 h-3.5 text-[#22C55E]" />
                                  ) : (
                                    <Circle className="w-3.5 h-3.5 text-slate-600" />
                                  )}
                                  <span className="truncate">{st.title}</span>
                                </div>
                              ))}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="text-xs text-slate-400 text-center py-4">
                      Hozircha biriktirilgan roadmaplar yo'q.
                    </p>
                  )}
                </Card>

                {/* Achievements Badges */}
                <Card className="border-[rgba(255,255,255,0.06)] bg-[#111827] p-6 space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-bold text-white flex items-center gap-2">
                      <Award className="w-4 h-4 text-[#F59E0B]" />
                      Yutuqlar va nishonlar
                    </h3>
                    <span className="text-xs text-slate-400 font-mono">
                      {data.achievements.length} ta
                    </span>
                  </div>

                  {data.achievements.length > 0 ? (
                    <div className="grid grid-cols-2 gap-3">
                      {data.achievements.map((ach) => (
                        <div
                          key={ach.id}
                          className="rounded-xl border border-slate-800 bg-slate-900/50 p-3 text-center space-y-1 hover:border-[#F59E0B50] transition-colors"
                        >
                          <div className="w-8 h-8 rounded-full bg-[#F59E0B15] border border-[#F59E0B30] flex items-center justify-center mx-auto text-[#F59E0B]">
                            <Award className="w-4 h-4" />
                          </div>
                          <div className="text-xs font-bold text-white truncate">
                            {ach.title}
                          </div>
                          <div className="text-[10px] text-slate-400 line-clamp-1">
                            {ach.description}
                          </div>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="text-xs text-slate-400 text-center py-4">
                      Hozircha yutuqlar yo'q. Darslar va laboratoriyalarni bajarib nishonlarga ega bo'ling!
                    </p>
                  )}
                </Card>

                {/* Recent Activity Feed */}
                <Card className="border-[rgba(255,255,255,0.06)] bg-[#111827] p-6 space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-bold text-white flex items-center gap-2">
                      <Activity className="w-4 h-4 text-[#00E5FF]" />
                      Oxirgi faolliklar
                    </h3>
                  </div>

                  {data.recent_activity.length > 0 ? (
                    <div className="space-y-3">
                      {data.recent_activity.map((act) => (
                        <div key={act.id} className="flex items-start gap-2.5 text-xs">
                          <div className="w-1.5 h-1.5 rounded-full bg-[#00E5FF] mt-1.5 shrink-0" />
                          <div>
                            <p className="text-white font-medium">{act.title}</p>
                            <p className="text-[10px] text-slate-400 font-mono">
                              {new Date(act.created_at).toLocaleTimeString("uz-UZ", {
                                hour: "2-digit",
                                minute: "2-digit",
                              })}
                            </p>
                          </div>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="text-xs text-slate-400 text-center py-4">
                      Hozircha harakatlar tarixi mavjud emas.
                    </p>
                  )}
                </Card>

                {/* Notifications Center */}
                <Card className="border-[rgba(255,255,255,0.06)] bg-[#111827] p-6 space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-bold text-white flex items-center gap-2">
                      <Bell className="w-4 h-4 text-[#8B5CF6]" />
                      Bildirishnomalar
                    </h3>
                    <span className="text-xs text-slate-400 font-mono">
                      {data.notifications.filter((n) => !n.is_read).length} yangi
                    </span>
                  </div>

                  {data.notifications.length > 0 ? (
                    <div className="space-y-3">
                      {data.notifications.map((notif) => (
                        <div
                          key={notif.id}
                          className={`p-3 rounded-xl border text-xs space-y-1 ${
                            notif.is_read
                              ? "border-slate-800 bg-slate-900/30 text-slate-400"
                              : "border-[#8B5CF640] bg-[#8B5CF610] text-slate-200"
                          }`}
                        >
                          <div className="font-semibold text-white flex items-center justify-between">
                            <span>{notif.title}</span>
                            {!notif.is_read && (
                              <span className="w-1.5 h-1.5 rounded-full bg-[#8B5CF6]" />
                            )}
                          </div>
                          <p className="text-[11px]">{notif.message}</p>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="text-xs text-slate-400 text-center py-4">
                      Hozircha yangi bildirishnomalar yo'q.
                    </p>
                  )}
                </Card>
              </div>
            </div>
          </>
        )}
      </div>
    </ProtectedRoute>
  );
}
