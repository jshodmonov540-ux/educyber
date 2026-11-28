"use client";

import React, { useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import { fetchLabDetail, updateLabApi, publishLabApi, LabDetailItem } from "@/lib/api";
import { ProtectedRoute } from "@/components/auth/protected-route";
import LabBuilder from "@/components/labs/LabBuilder";
import { ArrowLeft, Terminal } from "lucide-react";
import { Button } from "@/components/ui/button";
import { LoadingSpinner } from "@/components/ui/loading";

export default function InstructorEditLabPage() {
  const params = useParams();
  const labId = params.labId as string;
  const { accessToken } = useAuth();
  const router = useRouter();

  const [isSaving, setIsSaving] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const { data: lab, isLoading, isError } = useQuery<LabDetailItem>({
    queryKey: ["instructor-lab-detail", labId, accessToken],
    queryFn: () => fetchLabDetail(labId, accessToken || ""),
    enabled: !!labId && !!accessToken,
  });

  const handleSave = async (config: any, publishAfterSave: boolean = false) => {
    if (!accessToken || !labId) return;
    setIsSaving(true);
    setErrorMsg(null);
    try {
      await updateLabApi(labId, config, "O'qituvchi tomonidan yangilandi", accessToken);
      if (publishAfterSave) {
        await publishLabApi(labId, accessToken);
      }
      router.push("/instructor/labs");
    } catch (e: any) {
      setErrorMsg(e.message || "Laboratoriyani saqlashda xatolik yuz berdi");
    } finally {
      setIsSaving(false);
    }
  };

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
        <p className="text-red-400">Laboratoriya topilmadi yoki sizda uni tahrirlash huquqi yo'q.</p>
        <Link href="/instructor/labs">
          <Button variant="outline">Orqaga qaytish</Button>
        </Link>
      </div>
    );
  }

  return (
    <ProtectedRoute allowedRoles={["instructor", "admin"]}>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Link href="/instructor/labs">
              <Button variant="ghost" size="sm" className="text-gray-400 hover:text-white">
                <ArrowLeft className="w-4 h-4 mr-1" /> Orqaga
              </Button>
            </Link>
            <div>
              <h1 className="text-xl font-bold text-white flex items-center gap-2">
                <Terminal className="w-5 h-5 text-[#00E5FF]" /> Laboratoriyani Tahrirlash
              </h1>
              <p className="text-xs text-gray-400 font-mono">
                ID: {lab.id} • Versiya: {lab.version}
              </p>
            </div>
          </div>
        </div>

        {errorMsg && (
          <div className="bg-[#EF4444]/15 border border-[#EF4444]/30 text-[#EF4444] px-4 py-3 rounded-xl text-sm">
            {errorMsg}
          </div>
        )}

        <LabBuilder
          initialConfig={lab.config}
          labId={lab.id}
          onSave={handleSave}
          isSaving={isSaving}
          userRole="instructor"
        />
      </div>
    </ProtectedRoute>
  );
}
