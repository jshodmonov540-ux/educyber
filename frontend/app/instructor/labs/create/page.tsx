"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { useAuth } from "@/lib/auth-context";
import { createLabApi, publishLabApi } from "@/lib/api";
import { ProtectedRoute } from "@/components/auth/protected-route";
import LabBuilder from "@/components/labs/LabBuilder";
import { ArrowLeft, Terminal } from "lucide-react";
import { Button } from "@/components/ui/button";

export default function InstructorCreateLabPage() {
  const { accessToken } = useAuth();
  const router = useRouter();
  const [isSaving, setIsSaving] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleSave = async (config: any, publishAfterSave: boolean = false) => {
    if (!accessToken) return;
    setIsSaving(true);
    setErrorMsg(null);
    try {
      const created = await createLabApi(config, accessToken);
      if (publishAfterSave) {
        await publishLabApi(created.id, accessToken);
      }
      router.push("/instructor/labs");
    } catch (e: any) {
      setErrorMsg(e.message || "Laboratoriya yaratishda xatolik yuz berdi");
    } finally {
      setIsSaving(false);
    }
  };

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
                <Terminal className="w-5 h-5 text-[#00E5FF]" /> Yangi Laboratoriya Yaratish
              </h1>
              <p className="text-xs text-gray-400">
                O'quvchilar uchun kiberxavfsizlik amaliy mashg'ulotini yarating.
              </p>
            </div>
          </div>
        </div>

        {errorMsg && (
          <div className="bg-[#EF4444]/15 border border-[#EF4444]/30 text-[#EF4444] px-4 py-3 rounded-xl text-sm">
            {errorMsg}
          </div>
        )}

        <LabBuilder onSave={handleSave} isSaving={isSaving} userRole="instructor" />
      </div>
    </ProtectedRoute>
  );
}
