"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import { fetchCourseCatalog, CourseSummary } from "@/lib/api";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { LoadingSpinner } from "@/components/ui/loading";
import { CourseCover } from "@/components/visuals/course-cover";
import {
  BookOpen,
  Search,
  Clock,
  Layers,
  Shield,
  PlayCircle,
  Sparkles,
  ArrowRight,
  Filter,
  CheckCircle2,
  RefreshCw,
} from "lucide-react";

export default function CoursesCatalogPage() {
  const { user, accessToken } = useAuth();
  const [search, setSearch] = useState("");
  const [selectedCategory, setSelectedCategory] = useState("all");
  const [selectedDifficulty, setSelectedDifficulty] = useState("all");
  const [selectedAccess, setSelectedAccess] = useState("all");

  const {
    data,
    isLoading,
    isError,
    error,
    refetch,
  } = useQuery<{ items: CourseSummary[]; total: number }>({
    queryKey: ["courses-catalog", search, selectedCategory, selectedDifficulty, selectedAccess, user?.id],
    queryFn: () =>
      fetchCourseCatalog({
        search: search.trim() || undefined,
        category: selectedCategory === "all" ? undefined : selectedCategory,
        difficulty: selectedDifficulty === "all" ? undefined : selectedDifficulty,
        access_type: selectedAccess === "all" ? undefined : selectedAccess,
        accessToken,
      }),
  });

  const categories = [
    { id: "all", label: "Barcha yo'nalishlar" },
    { id: "SOC", label: "SOC Analyst" },
    { id: "Pentest", label: "Penetration Testing" },
    { id: "Network Security", label: "Tarmoq xavfsizligi" },
    { id: "Linux", label: "Linux Administration" },
  ];

  return (
    <div className="max-w-7xl mx-auto space-y-8 pb-12">
      {/* Header Banner */}
      <div className="relative overflow-hidden rounded-3xl bg-gradient-to-r from-[#0E1626] via-[#121E36] to-[#1C1A3E] border border-[rgba(0,229,255,0.15)] p-6 md:p-8 shadow-2xl">
        <div className="absolute top-0 right-0 w-96 h-96 bg-[#00E5FF08] rounded-full blur-3xl pointer-events-none" />
        <div className="relative z-10 space-y-3 max-w-2xl">
          <Badge variant="cyan" className="font-mono text-xs">
            Ta'lim Dasturlari
          </Badge>
          <h1 className="text-2xl md:text-4xl font-extrabold text-white tracking-tight">
            Kiberxavfsizlik Kurslari Katalogi
          </h1>
          <p className="text-sm text-slate-300 leading-relaxed">
            Noldan professional darajagacha bo'lgan tizimli nazariy bilimlar, real keyslar va laboratoriya topshiriqlari bilan boyitilgan kurslar.
          </p>
        </div>
      </div>

      {/* Filter and Search Bar */}
      <Card className="border-[rgba(255,255,255,0.06)] bg-[#111827] p-5 space-y-4">
        <div className="flex flex-col md:flex-row items-center gap-4">
          <div className="relative flex-1 w-full">
            <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Kurs nomi yoki mavzular bo'yicha qidiring..."
              className="pl-10 bg-slate-900/60 border-slate-800 text-white placeholder:text-slate-500"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2 w-full md:w-auto">
            <select
              value={selectedDifficulty}
              onChange={(e) => setSelectedDifficulty(e.target.value)}
              className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-800 text-xs text-slate-300 focus:outline-none focus:border-[#00E5FF]"
            >
              <option value="all">Barcha darajalar</option>
              <option value="beginner">Boshlang'ich</option>
              <option value="intermediate">O'rta</option>
              <option value="advanced">Murakkab</option>
            </select>

            <select
              value={selectedAccess}
              onChange={(e) => setSelectedAccess(e.target.value)}
              className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-800 text-xs text-slate-300 focus:outline-none focus:border-[#00E5FF]"
            >
              <option value="all">Barcha turlar</option>
              <option value="free">Bepul kurslar</option>
              <option value="paid">Pullik kurslar</option>
            </select>
          </div>
        </div>

        {/* Category Pill Filters */}
        <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-800/80">
          {categories.map((cat) => (
            <button
              key={cat.id}
              onClick={() => setSelectedCategory(cat.id)}
              className={`px-3 py-1.5 rounded-full text-xs font-medium transition-all ${
                selectedCategory === cat.id
                  ? "bg-[#00E5FF] text-slate-950 font-bold shadow-md shadow-[#00E5FF25]"
                  : "bg-slate-900/80 text-slate-400 hover:text-white border border-slate-800"
              }`}
            >
              {cat.label}
            </button>
          ))}
        </div>
      </Card>

      {/* Loading State */}
      {isLoading && (
        <div className="flex h-48 w-full flex-col items-center justify-center gap-3">
          <LoadingSpinner size="lg" />
          <p className="text-xs font-mono tracking-widest text-[#00E5FF] uppercase animate-pulse">
            Kurslar ro'yxati yuklanmoqda...
          </p>
        </div>
      )}

      {/* Error State */}
      {isError && (
        <Card className="border-[#EF444450] bg-[#EF444410] p-6 text-center">
          <h3 className="text-base font-bold text-white mb-2">Yuklashda xatolik</h3>
          <p className="text-xs text-slate-300 mb-4">
            {(error as Error)?.message || "Serverdan kurslarni olib bo'lmadi"}
          </p>
          <Button variant="cyan" size="sm" onClick={() => refetch()}>
            <RefreshCw className="w-4 h-4 mr-2" />
            Qayta urinish
          </Button>
        </Card>
      )}

      {/* Courses Grid */}
      {data && (
        <>
          {data.items.length > 0 ? (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {data.items.map((course) => {
                const isFree = course.access_type === "free" || course.price === 0;

                return (
                  <Card
                    key={course.id}
                    className="border-[rgba(255,255,255,0.06)] bg-[#111827] hover:border-[#00E5FF50] transition-all flex flex-col justify-between overflow-hidden group"
                  >
                    <div>
                      {/* Course Thumbnail 16:9 */}
                      <div className="relative overflow-hidden border-b border-slate-800">
                        <CourseCover
                          coverUrl={course.cover_image_url}
                          title={course.title}
                          category={course.category}
                        />

                        <div className="absolute top-3 left-3 flex items-center gap-1.5">
                          <Badge variant="cyan" className="text-[10px]">
                            {course.category}
                          </Badge>
                          <Badge variant="neutral" className="text-[10px]">
                            {course.difficulty}
                          </Badge>
                        </div>

                        <div className="absolute top-3 right-3">
                          {isFree ? (
                            <Badge variant="success" className="text-[10px]">
                              Bepul
                            </Badge>
                          ) : (
                            <span className="px-2.5 py-0.5 rounded-full text-[10px] font-mono font-bold bg-[#8B5CF625] text-[#C4B5FD] border border-[#8B5CF650]">
                              {course.price.toLocaleString("uz-UZ")} so'm
                            </span>
                          )}
                        </div>
                      </div>

                      <CardHeader className="p-5 pb-3">
                        <CardTitle className="text-base font-bold text-white group-hover:text-[#00E5FF] transition-colors line-clamp-1">
                          {course.title}
                        </CardTitle>
                        <p className="text-xs text-slate-400 line-clamp-2 mt-1">
                          {course.description}
                        </p>
                      </CardHeader>
                    </div>

                    <CardContent className="p-5 pt-0 space-y-4">
                      <div className="flex items-center justify-between text-xs text-slate-400 font-mono pt-2 border-t border-slate-800/80">
                        <span className="flex items-center gap-1">
                          <Layers className="w-3.5 h-3.5 text-[#00E5FF]" />
                          {course.lessons_count} ta dars
                        </span>
                        <span className="flex items-center gap-1">
                          <Clock className="w-3.5 h-3.5 text-slate-400" />
                          {course.estimated_hours} soat
                        </span>
                      </div>

                      {course.is_enrolled ? (
                        <div>
                          <div className="flex justify-between text-[11px] text-slate-400 mb-1 font-mono">
                            <span>Siz yozilgansiz</span>
                            <span className="text-[#22C55E] font-bold">{course.progress_percentage}%</span>
                          </div>
                          <Link href={`/learn/${course.id}`}>
                            <Button variant="secondary" size="sm" className="w-full">
                              <PlayCircle className="w-4 h-4 mr-2 text-[#00E5FF]" />
                              Darsni davom ettirish
                            </Button>
                          </Link>
                        </div>
                      ) : (
                        <div className="flex items-center gap-2">
                          <Link href={`/courses/${course.slug}`} className="flex-1">
                            <Button variant="cyan" size="sm" className="w-full">
                              Batafsil
                              <ArrowRight className="w-3.5 h-3.5 ml-1.5" />
                            </Button>
                          </Link>
                        </div>
                      )}
                    </CardContent>
                  </Card>
                );
              })}
            </div>
          ) : (
            <Card className="border-dashed border-slate-800 bg-[#111827]/40 p-12 text-center">
              <div className="w-14 h-14 rounded-2xl bg-slate-800 flex items-center justify-center mx-auto mb-4 text-slate-400">
                <BookOpen className="w-7 h-7" />
              </div>
              <h3 className="text-base font-bold text-white mb-1">
                Mos kurslar topilmadi
              </h3>
              <p className="text-xs text-slate-400 max-w-sm mx-auto mb-4">
                Kiritilgan parametrlar bo'yicha hech qanday kurs topilmadi. Qidiruv so'zini yoki filtrlarni o'zgartirib ko'ring.
              </p>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => {
                  setSearch("");
                  setSelectedCategory("all");
                  setSelectedDifficulty("all");
                  setSelectedAccess("all");
                }}
              >
                Filtrlarni tozalash
              </Button>
            </Card>
          )}
        </>
      )}
    </div>
  );
}
