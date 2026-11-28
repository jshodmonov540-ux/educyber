"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import { fetchRoadmaps, RoadmapSummary } from "@/lib/api";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { LoadingSpinner } from "@/components/ui/loading";
import {
  Compass,
  Search,
  Clock,
  Layers,
  Shield,
  ArrowRight,
  Sparkles,
  CheckCircle2,
  Award,
  BookOpen,
} from "lucide-react";

export default function RoadmapsCatalogPage() {
  const { user, accessToken } = useAuth();
  const [search, setSearch] = useState("");
  const [selectedCategory, setSelectedCategory] = useState("all");
  const [selectedDifficulty, setSelectedDifficulty] = useState("all");

  const {
    data,
    isLoading,
    isError,
    error,
  } = useQuery<{ items: RoadmapSummary[]; total: number }>({
    queryKey: ["roadmaps-catalog", search, selectedCategory, selectedDifficulty, user?.id],
    queryFn: () =>
      fetchRoadmaps({
        search: search.trim() || undefined,
        category: selectedCategory === "all" ? undefined : selectedCategory,
        difficulty: selectedDifficulty === "all" ? undefined : selectedDifficulty,
        accessToken,
      }),
  });

  const categories = [
    { id: "all", label: "Barcha yo'nalishlar" },
    { id: "SOC Analyst", label: "SOC Analyst" },
    { id: "Penetration Tester", label: "Penetration Tester" },
    { id: "Network Security", label: "Network Security" },
    { id: "Web Application Security", label: "Web Security" },
    { id: "Security Engineer", label: "Security Engineer" },
    { id: "DFIR", label: "DFIR & Incident Response" },
    { id: "Cloud Security", label: "Cloud Security" },
    { id: "Malware Analyst", label: "Malware Analyst" },
  ];

  return (
    <div className="max-w-7xl mx-auto space-y-8 pb-16">
      {/* Hero Banner */}
      <div className="relative overflow-hidden rounded-3xl bg-gradient-to-r from-[#0E1626] via-[#121E36] to-[#1C1A3E] border border-[rgba(0,229,255,0.15)] p-6 md:p-8 shadow-2xl">
        <div className="absolute top-0 right-0 w-96 h-96 bg-[#00E5FF08] rounded-full blur-3xl pointer-events-none" />
        <div className="relative z-10 space-y-3 max-w-2xl">
          <Badge variant="cyan" className="font-mono text-xs">
            Kasbiy Rivojlanish Xaritalari
          </Badge>
          <h1 className="text-2xl md:text-4xl font-extrabold text-white tracking-tight">
            Kiberxavfsizlik Bo'yicha Kasbiy Roadmaplar
          </h1>
          <p className="text-sm text-slate-300 leading-relaxed">
            Mutaxassislikni noldan boshlab bosqichma-bosqich o'rganing. Har bir roadmap nazariy tushunchalar, prerequisite zanjirlari va amaliy ko'nikmalarni o'z ichiga oladi.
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
              placeholder="Roadmap nomi yoki mutaxassislik bo'yicha qidiring..."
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
          </div>
        </div>

        {/* Category Pills */}
        <div className="flex items-center gap-2 overflow-x-auto pb-2 scrollbar-none">
          {categories.map((cat) => (
            <button
              key={cat.id}
              onClick={() => setSelectedCategory(cat.id)}
              className={`px-3.5 py-1.5 rounded-full text-xs font-semibold whitespace-nowrap transition-all ${
                selectedCategory === cat.id
                  ? "bg-[#00E5FF] text-black shadow-lg shadow-[#00E5FF25]"
                  : "bg-slate-900 text-slate-300 hover:bg-slate-800 border border-slate-800"
              }`}
            >
              {cat.label}
            </button>
          ))}
        </div>
      </Card>

      {/* Roadmap Cards Grid */}
      {isLoading ? (
        <div className="flex flex-col items-center justify-center py-24 gap-3">
          <LoadingSpinner size="lg" />
          <p className="text-xs text-slate-400 font-mono tracking-widest uppercase animate-pulse">
            Roadmaplar yuklanmoqda...
          </p>
        </div>
      ) : isError ? (
        <div className="p-8 text-center rounded-2xl bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs">
          Xatolik yuz berdi: {(error as any)?.message || "Roadmaplarni yuklab bo'lmadi"}
        </div>
      ) : data?.items.length === 0 ? (
        <div className="p-16 text-center rounded-3xl bg-slate-900/40 border border-slate-800 text-slate-400 space-y-3">
          <Compass className="w-12 h-12 text-slate-600 mx-auto" />
          <div className="text-sm font-semibold text-slate-300">Roadmaplar topilmadi</div>
          <p className="text-xs">Tanlangan mezonlarga mos keladigan yo'l xaritasi mavjud emas.</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {data?.items.map((roadmap) => (
            <Card
              key={roadmap.id}
              className="border-[rgba(255,255,255,0.06)] bg-[#111827] flex flex-col justify-between overflow-hidden hover:border-[rgba(0,229,255,0.3)] transition-all duration-300 group hover:shadow-xl hover:shadow-[#00E5FF08]"
            >
              <div className="p-6 space-y-4">
                <div className="flex items-center justify-between gap-2">
                  <Badge variant="cyan" className="font-mono text-[11px]">
                    {roadmap.category}
                  </Badge>
                  <Badge variant="secondary" className="text-[11px] capitalize">
                    {roadmap.difficulty}
                  </Badge>
                </div>

                <div className="space-y-1.5">
                  <h3 className="text-lg font-bold text-white group-hover:text-[#00E5FF] transition-colors">
                    {roadmap.title}
                  </h3>
                  <p className="text-xs text-slate-400 line-clamp-3 leading-relaxed">
                    {roadmap.description}
                  </p>
                </div>

                {/* Progress if Enrolled */}
                {roadmap.is_enrolled && (
                  <div className="space-y-1.5 pt-2">
                    <div className="flex justify-between text-[11px] text-slate-300">
                      <span>Mening progressim:</span>
                      <span className="font-mono text-[#00E5FF] font-bold">
                        {roadmap.progress_percentage}%
                      </span>
                    </div>
                    <div className="w-full bg-slate-800 rounded-full h-1.5 overflow-hidden">
                      <div
                        className="bg-gradient-to-r from-[#00E5FF] to-[#8B5CF6] h-full rounded-full transition-all duration-500"
                        style={{ width: `${roadmap.progress_percentage}%` }}
                      />
                    </div>
                  </div>
                )}

                {/* Metrics */}
                <div className="flex flex-wrap items-center gap-4 text-xs text-slate-400 pt-3 border-t border-slate-800/80">
                  <div className="flex items-center gap-1.5">
                    <Layers className="w-3.5 h-3.5 text-[#00E5FF]" />
                    <span>{roadmap.stages_count} bosqich</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <BookOpen className="w-3.5 h-3.5 text-[#8B5CF6]" />
                    <span>{roadmap.topics_count} mavzu</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <Clock className="w-3.5 h-3.5 text-emerald-400" />
                    <span>{roadmap.estimated_hours} soat</span>
                  </div>
                </div>
              </div>

              <div className="p-4 bg-slate-900/50 border-t border-slate-800/80 flex items-center justify-between">
                <span className="text-[11px] text-slate-400 font-mono">
                  v{roadmap.version}.0
                </span>
                <Link href={`/roadmaps/${roadmap.slug}`}>
                  <Button
                    size="sm"
                    className="h-8 text-xs font-semibold bg-[#00E5FF] text-black hover:bg-[#00E5FF]/90 gap-1.5"
                  >
                    {roadmap.is_enrolled ? "Davom ettirish" : "Yo'nalishni ko'rish"}
                    <ArrowRight className="w-3.5 h-3.5" />
                  </Button>
                </Link>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
