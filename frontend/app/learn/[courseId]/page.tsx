"use client";

import React, { useState, useEffect, useMemo } from "react";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import {
  fetchCourseDetail,
  fetchLessonDetail,
  completeLessonApi,
  CourseDetail,
  LessonDetail,
  LessonSummary,
} from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { LoadingSpinner } from "@/components/ui/loading";
import {
  PlayCircle,
  FileText,
  Code2,
  Terminal,
  HelpCircle,
  CheckCircle2,
  Lock,
  ChevronLeft,
  ChevronRight,
  ArrowLeft,
  Download,
  Copy,
  Check,
  Menu,
  X,
  ShieldAlert,
  Sparkles,
  BookOpen,
  Eye,
} from "lucide-react";

export default function LearnWorkspacePage() {
  const params = useParams();
  const searchParams = useSearchParams();
  const router = useRouter();
  const { user, accessToken } = useAuth();
  const queryClient = useQueryClient();

  const courseId = params.courseId as string;
  const initialLessonId = searchParams.get("lesson");

  const [activeLessonId, setActiveLessonId] = useState<string | null>(initialLessonId);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [copiedCode, setCopiedCode] = useState(false);

  // 1. Fetch Course Detail
  const {
    data: course,
    isLoading: courseLoading,
    isError: courseIsError,
    error: courseError,
  } = useQuery<CourseDetail>({
    queryKey: ["course-learn-syllabus", courseId, user?.id],
    queryFn: () => fetchCourseDetail(courseId, accessToken),
    enabled: !!courseId,
  });

  // Flattened ordered list of all lessons in course
  const flattenedLessons = useMemo(() => {
    if (!course?.modules) return [];
    const list: (LessonSummary & { moduleTitle: string })[] = [];
    course.modules.forEach((mod) => {
      mod.lessons.forEach((les) => {
        list.push({ ...les, moduleTitle: mod.title });
      });
    });
    return list;
  }, [course]);

  // Set default active lesson if not set
  useEffect(() => {
    if (!activeLessonId && flattenedLessons.length > 0) {
      // Find first accessible or first lesson
      const accessibleLesson = flattenedLessons.find((l) => l.is_accessible) || flattenedLessons[0];
      if (accessibleLesson) {
        setActiveLessonId(accessibleLesson.id);
      }
    }
  }, [flattenedLessons, activeLessonId]);

  // Sync state if query param changes
  useEffect(() => {
    const queryLesson = searchParams.get("lesson");
    if (queryLesson && queryLesson !== activeLessonId) {
      setActiveLessonId(queryLesson);
    }
  }, [searchParams, activeLessonId]);

  // 2. Fetch Active Lesson Detail
  const {
    data: lesson,
    isLoading: lessonLoading,
    isError: lessonIsError,
    error: lessonError,
    refetch: refetchLesson,
  } = useQuery<LessonDetail>({
    queryKey: ["lesson-detail", courseId, activeLessonId, user?.id],
    queryFn: () => fetchLessonDetail(courseId, activeLessonId!, accessToken),
    enabled: !!courseId && !!activeLessonId,
    retry: false,
  });

  // Current lesson index in flattened list
  const currentIndex = flattenedLessons.findIndex((l) => l.id === activeLessonId);
  const prevLesson = currentIndex > 0 ? flattenedLessons[currentIndex - 1] : null;
  const nextLesson = currentIndex >= 0 && currentIndex < flattenedLessons.length - 1 ? flattenedLessons[currentIndex + 1] : null;

  // 3. Complete Lesson Mutation
  const completeMutation = useMutation({
    mutationFn: () => completeLessonApi(courseId, activeLessonId!, accessToken!),
    onSuccess: (data) => {
      // Invalidate course and student data
      queryClient.invalidateQueries({ queryKey: ["course-learn-syllabus", courseId] });
      queryClient.invalidateQueries({ queryKey: ["course-detail"] });
      queryClient.invalidateQueries({ queryKey: ["student-overview"] });

      // Automatically advance to next lesson if available and accessible
      if (nextLesson && nextLesson.is_accessible) {
        setActiveLessonId(nextLesson.id);
        router.push(`/learn/${courseId}?lesson=${nextLesson.id}`);
      }
    },
  });

  const selectLesson = (targetLesson: LessonSummary) => {
    setActiveLessonId(targetLesson.id);
    router.push(`/learn/${courseId}?lesson=${targetLesson.id}`);
  };

  const copyToClipboard = (text: string) => {
    navigator.clipboard.writeText(text);
    setCopiedCode(true);
    setTimeout(() => setCopiedCode(false), 2000);
  };

  const getLessonIcon = (type: string) => {
    switch (type) {
      case "video":
        return <PlayCircle className="w-4 h-4 text-[#00E5FF]" />;
      case "text":
        return <FileText className="w-4 h-4 text-[#8B5CF6]" />;
      case "pdf":
        return <FileText className="w-4 h-4 text-emerald-400" />;
      case "code":
        return <Code2 className="w-4 h-4 text-amber-400" />;
      case "practical":
        return <Terminal className="w-4 h-4 text-rose-400" />;
      case "quiz":
        return <HelpCircle className="w-4 h-4 text-indigo-400" />;
      default:
        return <BookOpen className="w-4 h-4 text-slate-400" />;
    }
  };

  if (courseLoading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[70vh] gap-3">
        <LoadingSpinner size="lg" />
        <p className="text-xs text-slate-400 font-mono tracking-widest uppercase animate-pulse">
          O'quv muhiti tayyorlanmoqda...
        </p>
      </div>
    );
  }

  if (courseIsError || !course) {
    return (
      <div className="max-w-md mx-auto py-16 text-center space-y-4">
        <ShieldAlert className="w-12 h-12 text-rose-400 mx-auto" />
        <h2 className="text-lg font-bold text-white">Kurs ma'lumotlarini yuklab bo'lmadi</h2>
        <p className="text-xs text-slate-400">
          {(courseError as any)?.message || "Kurs topilmadi yoki sizda unga kirish huquqi yo'q."}
        </p>
        <Link href="/courses">
          <Button variant="secondary" className="gap-2 text-xs">
            <ArrowLeft className="w-3.5 h-3.5" /> Kurslar katalogiga qaytish
          </Button>
        </Link>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-[calc(100vh-80px)] -mx-4 -my-6 overflow-hidden bg-[#0A0F1D]">
      {/* Top Header Bar */}
      <div className="h-14 bg-[#0F172A] border-b border-slate-800/80 px-4 flex items-center justify-between shrink-0 z-20">
        <div className="flex items-center gap-3 min-w-0">
          <Link
            href={`/courses/${course.slug}`}
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors shrink-0"
            title="Kurs sahifasiga qaytish"
          >
            <ArrowLeft className="w-4 h-4" />
          </Link>
          <div className="min-w-0">
            <h1 className="text-xs md:text-sm font-bold text-white truncate max-w-xs md:max-w-md">
              {course.title}
            </h1>
            <p className="text-[10px] text-slate-400 truncate">
              {flattenedLessons.find((l) => l.id === activeLessonId)?.moduleTitle || "Modul"}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          {/* Progress Indicator */}
          <div className="hidden sm:flex items-center gap-2 text-xs text-slate-300">
            <span>Progress:</span>
            <div className="w-24 bg-slate-800 rounded-full h-1.5 overflow-hidden">
              <div
                className="bg-[#00E5FF] h-full rounded-full transition-all duration-300"
                style={{ width: `${course.progress_percentage}%` }}
              />
            </div>
            <span className="font-mono text-[#00E5FF] font-semibold">
              {course.progress_percentage}%
            </span>
          </div>

          <Button
            variant="secondary"
            size="sm"
            onClick={() => setSidebarOpen(!sidebarOpen)}
            className="h-8 px-2.5 text-xs gap-1.5 border-slate-700"
          >
            <Menu className="w-3.5 h-3.5" />
            <span className="hidden md:inline">
              {sidebarOpen ? "Mundarijani yashirish" : "Mundarija"}
            </span>
          </Button>
        </div>
      </div>

      {/* Main Learning Body */}
      <div className="flex flex-1 overflow-hidden relative">
        {/* Content Area */}
        <div className="flex-1 overflow-y-auto p-4 md:p-8 flex flex-col items-center">
          <div className="w-full max-w-4xl space-y-6 pb-20">
            {lessonLoading ? (
              <div className="flex flex-col items-center justify-center min-h-[400px] gap-3">
                <LoadingSpinner size="md" />
                <p className="text-xs text-slate-400 font-mono tracking-widest uppercase animate-pulse">
                  Dars materiali yuklanmoqda...
                </p>
              </div>
            ) : lessonIsError ? (
              /* Access Denied / 403 Forbidden Error Card */
              <Card className="border-rose-500/20 bg-rose-500/5 p-8 text-center space-y-4 max-w-lg mx-auto my-12">
                <div className="w-16 h-16 rounded-2xl bg-rose-500/10 border border-rose-500/30 flex items-center justify-center text-rose-400 mx-auto">
                  <Lock className="w-8 h-8" />
                </div>
                <h3 className="text-lg font-bold text-white">Ushbu dars faqat to'liq kurs a'zolari uchun ochiq</h3>
                <p className="text-xs md:text-sm text-slate-300 leading-relaxed">
                  {(lessonError as any)?.message ||
                    "Ushbu dars bepul preview doirasidan tashqarida. Davom ettirish uchun kursga to'liq a'zo bo'ling yoki administrator bilan bog'laning."}
                </p>
                <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
                  <Link href={`/courses/${course.slug}`}>
                    <Button className="bg-[#00E5FF] text-black font-semibold text-xs hover:bg-[#00E5FF]/90">
                      Kurs sahifasiga o'tish
                    </Button>
                  </Link>
                  {prevLesson && prevLesson.is_accessible && (
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => selectLesson(prevLesson)}
                      className="text-xs"
                    >
                      Oldingi darsga qaytish
                    </Button>
                  )}
                </div>
              </Card>
            ) : lesson ? (
              <>
                {/* Lesson Header */}
                <div className="space-y-2 border-b border-slate-800/80 pb-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="cyan" className="text-xs capitalize font-mono">
                      {lesson.lesson_type} dars
                    </Badge>
                    <Badge variant="secondary" className="text-xs">
                      {lesson.duration_minutes} daqiqa
                    </Badge>
                    {lesson.is_preview && (
                      <Badge variant="success" className="text-xs">
                        Bepul preview
                      </Badge>
                    )}
                    {lesson.is_completed && (
                      <Badge variant="success" className="gap-1 text-xs">
                        <CheckCircle2 className="w-3 h-3" /> Bajarildi
                      </Badge>
                    )}
                  </div>

                  <h2 className="text-xl md:text-2xl font-extrabold text-white tracking-tight">
                    {lesson.title}
                  </h2>
                </div>

                {/* Lesson Content Renderers */}
                {/* 1. Video Lesson */}
                {lesson.lesson_type === "video" && (
                  <div className="space-y-4">
                    {lesson.video_url ? (
                      <div className="aspect-video w-full rounded-2xl overflow-hidden bg-black border border-slate-800 shadow-2xl relative">
                        <video
                          src={lesson.video_url}
                          controls
                          className="w-full h-full object-contain"
                          controlsList="nodownload"
                        >
                          Brauzeringiz ushbu videoni qo'llab-quvvatlamaydi.
                        </video>
                      </div>
                    ) : (
                      <div className="aspect-video w-full rounded-2xl bg-gradient-to-br from-slate-900 to-slate-950 border border-slate-800 flex flex-col items-center justify-center p-6 text-center gap-3">
                        <PlayCircle className="w-14 h-14 text-[#00E5FF]/60 animate-pulse" />
                        <div className="text-sm font-bold text-white">Video darslik</div>
                        <p className="text-xs text-slate-400 max-w-sm">
                          Ushbu darsning amaliy video darsligi va ko'rgazmali tushuntirishlari tayyorlanmoqda.
                        </p>
                      </div>
                    )}
                  </div>
                )}

                {/* 2. Text / Markdown Lesson */}
                {lesson.content_markdown && (
                  <Card className="border-slate-800 bg-[#0F172A]/80 p-6 md:p-8">
                    <div className="prose prose-invert max-w-none text-slate-200 text-sm md:text-base leading-relaxed space-y-4 whitespace-pre-wrap">
                      {lesson.content_markdown}
                    </div>
                  </Card>
                )}

                {/* 3. Code Example Lesson */}
                {lesson.lesson_type === "code" && (
                  <div className="space-y-3">
                    <div className="flex items-center justify-between px-1 text-xs text-slate-400">
                      <span className="font-mono">Kod misoli / Sintaksis:</span>
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => copyToClipboard(lesson.content_markdown || "")}
                        className="h-7 text-[11px] gap-1 border-slate-700"
                      >
                        {copiedCode ? (
                          <>
                            <Check className="w-3 h-3 text-emerald-400" /> Nusxalandi
                          </>
                        ) : (
                          <>
                            <Copy className="w-3 h-3" /> Nusxa olish
                          </>
                        )}
                      </Button>
                    </div>

                    <div className="rounded-2xl bg-[#070B14] border border-cyan-500/20 p-5 font-mono text-xs md:text-sm text-cyan-300 overflow-x-auto shadow-inner">
                      <pre>{lesson.content_markdown || "# Ushbu dars uchun kod namunasi kiritilmagan."}</pre>
                    </div>
                  </div>
                )}

                {/* 4. Practical Cybersecurity Task */}
                {lesson.lesson_type === "practical" && (
                  <Card className="border-[rgba(0,229,255,0.2)] bg-gradient-to-br from-[#0F172A] to-[#131F37] p-6 space-y-5">
                    <div className="flex items-center gap-3">
                      <div className="w-10 h-10 rounded-xl bg-rose-500/10 border border-rose-500/20 flex items-center justify-center text-rose-400">
                        <Terminal className="w-5 h-5" />
                      </div>
                      <div>
                        <h4 className="text-sm md:text-base font-bold text-white">
                          Amaliy Kiberxavfsizlik Topshirig'i
                        </h4>
                        <p className="text-xs text-slate-400">
                          Berilgan topshiriqni tahlil qiling va ko'rsatmalarga asosan bajaring.
                        </p>
                      </div>
                    </div>

                    <div className="text-xs md:text-sm text-slate-200 leading-relaxed bg-slate-900/60 p-4 rounded-xl border border-slate-800 whitespace-pre-wrap font-mono">
                      {lesson.content_markdown || "Amaliy mashg'ulot bo'yicha ko'rsatmalar."}
                    </div>

                    <div className="p-3 rounded-xl bg-[#00E5FF0A] border border-[rgba(0,229,255,0.2)] flex items-start gap-3 text-xs text-[#00E5FF]">
                      <Sparkles className="w-4 h-4 shrink-0 mt-0.5" />
                      <div>
                        <strong>Eslatma:</strong> Interaktiv virtual mashina va konteyner laboratoriyasi alohida Lab Engine bosqichida ishga tushiriladi.
                      </div>
                    </div>
                  </Card>
                )}

                {/* 5. PDF / Attachment Lesson */}
                {lesson.file_attachment_url && (
                  <div className="p-4 rounded-2xl bg-[#0F172A] border border-slate-800 flex items-center justify-between gap-4">
                    <div className="flex items-center gap-3">
                      <div className="w-10 h-10 rounded-xl bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center text-emerald-400">
                        <FileText className="w-5 h-5" />
                      </div>
                      <div>
                        <div className="text-xs md:text-sm font-semibold text-white">
                          Biriktirilgan o'quv materiali
                        </div>
                        <div className="text-[11px] text-slate-400">
                          Qo'llanma, cheat sheet yoki hujjat
                        </div>
                      </div>
                    </div>

                    <a
                      href={lesson.file_attachment_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      download
                    >
                      <Button
                        size="sm"
                        variant="secondary"
                        className="h-8 text-xs gap-1.5 border-slate-700 hover:border-emerald-500"
                      >
                        <Download className="w-3.5 h-3.5 text-emerald-400" /> Yuklab olish
                      </Button>
                    </a>
                  </div>
                )}

                {/* Bottom Action Bar */}
                <div className="pt-6 border-t border-slate-800/80 flex flex-col sm:flex-row items-center justify-between gap-4">
                  <Button
                    variant="secondary"
                    onClick={() => prevLesson && selectLesson(prevLesson)}
                    disabled={!prevLesson}
                    className="w-full sm:w-auto text-xs gap-1 border-slate-700"
                  >
                    <ChevronLeft className="w-4 h-4" /> Oldingi dars
                  </Button>

                  {user && (
                    <Button
                      onClick={() => completeMutation.mutate()}
                      disabled={completeMutation.isPending || lesson.is_completed}
                      className={`w-full sm:w-auto text-xs gap-1.5 font-bold ${
                        lesson.is_completed
                          ? "bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 hover:bg-emerald-500/30"
                          : "bg-gradient-to-r from-[#00E5FF] to-[#8B5CF6] text-black hover:opacity-90"
                      }`}
                    >
                      {completeMutation.isPending ? (
                        <LoadingSpinner size="sm" />
                      ) : lesson.is_completed ? (
                        <>
                          <CheckCircle2 className="w-4 h-4" /> Bajarildi
                        </>
                      ) : (
                        <>
                          <CheckCircle2 className="w-4 h-4" /> Darsni yakunlash
                        </>
                      )}
                    </Button>
                  )}

                  <Button
                    variant="secondary"
                    onClick={() => nextLesson && selectLesson(nextLesson)}
                    disabled={!nextLesson}
                    className="w-full sm:w-auto text-xs gap-1 border-slate-700"
                  >
                    Keyingi dars <ChevronRight className="w-4 h-4" />
                  </Button>
                </div>
              </>
            ) : null}
          </div>
        </div>

        {/* Right Curriculum Sidebar */}
        {sidebarOpen && (
          <div className="w-80 md:w-96 bg-[#0F172A] border-l border-slate-800 flex flex-col shrink-0 z-10 overflow-hidden">
            <div className="p-4 border-b border-slate-800 flex items-center justify-between">
              <div>
                <h3 className="text-xs font-bold text-white uppercase tracking-wider">
                  Mundarija (Darslar)
                </h3>
                <p className="text-[10px] text-slate-400">
                  {flattenedLessons.length} ta darsdan {course.modules.reduce((acc, m) => acc + m.lessons.filter(l => l.is_completed).length, 0)} tasi bajarildi
                </p>
              </div>
              <button
                onClick={() => setSidebarOpen(false)}
                className="text-slate-400 hover:text-white md:hidden"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto divide-y divide-slate-800/80">
              {course.modules.map((mod, mIdx) => (
                <div key={mod.id} className="py-2">
                  <div className="px-4 py-2 text-[11px] font-bold text-slate-400 uppercase tracking-wider bg-slate-900/40">
                    Modul {mIdx + 1}: {mod.title}
                  </div>

                  <div className="divide-y divide-slate-800/40">
                    {mod.lessons.map((les) => {
                      const isActive = les.id === activeLessonId;
                      return (
                        <div
                          key={les.id}
                          onClick={() => les.is_accessible && selectLesson(les)}
                          className={`px-4 py-3 flex items-center justify-between gap-3 text-xs transition-colors cursor-pointer ${
                            isActive
                              ? "bg-[#00E5FF10] border-l-2 border-[#00E5FF] text-white"
                              : les.is_accessible
                              ? "hover:bg-slate-800/50 text-slate-300"
                              : "text-slate-500 cursor-not-allowed opacity-60"
                          }`}
                        >
                          <div className="flex items-center gap-2.5 min-w-0">
                            <div className="shrink-0">{getLessonIcon(les.lesson_type)}</div>
                            <span className="truncate font-medium">{les.title}</span>
                          </div>

                          <div className="flex items-center gap-1.5 shrink-0">
                            {les.is_completed ? (
                              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                            ) : les.is_accessible ? (
                              les.is_preview ? (
                                <span className="text-[10px] px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-400 font-mono">
                                  Preview
                                </span>
                              ) : null
                            ) : (
                              <Lock className="w-3.5 h-3.5 text-slate-600" />
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
