"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import {
  fetchCourseCatalog,
  publishCourseApi,
  unpublishCourseApi,
  archiveCourseApi,
  deleteCourseApi,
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
  Edit,
  Trash2,
  Archive,
  CheckCircle,
  XCircle,
  Layers,
  Sparkles,
  PlayCircle,
  AlertTriangle,
  ArrowRight,
} from "lucide-react";

export default function AdminCoursesPage() {
  const { accessToken } = useAuth();
  const queryClient = useQueryClient();

  const [search, setSearch] = useState("");
  const [filterTab, setFilterTab] = useState<"all" | "published" | "draft" | "archived">("all");
  const [actionError, setActionError] = useState<string | null>(null);

  // Determine query parameters based on active filter tab
  const queryParams = {
    search: search.trim() || undefined,
    is_published:
      filterTab === "published" ? true : filterTab === "draft" ? false : undefined,
    is_archived:
      filterTab === "archived" ? true : filterTab === "all" ? null : false,
    accessToken,
  };

  const { data, isLoading, isError, error, refetch } = useQuery<{
    items: CourseSummary[];
    total: number;
  }>({
    queryKey: ["admin-courses", filterTab, search, accessToken],
    queryFn: () => fetchCourseCatalog(queryParams),
    enabled: !!accessToken,
  });

  const publishMutation = useMutation({
    mutationFn: (courseId: string) => publishCourseApi(courseId, accessToken!),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-courses"] });
      queryClient.invalidateQueries({ queryKey: ["courses-catalog"] });
    },
    onError: (err: any) => setActionError(err.message),
  });

  const unpublishMutation = useMutation({
    mutationFn: (courseId: string) => unpublishCourseApi(courseId, accessToken!),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-courses"] });
      queryClient.invalidateQueries({ queryKey: ["courses-catalog"] });
    },
    onError: (err: any) => setActionError(err.message),
  });

  const archiveMutation = useMutation({
    mutationFn: (courseId: string) => archiveCourseApi(courseId, accessToken!),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-courses"] });
      queryClient.invalidateQueries({ queryKey: ["courses-catalog"] });
    },
    onError: (err: any) => setActionError(err.message),
  });

  const deleteMutation = useMutation({
    mutationFn: (courseId: string) => deleteCourseApi(courseId, accessToken!),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-courses"] });
      queryClient.invalidateQueries({ queryKey: ["courses-catalog"] });
    },
    onError: (err: any) => setActionError(err.message),
  });

  const handleDelete = (courseId: string, title: string) => {
    if (confirm(`Haqiqatan ham "${title}" kursini o'chirmoqchimisiz?`)) {
      deleteMutation.mutate(courseId);
    }
  };

  return (
    <ProtectedRoute allowedRoles={["admin"]}>
      <div className="max-w-7xl mx-auto space-y-8 pb-16">
        {/* Header */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800 pb-6">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <Badge variant="cyan" className="font-mono text-xs">
                Admin Portal
              </Badge>
              <span className="text-xs text-slate-400">Tizim boshqaruvi</span>
            </div>
            <h1 className="text-2xl md:text-3xl font-extrabold text-white tracking-tight">
              Kurslar Boshqaruvi
            </h1>
            <p className="text-xs md:text-sm text-slate-400">
              Platformadagi barcha kurslar, modullar, nashr holatlari va narxlarni boshqarish.
            </p>
          </div>

          <Link href="/admin/courses/create">
            <Button className="bg-[#00E5FF] text-black font-bold hover:bg-[#00E5FF]/90 gap-2 h-10 shadow-lg shadow-[#00E5FF20]">
              <Plus className="w-4 h-4" /> Yangi kurs yaratish
            </Button>
          </Link>
        </div>

        {actionError && (
          <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs flex items-center justify-between">
            <span>{actionError}</span>
            <button onClick={() => setActionError(null)} className="text-white">✕</button>
          </div>
        )}

        {/* Filter and Search Bar */}
        <div className="flex flex-col md:flex-row items-center justify-between gap-4">
          {/* Tabs */}
          <div className="flex items-center gap-1.5 p-1 rounded-xl bg-slate-900 border border-slate-800 self-start md:self-auto">
            <button
              onClick={() => setFilterTab("all")}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                filterTab === "all" ? "bg-slate-800 text-white" : "text-slate-400 hover:text-white"
              }`}
            >
              Barchasi
            </button>
            <button
              onClick={() => setFilterTab("published")}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                filterTab === "published" ? "bg-slate-800 text-[#00E5FF]" : "text-slate-400 hover:text-white"
              }`}
            >
              Chop etilgan
            </button>
            <button
              onClick={() => setFilterTab("draft")}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                filterTab === "draft" ? "bg-slate-800 text-amber-400" : "text-slate-400 hover:text-white"
              }`}
            >
              Qoralamalar
            </button>
            <button
              onClick={() => setFilterTab("archived")}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                filterTab === "archived" ? "bg-slate-800 text-rose-400" : "text-slate-400 hover:text-white"
              }`}
            >
              Arxivlangan
            </button>
          </div>

          {/* Search Box */}
          <div className="relative w-full md:w-80">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Qidiruv..."
              className="pl-9 bg-slate-900 border-slate-800 text-xs text-white"
            />
          </div>
        </div>

        {/* Course Cards / Table */}
        {isLoading ? (
          <div className="flex flex-col items-center justify-center py-20 gap-3">
            <LoadingSpinner size="lg" />
            <p className="text-xs text-slate-400 font-mono tracking-widest uppercase animate-pulse">
              Kurslar ro'yxati yuklanmoqda...
            </p>
          </div>
        ) : isError ? (
          <div className="p-8 text-center rounded-2xl bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs">
            Xatolik: {(error as any)?.message || "Kurslarni yuklab bo'lmadi"}
          </div>
        ) : data?.items.length === 0 ? (
          <div className="p-16 text-center rounded-3xl bg-slate-900/40 border border-slate-800 text-slate-400 space-y-3">
            <BookOpen className="w-12 h-12 text-slate-600 mx-auto" />
            <div className="text-sm font-semibold text-slate-300">Kurslar topilmadi</div>
            <p className="text-xs">Ushbu parametr bo'yicha hech qanday kurs mavjud emas.</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4">
            {data?.items.map((course) => (
              <Card
                key={course.id}
                className="border-[rgba(255,255,255,0.06)] bg-[#111827] p-5 hover:border-[rgba(0,229,255,0.2)] transition-all"
              >
                <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
                  {/* Info */}
                  <div className="space-y-2 min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant="cyan" className="text-[11px] font-mono">
                        {course.category}
                      </Badge>
                      <Badge variant="secondary" className="text-[11px] capitalize">
                        {course.difficulty}
                      </Badge>
                      {course.is_archived ? (
                        <Badge variant="danger" className="text-[11px]">
                          Arxivlangan
                        </Badge>
                      ) : course.is_published ? (
                        <Badge variant="success" className="text-[11px]">
                          Chop etilgan
                        </Badge>
                      ) : (
                        <Badge variant="warning" className="text-[11px]">
                          Qoralama (Draft)
                        </Badge>
                      )}
                      <span className="text-xs font-mono font-bold text-white ml-2">
                        {course.price === 0 ? "Bepul" : `${course.price.toLocaleString()} UZS`}
                      </span>
                    </div>

                    <h3 className="text-base font-bold text-white truncate">
                      {course.title}
                    </h3>

                    <p className="text-xs text-slate-400 line-clamp-2 max-w-2xl">
                      {course.description}
                    </p>

                    <div className="flex flex-wrap items-center gap-4 text-xs text-slate-400 pt-1">
                      <span>{course.modules_count} ta modul</span>
                      <span>•</span>
                      <span>{course.lessons_count} ta dars</span>
                      <span>•</span>
                      <span>{course.free_preview_lessons_count} ta bepul preview</span>
                      <span>•</span>
                      <span className="font-mono text-slate-500">/{course.slug}</span>
                    </div>
                  </div>

                  {/* Actions */}
                  <div className="flex flex-wrap items-center gap-2 shrink-0 border-t lg:border-t-0 pt-3 lg:pt-0 border-slate-800">
                    <Link href={`/courses/${course.slug}`} target="_blank">
                      <Button
                        size="sm"
                        variant="secondary"
                        className="h-8 text-xs gap-1 border-slate-700"
                        title="Ommaviy sahifasini ko'rish"
                      >
                        <Eye className="w-3.5 h-3.5 text-[#00E5FF]" /> Ko'rish
                      </Button>
                    </Link>

                    <Link href={`/learn/${course.id}`}>
                      <Button
                        size="sm"
                        variant="secondary"
                        className="h-8 text-xs gap-1 border-slate-700"
                        title="O'quv muhitida ochish"
                      >
                        <PlayCircle className="w-3.5 h-3.5 text-[#8B5CF6]" /> LMS
                      </Button>
                    </Link>

                    {/* Publish / Unpublish Toggle */}
                    {course.is_published ? (
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => unpublishMutation.mutate(course.id)}
                        disabled={unpublishMutation.isPending}
                        className="h-8 text-xs gap-1 border-slate-700 hover:border-amber-400 hover:text-amber-400"
                        title="Qoralamaga qaytarish"
                      >
                        <XCircle className="w-3.5 h-3.5" /> Qoralamaga olish
                      </Button>
                    ) : (
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => publishMutation.mutate(course.id)}
                        disabled={publishMutation.isPending}
                        className="h-8 text-xs gap-1 border-slate-700 hover:border-emerald-400 hover:text-emerald-400"
                        title="Chop etish"
                      >
                        <CheckCircle className="w-3.5 h-3.5" /> Chop etish
                      </Button>
                    )}

                    {/* Archive Toggle */}
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => archiveMutation.mutate(course.id)}
                      disabled={archiveMutation.isPending}
                      className="h-8 text-xs gap-1 border-slate-700 hover:border-rose-400 hover:text-rose-400"
                      title={course.is_archived ? "Arxivdan chiqarish" : "Arxivga o'tkazish"}
                    >
                      <Archive className="w-3.5 h-3.5" />
                    </Button>

                    {/* Delete */}
                    <Button
                      size="sm"
                      variant="danger"
                      onClick={() => handleDelete(course.id, course.title)}
                      disabled={deleteMutation.isPending}
                      className="h-8 px-2.5 text-xs"
                      title="Kursni o'chirish"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </Button>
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
