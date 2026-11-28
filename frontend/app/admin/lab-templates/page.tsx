"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import {
  fetchLabTemplatesApi,
  instantiateLabFromTemplateApi,
  LabTemplateItem,
} from "@/lib/api";
import { ProtectedRoute } from "@/components/auth/protected-route";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { LoadingSpinner } from "@/components/ui/loading";
import {
  LayoutTemplate,
  ArrowLeft,
  Search,
  Plus,
  Terminal,
  Layers,
  Sparkles,
} from "lucide-react";

export default function AdminLabTemplatesPage() {
  const { accessToken } = useAuth();
  const queryClient = useQueryClient();
  const router = useRouter();

  const [search, setSearch] = useState("");
  const [labTypeFilter, setLabTypeFilter] = useState<string>("");
  const [selectedTemplate, setSelectedTemplate] = useState<LabTemplateItem | null>(null);
  const [newTitle, setNewTitle] = useState("");
  const [newSlug, setNewSlug] = useState("");
  const [instantiateError, setInstantiateError] = useState<string | null>(null);

  const { data: templates, isLoading, isError } = useQuery<LabTemplateItem[]>({
    queryKey: ["admin-templates", labTypeFilter, search, accessToken],
    queryFn: () =>
      fetchLabTemplatesApi(
        {
          lab_type: labTypeFilter || undefined,
          search: search.trim() || undefined,
        },
        accessToken || ""
      ),
    enabled: !!accessToken,
  });

  const instantiateMutation = useMutation({
    mutationFn: (data: { templateId: string; title: string; slug: string }) =>
      instantiateLabFromTemplateApi(data.templateId, data.title, data.slug, accessToken || ""),
    onSuccess: (newLab) => {
      setSelectedTemplate(null);
      router.push(`/admin/labs/${newLab.id}/edit`);
    },
    onError: (err: any) => setInstantiateError(err.message),
  });

  const handleOpenInstantiate = (tmpl: LabTemplateItem) => {
    setSelectedTemplate(tmpl);
    setNewTitle(`${tmpl.title} (Nusxa)`);
    setNewSlug(`${tmpl.slug}-copy-${Date.now().toString().slice(-4)}`);
    setInstantiateError(null);
  };

  return (
    <ProtectedRoute allowedRoles={["admin"]}>
      <div className="space-y-6">
        {/* Top Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <Link href="/admin/labs">
              <Button variant="ghost" size="sm" className="text-gray-400 hover:text-white">
                <ArrowLeft className="w-4 h-4 mr-1" /> Orqaga
              </Button>
            </Link>
            <div>
              <h1 className="text-2xl font-bold text-white flex items-center gap-2">
                <LayoutTemplate className="w-6 h-6 text-[#8B5CF6]" /> Laboratoriya Shablonlari
              </h1>
              <p className="text-sm text-gray-400 mt-1">
                Oldindan tayyorlangan 6 xil laboratoriya shablonlaridan foydalanib tezda amaliyotlar yarating.
              </p>
            </div>
          </div>
        </div>

        {/* Filters */}
        <div className="flex flex-wrap items-center gap-3 bg-[#111827] border border-[#1E293B] p-4 rounded-xl">
          <div className="relative flex-1 min-w-[200px]">
            <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
            <input
              type="text"
              placeholder="Shablon qidirish..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full bg-[#0B1220] border border-[#1E293B] rounded-lg pl-9 pr-3 py-1.5 text-xs text-white placeholder-gray-500 focus:outline-none focus:border-[#00E5FF]"
            />
          </div>

          <select
            value={labTypeFilter}
            onChange={(e) => setLabTypeFilter(e.target.value)}
            className="bg-[#0B1220] border border-[#1E293B] rounded-lg px-3 py-1.5 text-xs text-gray-300 focus:outline-none focus:border-[#00E5FF]"
          >
            <option value="">Barcha Turlar</option>
            <option value="file_based">File-based</option>
            <option value="docker">Docker</option>
            <option value="vm">Virtual Machine</option>
            <option value="web">Web App</option>
            <option value="network">Network</option>
            <option value="ctf">CTF</option>
          </select>
        </div>

        {/* Templates List */}
        {isLoading ? (
          <div className="flex justify-center py-16">
            <LoadingSpinner size="lg" />
          </div>
        ) : isError ? (
          <div className="text-center py-12 text-red-400 text-sm">
            Shablonlarni yuklashda xatolik yuz berdi.
          </div>
        ) : !templates || templates.length === 0 ? (
          <div className="text-center py-16 bg-[#111827] border border-[#1E293B] rounded-xl text-gray-400">
            <LayoutTemplate className="w-10 h-10 text-gray-500 mx-auto mb-2" />
            <p className="text-sm font-medium">Shablonlar topilmadi</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {templates.map((tmpl) => (
              <Card key={tmpl.id} className="bg-[#111827] border-[#1E293B] flex flex-col justify-between">
                <CardHeader>
                  <div className="flex items-center justify-between mb-2">
                    <Badge variant="cyan">{tmpl.lab_type.toUpperCase()}</Badge>
                    {tmpl.is_system && (
                      <Badge variant="secondary" className="flex items-center gap-1">
                        <Sparkles className="w-3 h-3 text-[#00E5FF]" /> Tizim Shabloni
                      </Badge>
                    )}
                  </div>
                  <CardTitle className="text-base text-white">{tmpl.title}</CardTitle>
                  <p className="text-xs text-gray-400 line-clamp-3 mt-1.5">{tmpl.description}</p>
                </CardHeader>

                <CardContent className="pt-0 border-t border-[#1E293B] mt-2 pt-3 flex items-center justify-between">
                  <span className="text-xs text-gray-400 font-mono">
                    Daraja: {tmpl.difficulty.toUpperCase()}
                  </span>
                  <Button
                    size="sm"
                    onClick={() => handleOpenInstantiate(tmpl)}
                    className="bg-[#8B5CF6]/20 text-[#8B5CF6] hover:bg-[#8B5CF6]/30 text-xs font-semibold"
                  >
                    <Plus className="w-3.5 h-3.5 mr-1" /> Lab Yaratish
                  </Button>
                </CardContent>
              </Card>
            ))}
          </div>
        )}

        {/* Modal Dialog for Lab Creation from Template */}
        {selectedTemplate && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
            <div className="bg-[#111827] border border-[#1E293B] rounded-2xl max-w-lg w-full p-6 space-y-4 shadow-2xl">
              <div className="flex items-center justify-between border-b border-[#1E293B] pb-3">
                <h3 className="text-base font-bold text-white flex items-center gap-2">
                  <Sparkles className="w-4 h-4 text-[#00E5FF]" /> Shablondan Yangi Lab Yaratish
                </h3>
                <button
                  onClick={() => setSelectedTemplate(null)}
                  className="text-gray-400 hover:text-white text-xs"
                >
                  ✕
                </button>
              </div>

              {instantiateError && (
                <div className="bg-[#EF4444]/15 border border-[#EF4444]/30 text-[#EF4444] px-3 py-2 rounded-lg text-xs">
                  {instantiateError}
                </div>
              )}

              <p className="text-xs text-gray-300">
                Tanlangan shablon: <span className="font-semibold text-white">{selectedTemplate.title}</span>
              </p>

              <div className="space-y-3">
                <div className="space-y-1">
                  <label className="text-xs font-medium text-gray-300">Yangi laboratoriya nomi *</label>
                  <input
                    type="text"
                    value={newTitle}
                    onChange={(e) => setNewTitle(e.target.value)}
                    className="w-full bg-[#0B1220] border border-[#1E293B] rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-[#00E5FF]"
                  />
                </div>

                <div className="space-y-1">
                  <label className="text-xs font-medium text-gray-300">Yangi Slug (URL) *</label>
                  <input
                    type="text"
                    value={newSlug}
                    onChange={(e) => setNewSlug(e.target.value.toLowerCase().replace(/[^a-z0-9_-]/g, "-"))}
                    className="w-full bg-[#0B1220] border border-[#1E293B] rounded-lg px-3 py-2 text-xs text-white font-mono focus:outline-none focus:border-[#00E5FF]"
                  />
                </div>
              </div>

              <div className="flex items-center justify-end gap-2 pt-3 border-t border-[#1E293B]">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setSelectedTemplate(null)}
                  className="border-[#1E293B] text-xs text-gray-300"
                >
                  Bekor qilish
                </Button>
                <Button
                  size="sm"
                  onClick={() =>
                    instantiateMutation.mutate({
                      templateId: selectedTemplate.id,
                      title: newTitle,
                      slug: newSlug,
                    })
                  }
                  disabled={instantiateMutation.isPending}
                  className="bg-[#00E5FF] text-[#0B1220] hover:bg-[#00E5FF]/90 text-xs font-semibold"
                >
                  {instantiateMutation.isPending ? "Yaratilmoqda..." : "Yaratish va Tahrirlash"}
                </Button>
              </div>
            </div>
          </div>
        )}
      </div>
    </ProtectedRoute>
  );
}
