"use client";

import React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import {
  fetchStudentDashboard,
  fetchAdminDashboard,
  fetchCourseCatalog,
  fetchRoadmaps,
  fetchLabs,
  fetchManagedLabs,
  fetchAdvancedLabs,
  listSubscriptionPlansApi,
} from "@/lib/api";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { LoadingSpinner } from "@/components/ui/loading";
import { HeroCyberArtwork } from "@/components/visuals/hero-cyber-artwork";
import { CourseCover } from "@/components/visuals/course-cover";
import { LabVisual } from "@/components/visuals/lab-visual";
import {
  BookOpen,
  Terminal,
  Award,
  PlayCircle,
  Clock,
  Calendar,
  Map,
  ArrowRight,
  Flame,
  Shield,
  Sparkles,
  CheckCircle2,
  Users,
  DollarSign,
} from "lucide-react";

export default function HomePage() {
  const { user, accessToken, isLoading: authLoading } = useAuth();

  if (authLoading) {
    return (
      <div className="flex h-[60vh] items-center justify-center">
        <LoadingSpinner size="lg" />
      </div>
    );
  }

  if (user && accessToken) {
    if (user.role === "admin") {
      return <AdminHomeOverview accessToken={accessToken} fullName={user.full_name} />;
    }
    if (user.role === "instructor") {
      return <InstructorHomeOverview accessToken={accessToken} fullName={user.full_name} />;
    }
    return <StudentHomeOverview accessToken={accessToken} />;
  }

  return <PublicAcademyLanding />;
}

