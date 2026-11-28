"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { fetchLabs, LabSummaryItem } from "@/lib/api";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { LoadingSpinner } from "@/components/ui/loading";
import { LabVisual } from "@/components/visuals/lab-visual";
import {
  Terminal,
  Search,
  Clock,
  Zap,
  Layers,
  ArrowRight,
  Shield,
  FileCode,
  Server,
  Globe,
  Network,
  Flag,
} from "lucide-react";

export default function LabsCatalogPage() {
  const [search, setSearch] = useState("");
  const [labTypeFilter, setLabTypeFilter] = useState<string>("");
  const [difficultyFilter, setDifficultyFilter] = useState<string>("");

  const { data: labs, isLoading, isError } = useQuery<LabSummaryItem[]>({
    queryKey: ["public-labs", labTypeFilter, difficultyFilter, search],
    queryFn: () =>
      fetchLabs({
        lab_type: labTypeFilter || undefined,
        difficulty: difficultyFilter || undefined,
        search: search.trim() || undefined,
      }),
  });

  const getLabTypeIcon = (type: string) => {
    switch (type) {
      case "file_based":
        return FileCode;
      case "docker":
        return Server;
      case "vm":
        return Terminal;
      case "web":
        return Globe;
      case "network":
        return Network;
      case "ctf":
        return Flag;
      default:
        return Terminal;
    }
  };

  return (
    <div className="max-w-7xl mx-auto space-y-8 pb-16">
      {/* Hero Header */}
      <div className="relative overflow-hidden rounded-3xl bg-gradient-to-b from-[#111827] to-[#0B1220] border border-[rgba(255,255,255,0.08)] p-8 md:p-12">
        <div className="absolute right-0 top-0 w-96 h-96 bg-[#00E5FF]/10 rounded-full blur-3xl pointer-events-none" />
        <div className="relative z-10 max-w-2xl space-y-3">
          <Badge variant="cyan" className="font-mono text-xs">
            Personal Cyber Academy • Amaliyot
          </Badge>
          <h1 className="text-3xl md:text-5xl font-black text-white tracking-tight">
            Kiberxavfsizlik <span className="text-[#00E5FF]">Laboratoriyalari</span>
          </h1>
          <p className="text-sm md:text-base text-gray-300 leading-relaxed">
            Haqiqiy hodisalar tahlili, zaifliklarni aniqlash va himoya amaliyotlari. 6 xil laboratoriya toifalari bo'yicha tayyorlangan muhitlar.
          </p>
        </div>
      </div>

      {/* Filter and Search Bar */}
      <div className="flex flex-wrap items-center gap-3 bg-[#111827] border border-[#1E293B] p-4 rounded-2xl">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400" />
          <input
            type="text"
            placeholder="Laboratoriya nomi yoki kalit so'z bo'yicha qidiruv..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full bg-[#0B1220] border border-[#1E293B] rounded-xl pl-10 pr-4 py-2.5 text-xs text-white placeholder-gray-500 focus:outline-none focus:border-[#00E5FF]"
          />
        </div>

        <select
          value={labTypeFilter}
          onChange={(e) => setLabTypeFilter(e.target.value)}
          className="bg-[#0B1220] border border-[#1E293B] rounded-xl px-3 py-2.5 text-xs text-gray-300 focus:outline-none focus:border-[#00E5FF]"
        >
          <option value="">Barcha Toifalar</option>
          <option value="file_based">File-based Labs</option>
          <option value="docker">Docker Labs</option>
          <option value="vm">Virtual Machine Labs</option>
          <option value="web">Web App Labs</option>
          <option value="network">Network Labs</option>
          <option value="ctf">CTF Labs</option>
        </select>

        <select
          value={difficultyFilter}
          onChange={(e) => setDifficultyFilter(e.target.value)}
          className="bg-[#0B1220] border border-[#1E293B] rounded-xl px-3 py-2.5 text-xs text-gray-300 focus:outline-none focus:border-[#00E5FF]"
        >
          <option value="">Barcha Qiyinliklar</option>
          <option value="beginner">Beginner</option>
          <option value="easy">Easy</option>
          <option value="medium">Medium</option>
          <option value="hard">Hard</option>
          <option value="insane">Insane</option>
        </select>
      </div>

      {/* Labs List */}
      {isLoading ? (
        <div className="flex justify-center py-24">
          <LoadingSpinner size="lg" />
        </div>
      ) : isError ? (
        <div className="text-center py-16 text-red-400 text-sm">
          Laboratoriyalarni yuklashda xatolik yuz berdi.
        </div>
      ) : !labs || labs.length === 0 ? (
        <div className="text-center py-20 bg-[#111827] border border-[#1E293B] rounded-2xl text-gray-400 space-y-3">
          <Terminal className="w-12 h-12 text-gray-500 mx-auto" />
          <p className="text-base font-semibold text-white">Laboratoriyalar topilmadi</p>
          <p className="text-xs text-gray-400">
            Hozircha e'lon qilingan laboratoriyalar mavjud emas yoki qidiruv bo'yicha mos kelmadi.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {labs.map((lab) => {
            const Icon = getLabTypeIcon(lab.lab_type);
            return (
              <Link key={lab.id} href={`/student/labs/${lab.id}/workspace`} className="flex flex-col">
                <Card
                  className="bg-[#111827] border-[#1E293B] hover:border-[#00E5FF]/40 transition-all flex flex-col justify-between group h-full cursor-pointer overflow-hidden"
                >
                  <div>
                    <div className="border-b border-[#1E293B]">
                      <LabVisual labType={lab.lab_type} title={lab.title} />
                    </div>
                    <CardHeader>
                    <div className="flex items-center justify-between mb-2">
                      <Badge variant="cyan" className="flex items-center gap-1 font-mono text-[10px]">
                        <Icon className="w-3 h-3" /> {lab.lab_type.toUpperCase()}
                      </Badge>
                      <Badge
                        variant={
                          lab.difficulty === "hard" || lab.difficulty === "insane"
                            ? "destructive"
                            : lab.difficulty === "medium"
                            ? "secondary"
                            : "default"
                        }
                        className="text-[10px]"
                      >
                        {lab.difficulty.toUpperCase()}
                      </Badge>
                    </div>
                    <CardTitle className="text-lg text-white group-hover:text-[#00E5FF] transition-colors">
                      {lab.title}
                    </CardTitle>
                    <p className="text-xs text-gray-400 line-clamp-2 mt-2 leading-relaxed">
                      {lab.description}
                    </p>
                  </CardHeader>
                  </div>

                  <CardContent className="pt-0 border-t border-[#1E293B] mt-4 pt-4 flex items-center justify-between text-xs">
                    <div className="flex items-center gap-3 text-gray-400 font-mono">
                      <span className="flex items-center gap-1">
                        <Clock className="w-3.5 h-3.5 text-[#00E5FF]" /> {lab.estimated_time_minutes} m
                      </span>
                      <span className="text-[#22C55E] font-semibold">{lab.points} XP</span>
                    </div>

                    <span className="text-xs text-gray-400 font-medium group-hover:text-white flex items-center gap-1">
                      Boshlash <ArrowRight className="w-3.5 h-3.5 text-[#00E5FF]" />
                    </span>
                  </CardContent>
                </Card>
              </Link>
            );
          })}
        </div>
      )}
    </div>
  );
}
