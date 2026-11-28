"use client";

import React from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import { fetchLabDetail, LabDetailItem } from "@/lib/api";
import { ProtectedRoute } from "@/components/auth/protected-route";
import { ArrowLeft, Clock, CheckCircle2, Edit } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { LoadingSpinner } from "@/components/ui/loading";

export default function InstructorPreviewLabPage() {
  const params = useParams();
  const labId = params.labId as string;
  const { accessToken } = useAuth();

  const { data: lab, isLoading, isError } = useQuery<LabDetailItem>({
    queryKey: ["instructor-lab-preview", labId, accessToken],
    queryFn: () => fetchLabDetail(labId, accessToken || ""),
    enabled: !!labId && !!accessToken,
  });

  if (isLoading) {
    return (
      <div className="flex justify-center py-24">
        <LoadingSpinner size="lg" />
      </div>
    );
  }

  if (isError || !lab) {
    return (
      <div className="text-center py-16 space-y-4">
        <p className="text-red-400">Laboratoriya topilmadi.</p>
        <Link href="/instructor/labs">
          <Button variant="outline">Orqaga qaytish</Button>
        </Link>
      </div>
    );
  }

  const cfg = lab.config || {};

  return (
    <ProtectedRoute allowedRoles={["instructor", "admin"]}>
      <div className="max-w-5xl mx-auto space-y-6">
        <div className="flex items-center justify-between">
          <Link href="/instructor/labs">
            <Button variant="ghost" size="sm" className="text-gray-400 hover:text-white">
              <ArrowLeft className="w-4 h-4 mr-1" /> Orqaga
            </Button>
          </Link>
          <Link href={`/instructor/labs/${lab.id}/edit`}>
            <Button size="sm" className="bg-[#00E5FF] text-[#0B1220] hover:bg-[#00E5FF]/90">
              <Edit className="w-4 h-4 mr-1" /> Tahrirlash
            </Button>
          </Link>
        </div>

        {/* Hero Card */}
        <div className="bg-[#111827] border border-[#1E293B] rounded-2xl p-6 space-y-4">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="cyan">{lab.lab_type.toUpperCase()}</Badge>
            <Badge variant="secondary">{lab.difficulty.toUpperCase()}</Badge>
            <Badge variant="default">{lab.status.toUpperCase()}</Badge>
          </div>

          <h1 className="text-2xl font-bold text-white">{lab.title}</h1>
          <p className="text-sm text-gray-300 leading-relaxed">{lab.description}</p>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-4 border-t border-[#1E293B] text-xs">
            <div className="bg-[#0B1220] p-3 rounded-lg border border-[#1E293B]">
              <span className="text-gray-400 block mb-1">Davomiyligi</span>
              <span className="text-white font-semibold flex items-center gap-1">
                <Clock className="w-3.5 h-3.5 text-[#00E5FF]" /> {lab.estimated_time_minutes} daqiqa
              </span>
            </div>
            <div className="bg-[#0B1220] p-3 rounded-lg border border-[#1E293B]">
              <span className="text-gray-400 block mb-1">Maksimal ball</span>
              <span className="text-[#00E5FF] font-mono font-bold">{lab.points} XP</span>
            </div>
            <div className="bg-[#0B1220] p-3 rounded-lg border border-[#1E293B]">
              <span className="text-gray-400 block mb-1">Resurs (CPU / RAM)</span>
              <span className="text-white font-mono">
                {cfg.resources?.cpu || 1} vCPU • {cfg.resources?.memory_mb || 1024} MB
              </span>
            </div>
            <div className="bg-[#0B1220] p-3 rounded-lg border border-[#1E293B]">
              <span className="text-gray-400 block mb-1">Vazifalar soni</span>
              <span className="text-white font-bold">{cfg.tasks?.length || 0} ta</span>
            </div>
          </div>
        </div>

        {/* Tasks Section */}
        <div className="space-y-4">
          <h2 className="text-lg font-bold text-white flex items-center gap-2">
            <CheckCircle2 className="w-5 h-5 text-[#22C55E]" /> Amaliy Vazifalar va Ko'rsatmalar
          </h2>

          <div className="space-y-4">
            {cfg.tasks?.map((task: any, idx: number) => (
              <div key={idx} className="bg-[#111827] border border-[#1E293B] rounded-xl p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="w-6 h-6 rounded-full bg-[#00E5FF]/20 text-[#00E5FF] text-xs flex items-center justify-center font-bold">
                      {idx + 1}
                    </span>
                    <h3 className="text-sm font-bold text-white">{task.title}</h3>
                  </div>
                  <span className="text-xs font-mono text-[#00E5FF] font-semibold">{task.points} ball</span>
                </div>

                <p className="text-xs text-gray-300 leading-relaxed">{task.instructions}</p>

                {task.hints && task.hints.length > 0 && (
                  <div className="bg-[#0B1220] p-3 rounded-lg border border-[#1E293B] text-xs space-y-1">
                    <span className="text-gray-400 font-semibold block">Maslahat (Hint):</span>
                    {task.hints.map((h: any, hIdx: number) => (
                      <p key={hIdx} className="text-gray-400 italic">
                        • {h.text}
                      </p>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      </div>
    </ProtectedRoute>
  );
}