function StudentHomeOverview({ accessToken }: { accessToken: string }) {
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["home-student-dashboard"],
    queryFn: () => fetchStudentDashboard(accessToken),
  });

  const { data: recommendedLabs = [] } = useQuery({
    queryKey: ["home-recommended-labs"],
    queryFn: () => fetchLabs({}),
  });

  const { data: recommendedAdvLabs = [] } = useQuery({
    queryKey: ["home-recommended-adv-labs"],
    queryFn: () => fetchAdvancedLabs({}),
  });

  if (isLoading) {
    return (
      <div className="flex h-[60vh] items-center justify-center">
        <LoadingSpinner size="lg" />
      </div>
    );
  }

  if (isError || !data) {
    return (
      <Card className="max-w-xl mx-auto p-6 text-center bg-[#111827] border-[#EF444440]">
        <p className="text-white font-semibold mb-2">O&apos;quv ma&apos;lumotlarini yuklab bo&apos;lmadi</p>
        <Button variant="cyan" size="sm" onClick={() => refetch()}>
          Qayta urinish
        </Button>
      </Card>
    );
  }

  return (
    <div className="max-w-7xl mx-auto space-y-8 pb-12">
      {/* 1. Shaxsiy salomlashuv + 2. O'qishni davom ettirish */}
      <div className="rounded-3xl bg-gradient-to-r from-[#0F172A] via-[#131F38] to-[#1A1635] border border-[rgba(0,229,255,0.16)] p-6 md:p-8 flex flex-col lg:flex-row lg:items-center justify-between gap-6">
        <div className="space-y-3 max-w-2xl">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="cyan">{data.overview.level}</Badge>
            {data.overview.streak_days > 0 && (
              <Badge variant="warning">
                <Flame className="w-3.5 h-3.5 mr-1" />
                {data.overview.streak_days} kunlik streak
              </Badge>
            )}
          </div>
          <h1 className="text-2xl md:text-3xl font-extrabold text-white tracking-tight">
            Assalomu alaykum, <span className="text-[#00E5FF]">{data.full_name}</span>
          </h1>
          <p className="text-sm text-slate-300 leading-relaxed">
            {data.continue_learning
              ? `Oxirgi darsingiz: "${data.continue_learning.lesson_title}" (${data.continue_learning.course_title})`
              : "Bugungi kiberxavfsizlik mashg'ulotingizni boshlang yoki amaliy laboratoriyalarni sinab ko'ring."}
          </p>
        </div>

        <div className="flex flex-wrap gap-3">
          {data.continue_learning ? (
            <Link href={`/courses/${data.continue_learning.course_slug}/lessons/${data.continue_learning.lesson_slug}`}>
              <Button variant="cyan" size="lg">
                <PlayCircle className="w-5 h-5 mr-2" />
                O&apos;qishni davom ettirish
              </Button>
            </Link>
          ) : (
            <Link href="/courses">
              <Button variant="cyan" size="lg">
                <BookOpen className="w-5 h-5 mr-2" />
                Kurslarni ko&apos;rish
              </Button>
            </Link>
          )}
          <Link href="/student">
            <Button variant="secondary" size="lg">
              To&apos;liq kabinet
            </Button>
          </Link>
        </div>
      </div>

      {/* 4. O'quv progressi (Visual Progress Ring + Metrics) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card className="bg-[#111827]">
          <CardContent className="p-5 flex items-center gap-4">
            <svg className="w-14 h-14 -rotate-90 shrink-0" viewBox="0 0 56 56">
              <circle cx="28" cy="28" r="22" stroke="#1E293B" strokeWidth="6" fill="none" />
              <circle
                cx="28"
                cy="28"
                r="22"
                stroke="#00E5FF"
                strokeWidth="6"
                fill="none"
                strokeLinecap="round"
                strokeDasharray={138.2}
                strokeDashoffset={138.2 - (138.2 * data.overview.overall_progress_percentage) / 100}
              />
            </svg>
            <div>
              <p className="text-xs text-slate-400">Umumiy progress</p>
              <p className="text-xl font-bold text-white">{data.overview.overall_progress_percentage}%</p>
              <p className="text-[11px] text-slate-400">{data.overview.xp} / {data.overview.next_level_xp} XP</p>
            </div>
          </CardContent>
        </Card>

        <Card className="bg-[#111827]">
          <CardContent className="p-5 flex items-center justify-between">
            <div>
              <p className="text-xs text-slate-400">Yozilgan kurslar</p>
              <p className="text-2xl font-bold text-white mt-1">{data.overview.enrolled_courses_count}</p>
            </div>
            <BookOpen className="w-7 h-7 text-[#00E5FF]" />
          </CardContent>
        </Card>

        <Card className="bg-[#111827]">
          <CardContent className="p-5 flex items-center justify-between">
            <div>
              <p className="text-xs text-slate-400">Yakunlangan darslar</p>
              <p className="text-2xl font-bold text-white mt-1">{data.overview.completed_lessons_count}</p>
            </div>
            <CheckCircle2 className="w-7 h-7 text-[#22C55E]" />
          </CardContent>
        </Card>

        <Card className="bg-[#111827]">
          <CardContent className="p-5 flex items-center justify-between">
            <div>
              <p className="text-xs text-slate-400">Sertifikatlar va yutuqlar</p>
              <p className="text-2xl font-bold text-white mt-1">
                {data.overview.certificates_count + data.achievements.length}
              </p>
            </div>
            <Award className="w-7 h-7 text-[#8B5CF6]" />
          </CardContent>
        </Card>
      </div>

      {/* 3. Mening kurslarim & 5. Roadmap va keyingi o'quv bosqichi */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="lg:col-span-2 bg-[#111827]">
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle className="text-base text-white">Mening kurslarim</CardTitle>
            <Link href="/courses" className="text-xs text-[#00E5FF] hover:underline flex items-center gap-1">
              Katalog <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </CardHeader>
          <CardContent className="space-y-3">
            {data.courses.length === 0 ? (
              <div className="p-6 rounded-xl bg-[#0B1220] border border-slate-800 text-center space-y-3">
                <p className="text-sm text-slate-400">Siz hali birorta kursga yozilmagansiz.</p>
                <Link href="/courses">
                  <Button variant="cyan" size="sm">Kurs tanlash</Button>
                </Link>
              </div>
            ) : (
              data.courses.map((course) => (
                <Link
                  key={course.id}
                  href={`/courses/${course.slug}`}
                  className="group flex flex-col sm:flex-row items-stretch sm:items-center gap-4 p-3 rounded-xl bg-[#0B1220] border border-slate-800 hover:border-[#00E5FF44] transition-colors"
                >
                  <div className="w-full sm:w-36 shrink-0 rounded-lg overflow-hidden border border-slate-800">
                    <CourseCover coverUrl={course.cover_image_url} title={course.title} category={course.category} />
                  </div>
                  <div className="flex-1 min-w-0 space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <h3 className="text-sm font-semibold text-white truncate">{course.title}</h3>
                      <span className="text-xs font-mono text-[#00E5FF]">{course.progress_percentage}%</span>
                    </div>
                    <div className="w-full h-1.5 rounded-full bg-slate-800 overflow-hidden">
                      <div
                        className="h-full bg-[#00E5FF] rounded-full"
                        style={{ width: `${course.progress_percentage}%` }}
                      />
                    </div>
                    <p className="text-xs text-slate-400">
                      {course.completed_lessons} / {course.total_lessons} dars yakunlandi • {course.difficulty}
                    </p>
                  </div>
                </Link>
              ))
            )}
          </CardContent>
        </Card>

        <Card className="bg-[#111827]">
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle className="text-base text-white flex items-center gap-2">
              <Map className="w-4 h-4 text-[#8B5CF6]" />
              Roadmap va keyingi bosqich
            </CardTitle>
            <Link href="/student/roadmaps" className="text-xs text-[#00E5FF] hover:underline">
              Barchasi
            </Link>
          </CardHeader>
          <CardContent className="space-y-3">
            {data.roadmaps.length === 0 ? (
              <div className="p-5 rounded-xl bg-[#0B1220] border border-slate-800 text-center space-y-3">
                <p className="text-xs text-slate-400">Yo&apos;nalish bo&apos;yicha roadmap tanlanmagan.</p>
                <Link href="/roadmaps">
                  <Button variant="violet" size="sm">Roadmap tanlash</Button>
                </Link>
              </div>
            ) : (
              data.roadmaps.map((rm) => (
                <Link
                  key={rm.id}
                  href={`/student/roadmaps/${rm.id}`}
                  className="block p-3.5 rounded-xl bg-[#0B1220] border border-slate-800 hover:border-[#8B5CF655] space-y-2"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-semibold text-white">{rm.title}</span>
                    <span className="text-xs text-[#8B5CF6] font-mono">{rm.progress_percentage}%</span>
                  </div>
                  {rm.current_stage && (
                    <p className="text-xs text-slate-400">Keyingi bosqich: {rm.current_stage}</p>
                  )}
                </Link>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      {/* 6. Tavsiya etilgan laboratoriyalar & 7. Yaqinlashayotgan topshiriqlar */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="bg-[#111827]">
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle className="text-base text-white flex items-center gap-2">
              <Terminal className="w-4 h-4 text-[#00E5FF]" />
              Tavsiya etilgan laboratoriyalar
            </CardTitle>
            <Link href="/labs" className="text-xs text-[#00E5FF] hover:underline">
              Barcha lablar
            </Link>
          </CardHeader>
          <CardContent className="space-y-3">
            {recommendedLabs.length === 0 && recommendedAdvLabs.length === 0 ? (
              <p className="text-sm text-slate-400">Hozircha chop etilgan laboratoriyalar yo&apos;q.</p>
            ) : (
              <>
                {recommendedLabs.slice(0, 2).map((lab) => (
                  <Link
                    key={lab.id}
                    href={`/labs`}
                    className="group flex items-center gap-3 p-2.5 rounded-xl bg-[#0B1220] border border-slate-800 hover:border-[#00E5FF44]"
                  >
                    <div className="w-24 shrink-0 rounded-lg overflow-hidden border border-slate-800">
                      <LabVisual labType={lab.lab_type} title={lab.title} />
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium text-white truncate">{lab.title}</p>
                      <p className="text-xs text-slate-400">{lab.lab_type} • {lab.difficulty}</p>
                    </div>
                    <Badge variant="cyan">Lab</Badge>
                  </Link>
                ))}
                {recommendedAdvLabs.slice(0, 2).map((alab) => (
                  <Link
                    key={alab.id}
                    href={`/advanced-labs/${alab.slug}`}
                    className="group flex items-center gap-3 p-2.5 rounded-xl bg-[#0B1220] border border-slate-800 hover:border-[#8B5CF655]"
                  >
                    <div className="w-24 shrink-0 rounded-lg overflow-hidden border border-slate-800">
                      <LabVisual labType={alab.environment_type} category={alab.category} title={alab.title} />
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium text-white truncate">{alab.title}</p>
                      <p className="text-xs text-slate-400">{alab.category} • {alab.estimated_minutes} daq</p>
                    </div>
                    <Badge variant="violet">Advanced</Badge>
                  </Link>
                ))}
              </>
            )}
          </CardContent>
        </Card>

        <Card className="bg-[#111827]">
          <CardHeader>
            <CardTitle className="text-base text-white flex items-center gap-2">
              <Calendar className="w-4 h-4 text-[#F59E0B]" />
              Yaqinlashayotgan topshiriqlar va darslar
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {data.upcoming_classes.length === 0 ? (
              <p className="text-sm text-slate-400">Yaqin kunlarda rejalashtirilgan jonli mashg&apos;ulotlar yo&apos;q.</p>
            ) : (
              data.upcoming_classes.map((cls) => (
                <div key={cls.id} className="p-3 rounded-xl bg-[#0B1220] border border-slate-800 flex items-center justify-between">
                  <div>
                    <p className="text-sm font-medium text-white">{cls.title}</p>
                    <p className="text-xs text-slate-400">
                      {cls.instructor_name} • {new Date(cls.scheduled_at).toLocaleString()}
                    </p>
                  </div>
                  <Badge variant={cls.is_live ? "success" : "neutral"}>
                    {cls.is_live ? "Live" : `${cls.duration_minutes} daq`}
                  </Badge>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      {/* 8. Oxirgi faoliyat & 9. Sertifikatlar va yutuqlar */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="bg-[#111827]">
          <CardHeader>
            <CardTitle className="text-base text-white flex items-center gap-2">
              <Clock className="w-4 h-4 text-slate-400" />
              Oxirgi faoliyat
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {data.recent_activity.length === 0 ? (
              <p className="text-sm text-slate-400">Hozircha faoliyat qayd etilmagan.</p>
            ) : (
              data.recent_activity.slice(0, 5).map((act) => (
                <div key={act.id} className="p-3 rounded-xl bg-[#0B1220] border border-slate-800">
                  <p className="text-sm font-medium text-white">{act.title}</p>
                  {act.description && <p className="text-xs text-slate-400 mt-0.5">{act.description}</p>}
                  <p className="text-[11px] text-slate-500 mt-1">{new Date(act.created_at).toLocaleString()}</p>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card className="bg-[#111827]">
          <CardHeader>
            <CardTitle className="text-base text-white flex items-center gap-2">
              <Award className="w-4 h-4 text-[#22C55E]" />
              Sertifikatlar va yutuqlar
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="p-3 rounded-xl bg-[#0B1220] border border-slate-800 flex items-center justify-between">
              <span className="text-sm text-slate-300">Olingan sertifikatlar</span>
              <Badge variant="success">{data.overview.certificates_count} ta</Badge>
            </div>
            {data.achievements.length === 0 ? (
              <p className="text-sm text-slate-400">
                Kurs va laboratoriyalarni yakunlab ilk yutuq nishonini qo&apos;lga kiriting.
              </p>
            ) : (
              data.achievements.map((ach) => (
                <div key={ach.id} className="p-3 rounded-xl bg-[#0B1220] border border-slate-800">
                  <p className="text-sm font-semibold text-white">{ach.title}</p>
                  <p className="text-xs text-slate-400">{ach.description}</p>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

function InstructorHomeOverview({ accessToken, fullName }: { accessToken: string; fullName: string }) {
  const { data: coursesData } = useQuery({
    queryKey: ["home-inst-courses"],
    queryFn: () => fetchCourseCatalog({ instructor_only: true, limit: 10, accessToken }),
  });
  const { data: labs = [] } = useQuery({
    queryKey: ["home-inst-labs"],
    queryFn: () => fetchManagedLabs({}, accessToken),
  });

  const courses = coursesData?.items || [];

  return (
    <div className="max-w-6xl mx-auto space-y-6 pb-12">
      <div className="rounded-3xl bg-gradient-to-r from-[#111827] via-[#162238] to-[#1A1635] border border-slate-800 p-6 md:p-8 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <Badge variant="violet" className="mb-2">O&apos;qituvchi kabineti</Badge>
          <h1 className="text-2xl md:text-3xl font-extrabold text-white">Assalomu alaykum, {fullName}</h1>
          <p className="text-sm text-slate-300 mt-1">
            Kurslaringiz ({courses.length}) va laboratoriyalaringiz ({labs.length}) bilan ishlash uchun o&apos;qituvchi paneliga o&apos;ting.
          </p>
        </div>
        <Link href="/instructor">
          <Button variant="cyan" size="lg">
            O&apos;qituvchi panelini ochish
            <ArrowRight className="w-4 h-4 ml-2" />
          </Button>
        </Link>
      </div>
    </div>
  );
}

function AdminHomeOverview({ accessToken, fullName }: { accessToken: string; fullName: string }) {
  const { data } = useQuery({
    queryKey: ["home-admin-overview"],
    queryFn: () => fetchAdminDashboard(accessToken),
  });

  return (
    <div className="max-w-7xl mx-auto space-y-6 pb-12">
      <div className="rounded-3xl bg-gradient-to-r from-[#111827] via-[#182238] to-[#1F1533] border border-slate-800 p-6 md:p-8 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <Badge variant="destructive" className="mb-2">Administrator</Badge>
          <h1 className="text-2xl md:text-3xl font-extrabold text-white">Xush kelibsiz, {fullName}</h1>
          <p className="text-sm text-slate-300 mt-1">
            Platforma boshqaruvi, foydalanuvchilar, obunalar va infratuzilma holatini boshqaring.
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <Link href="/admin">
            <Button variant="cyan">Admin Studio</Button>
          </Link>
          <Link href="/admin/monetization">
            <Button variant="secondary">
              <DollarSign className="w-4 h-4 mr-1.5" />
              Monetizatsiya
            </Button>
          </Link>
        </div>
      </div>

      {data && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <Card className="bg-[#111827]">
            <CardContent className="p-5 flex items-center justify-between">
              <div>
                <p className="text-xs text-slate-400">Jami o&apos;quvchilar</p>
                <p className="text-2xl font-bold text-white mt-1">{data.metrics.total_students}</p>
              </div>
              <Users className="w-7 h-7 text-[#00E5FF]" />
            </CardContent>
          </Card>
          <Card className="bg-[#111827]">
            <CardContent className="p-5 flex items-center justify-between">
              <div>
                <p className="text-xs text-slate-400">Kurslar</p>
                <p className="text-2xl font-bold text-white mt-1">{data.metrics.total_courses}</p>
              </div>
              <BookOpen className="w-7 h-7 text-[#8B5CF6]" />
            </CardContent>
          </Card>
          <Card className="bg-[#111827]">
            <CardContent className="p-5 flex items-center justify-between">
              <div>
                <p className="text-xs text-slate-400">Faol o&apos;quvchilar</p>
                <p className="text-2xl font-bold text-white mt-1">{data.metrics.active_students}</p>
              </div>
              <Sparkles className="w-7 h-7 text-[#22C55E]" />
            </CardContent>
          </Card>
          <Card className="bg-[#111827]">
            <CardContent className="p-5 flex items-center justify-between">
              <div>
                <p className="text-xs text-slate-400">Jami darslar</p>
                <p className="text-2xl font-bold text-white mt-1">{data.metrics.total_lessons}</p>
              </div>
              <Terminal className="w-7 h-7 text-[#F59E0B]" />
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}

function PublicAcademyLanding() {
  const { data: coursesData } = useQuery({
    queryKey: ["public-home-courses"],
    queryFn: () => fetchCourseCatalog({ is_published: true, limit: 6 }),
  });
  const { data: roadmapsData } = useQuery({
    queryKey: ["public-home-roadmaps"],
    queryFn: () => fetchRoadmaps({ is_published: true, limit: 3 }),
  });
  const { data: plans = [] } = useQuery({
    queryKey: ["public-home-plans"],
    queryFn: listSubscriptionPlansApi,
  });

  const courses = coursesData?.items || [];
  const roadmaps = roadmapsData?.items || [];

  return (
    <div className="max-w-7xl mx-auto space-y-12 pb-16">
      {/* Hero */}
      <div className="rounded-3xl bg-gradient-to-br from-[#0F172A] via-[#131E36] to-[#1D163A] border border-[rgba(255,255,255,0.08)] p-6 sm:p-8 md:p-12">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
          <div className="lg:col-span-7 space-y-5">
            <Badge variant="cyan">Amaliy Kiberxavfsizlik Akademiyasi</Badge>
            <h1 className="text-3xl sm:text-5xl font-extrabold text-white tracking-tight leading-tight">
              Haqiqiy hujum va himoya ko&apos;nikmalarini{" "}
              <span className="text-[#00E5FF]">amaliy muhitda</span> o&apos;rganing
            </h1>
            <p className="text-slate-300 text-base leading-relaxed">
              Personal Cyber Academy — tuzilgan o&apos;quv kurslari, bosqichma-bosqich roadmaplar va izolyatsiyalangan laboratoriya muhitlari orqali kiberxavfsizlik mutaxassislarini tayyorlovchi ta&apos;lim platformasi.
            </p>
            <div className="flex flex-wrap gap-3 pt-2">
              <Link href="/register">
                <Button variant="cyan" size="lg">
                  Bepul boshlash
                  <ArrowRight className="w-4 h-4 ml-2" />
                </Button>
              </Link>
              <Link href="/courses">
                <Button variant="secondary" size="lg">
                  <BookOpen className="w-4 h-4 mr-2" />
                  Kurslarni ko&apos;rish
                </Button>
              </Link>
              <Link href="/pricing">
                <Button variant="outline" size="lg">
                  Tariflar
                </Button>
              </Link>
            </div>
          </div>

          <div className="lg:col-span-5">
            <HeroCyberArtwork />
          </div>
        </div>
      </div>

      {/* Published Courses */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-xl font-bold text-white flex items-center gap-2">
            <BookOpen className="w-5 h-5 text-[#00E5FF]" />
            O&apos;quv kurslari
          </h2>
          <Link href="/courses" className="text-sm text-[#00E5FF] hover:underline flex items-center gap-1">
            Barcha kurslar <ArrowRight className="w-4 h-4" />
          </Link>
        </div>

        {courses.length === 0 ? (
          <Card className="bg-[#111827] p-6 text-sm text-slate-400">
            Hozircha chop etilgan kurslar mavjud emas.
          </Card>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {courses.map((course) => (
              <Link key={course.id} href={`/courses/${course.slug}`} className="group block">
                <Card className="bg-[#111827] hover:border-[#00E5FF55] transition-colors h-full overflow-hidden">
                  <CourseCover coverUrl={course.cover_image_url} title={course.title} category={course.category} />
                  <CardHeader className="pb-2">
                    <div className="flex items-center justify-between gap-2 mb-1.5">
                      <Badge variant="neutral">{course.category}</Badge>
                      <Badge variant={course.access_type === "free" ? "success" : "violet"}>
                        {course.access_type}
                      </Badge>
                    </div>
                    <CardTitle className="text-base text-white group-hover:text-[#00E5FF] transition-colors">
                      {course.title}
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <p className="text-xs text-slate-400 line-clamp-2">{course.description}</p>
                  </CardContent>
                </Card>
              </Link>
            ))}
          </div>
        )}
      </section>

      {/* Roadmaps & Plans */}
      <section className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="bg-[#111827]">
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle className="text-lg text-white flex items-center gap-2">
              <Map className="w-5 h-5 text-[#8B5CF6]" />
              O&apos;quv Roadmaplar
            </CardTitle>
            <Link href="/roadmaps" className="text-xs text-[#00E5FF] hover:underline">Barchasi</Link>
          </CardHeader>
          <CardContent className="space-y-3">
            {roadmaps.length === 0 ? (
              <p className="text-sm text-slate-400">Roadmaplar tez orada qo&apos;shiladi.</p>
            ) : (
              roadmaps.map((rm) => (
                <Link
                  key={rm.id}
                  href={`/roadmaps/${rm.slug}`}
                  className="block p-3.5 rounded-xl bg-[#0B1220] border border-slate-800 hover:border-[#8B5CF655]"
                >
                  <p className="text-sm font-semibold text-white">{rm.title}</p>
                  <p className="text-xs text-slate-400 mt-1 line-clamp-2">{rm.description}</p>
                </Link>
              ))
            )}
          </CardContent>
        </Card>

        <Card className="bg-[#111827]">
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle className="text-lg text-white flex items-center gap-2">
              <Shield className="w-5 h-5 text-[#22C55E]" />
              Obuna tariflari
            </CardTitle>
            <Link href="/pricing" className="text-xs text-[#00E5FF] hover:underline">Batafsil</Link>
          </CardHeader>
          <CardContent className="space-y-3">
            {plans.map((p) => (
              <Link
                key={p.id}
                href="/pricing"
                className="flex items-center justify-between p-3.5 rounded-xl bg-[#0B1220] border border-slate-800 hover:border-[#00E5FF44]"
              >
                <div>
                  <p className="text-sm font-semibold text-white">{p.name}</p>
                  <p className="text-xs text-slate-400">Max faol lab: {p.max_active_labs}</p>
                </div>
                <span className="text-sm font-bold text-[#00E5FF]">
                  {Number(p.price_monthly) <= 0
                    ? "Bepul"
                    : `${Number(p.price_monthly).toLocaleString("en-US")} ${p.currency}/oy`}
                </span>
              </Link>
            ))}
          </CardContent>
        </Card>
      </section>
    </div>
  );
}
