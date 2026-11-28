"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import {
  fetchCourseCatalog,
  publishCourseApi,
  unpublishCourseApi,
  CourseSummary,
} from "@/lib/api";
import { ProtectedRoute } from "@/components/auth/protected-route";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { LoadingSpinner } from "@/components/ui/loading";
import {
  BookOpen,
  Plus,
  Search,
  Eye,
  PlayCircle,
  Sparkles,
  CheckCircle,
  XCircle,
  Clock,
  Layers,
  Terminal,
} from "lucide-react";

export default function InstructorCoursesPage() {
  const { user, accessToken } = useAuth();
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");

  const { data, isLoading, isError, error } = useQuery<{
    items: CourseSummary[];
    total: number;
  }>({
    queryKey: ["instructor-courses", search, user?.id],
    queryFn: () =>
      fetchCourseCatalog({
        search: search.trim() || undefined,
        instructor_only: true,
        accessToken,
      }),
    enabled: !!accessToken,
  });

  const publishMutation = useMutation({
    mutationFn: (courseId: string) => publishCourseApi(courseId, accessToken!),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["instructor-courses"] });
      queryClient.invalidateQueries({ queryKey: ["courses-catalog"] });
    },
  });

  const unpublishMutation = useMutation({
    mutationFn: (courseId: string) => unpublishCourseApi(courseId, accessToken!),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["instructor-courses"] });
      queryClient.invalidateQueries({ queryKey: ["courses-catalog"] });
    },
  });

  return (
    <ProtectedRoute allowedRoles={["instructor", "admin"]}>
      <div className="max-w-7xl mx-auto space-y-8 pb-16">
        {/* Header */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800 pb-6">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <Badge variant="cyan" className="font-mono text-xs">
                Ustoz Portali
              </Badge>
              <span className="text-xs text-slate-400">Mening Kurslarim</span>
            </div>
            <h1 className="text-2xl md:text-3xl font-extrabold text-white tracking-tight">
              Mening Ta'lim Kurslarim
            </h1>
            <p className="text-xs md:text-sm text-slate-400">
              O'zingiz yaratgan o'quv dasturlari, darslar va amaliy laboratoriyalarni boshqaring.
            </p>
          </div>

          <div className="flex items-center gap-3">
            <Link href="/instructor/labs">
              <Button variant="outline" className="border-slate-800 text-slate-300 hover:text-white gap-2 h-10">
                <Terminal className="w-4 h-4 text-[#00E5FF]" /> Laboratoriyalar
              </Button>
            </Link>
            <Link href="/instructor/courses/create">
              <Button className="bg-[#00E5FF] text-black font-bold hover:bg-[#00E5FF]/90 gap-2 h-10 shadow-lg shadow-[#00E5FF20]">
                <Plus className="w-4 h-4" /> Yangi kurs qo'shish
              </Button>
            </Link>
          </div>
        </div>

        {/* Search */}
        <div className="relative w-full md:w-80">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Kurslarim ichidan qidirish..."
            className="pl-9 bg-slate-900 border-slate-800 text-xs text-white"
          />
        </div>

        {/* Content */}
        {isLoading ? (
          <div className="flex flex-col items-center justify-center py-20 gap-3">
            <LoadingSpinner size="lg" />
            <p className="text-xs text-slate-400 font-mono tracking-widest uppercase animate-pulse">
              Kurslaringiz yuklanmoqda...
            </p>
          </div>
        ) : isError ? (
          <div className="p-8 text-center rounded-2xl bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs">
            Xatolik: {(error as any)?.message || "Kurslarni yuklab bo'lmadi"}
          </div>
        ) : data?.items.length === 0 ? (
          <div className="p-16 text-center rounded-3xl bg-slate-900/40 border border-slate-800 text-slate-400 space-y-3">
            <BookOpen className="w-12 h-12 text-slate-600 mx-auto" />
            <div className="text-sm font-semibold text-slate-300">Sizda hali kurslar mavjud emas</div>
            <p className="text-xs">Yangi kurs yaratish tugmasini bosib birinchi o'quv dasturingizni kiriting.</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {data?.items.map((course) => (
              <Card
                key={course.id}
                className="border-[rgba(255,255,255,0.06)] bg-[#111827] p-5 space-y-4 hover:border-[rgba(0,229,255,0.2)] transition-all flex flex-col justify-between"
              >
                <div className="space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <Badge variant="cyan" className="text-[11px] font-mono">
                      {course.category}
                    </Badge>
                    {course.is_published ? (
                      <Badge variant="success" className="text-[11px]">
                        Chop etilgan
                      </Badge>
                    ) : (
                      <Badge variant="warning" className="text-[11px]">
                        Qoralama (Draft)
                      </Badge>
                    )}
                  </div>

                  <h3 className="text-base font-bold text-white line-clamp-1">
                    {course.title}
                  </h3>

                  <p className="text-xs text-slate-400 line-clamp-2">
                    {course.description}
                  </p>

                  <div className="flex flex-wrap items-center gap-3 text-xs text-slate-400 pt-2 border-t border-slate-800">
                    <div className="flex items-center gap-1">
                      <Layers className="w-3.5 h-3.5 text-[#00E5FF]" />
                      <span>{course.modules_count} modul</span>
                    </div>
                    <div className="flex items-center gap-1">
                      <BookOpen className="w-3.5 h-3.5 text-[#8B5CF6]" />
                      <span>{course.lessons_count} dars</span>
                    </div>
                    <div className="flex items-center gap-1">
                      <Clock className="w-3.5 h-3.5 text-emerald-400" />
                      <span>{course.estimated_hours} soat</span>
                    </div>
                  </div>
                </div>

                <div className="flex items-center justify-between gap-2 pt-3 border-t border-slate-800">
                  <div className="text-xs font-mono font-bold text-[#00E5FF]">
                    {course.price === 0 ? "Bepul" : `${course.price.toLocaleString()} UZS`}
                  </div>

                  <div className="flex items-center gap-2">
                    <Link href={`/courses/${course.slug}`} target="_blank">
                      <Button size="sm" variant="secondary" className="h-8 text-xs border-slate-700">
                        <Eye className="w-3.5 h-3.5 mr-1 text-[#00E5FF]" /> Ko'rish
                      </Button>
                    </Link>

                    <Link href={`/learn/${course.id}`}>
                      <Button size="sm" variant="secondary" className="h-8 text-xs border-slate-700">
                        <PlayCircle className="w-3.5 h-3.5 mr-1 text-[#8B5CF6]" /> LMS
                      </Button>
                    </Link>

                    {course.is_published ? (
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => unpublishMutation.mutate(course.id)}
                        disabled={unpublishMutation.isPending}
                        className="h-8 text-xs text-amber-400 border-slate-700"
                        title="Qoralamaga qaytarish"
                      >
                        <XCircle className="w-3.5 h-3.5" />
                      </Button>
                    ) : (
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => publishMutation.mutate(course.id)}
                        disabled={publishMutation.isPending}
                        className="h-8 text-xs text-emerald-400 border-slate-700"
                        title="Chop etish"
                      >
                        <CheckCircle className="w-3.5 h-3.5" />
                      </Button>
                    )}
                  </div>
                </div>
              </Card>
            ))}
          </div>
        )}
      </div>
    </ProtectedRoute>
  );
}
