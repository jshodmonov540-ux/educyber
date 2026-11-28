"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import {
  fetchManagedLabs,
  publishLabApi,
  unpublishLabApi,
  archiveLabApi,
  deleteLabApi,
  LabSummaryItem,
} from "@/lib/api";
import { ProtectedRoute } from "@/components/auth/protected-route";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { LoadingSpinner } from "@/components/ui/loading";
import {
  Terminal,
  Plus,
  Search,
  Eye,
  Edit,
  Trash2,
  Archive,
  CheckCircle,
  XCircle,
  Layers,
  Clock,
  LayoutTemplate
} from "lucide-react";

export default function AdminLabsPage() {
  const { accessToken } = useAuth();
  const queryClient = useQueryClient();

  const [search, setSearch] = useState("");
  const [labTypeFilter, setLabTypeFilter] = useState<string>("");
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [actionError, setActionError] = useState<string | null>(null);

  const { data: labs, isLoading, isError, error } = useQuery<LabSummaryItem[]>({
    queryKey: ["admin-labs", labTypeFilter, statusFilter, search, accessToken],
    queryFn: () =>
      fetchManagedLabs(
        {
          lab_type: labTypeFilter || undefined,
          status: statusFilter || undefined,
          search: search.trim() || undefined,
        },
        accessToken || ""
      ),
    enabled: !!accessToken,
  });

  const publishMutation = useMutation({
    mutationFn: (id: string) => publishLabApi(id, accessToken || ""),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-labs"] });
      setActionError(null);
    },
    onError: (err: any) => setActionError(err.message),
  });

  const unpublishMutation = useMutation({
    mutationFn: (id: string) => unpublishLabApi(id, accessToken || ""),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-labs"] });
      setActionError(null);
    },
    onError: (err: any) => setActionError(err.message),
  });

  const archiveMutation = useMutation({
    mutationFn: (id: string) => archiveLabApi(id, accessToken || ""),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-labs"] });
      setActionError(null);
    },
    onError: (err: any) => setActionError(err.message),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => deleteLabApi(id, accessToken || ""),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-labs"] });
      setActionError(null);
    },
    onError: (err: any) => setActionError(err.message),
  });

  return (
    <ProtectedRoute allowedRoles={["admin"]}>
      <div className="space-y-6">
        {/* Top Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-white flex items-center gap-2">
              <Terminal className="w-6 h-6 text-[#00E5FF]" /> Laboratoriyalar Boshqaruvi
            </h1>
            <p className="text-sm text-gray-400 mt-1">
              Barcha kiberxavfsizlik laboratoriyalari (Visual & Advanced Builder).
            </p>
          </div>
          <div className="flex items-center gap-3">
            <Link href="/admin/lab-templates">
              <Button variant="outline" className="border-[#1E293B] text-gray-300 hover:text-white">
                <LayoutTemplate className="w-4 h-4 mr-2 text-[#8B5CF6]" /> Shablonlar
              </Button>
            </Link>
            <Link href="/admin/labs/create">
              <Button className="bg-[#00E5FF] text-[#0B1220] hover:bg-[#00E5FF]/90 font-medium">
                <Plus className="w-4 h-4 mr-2" /> Yangi Laboratoriya
              </Button>
            </Link>
          </div>
        </div>

        {/* Action Error Banner */}
        {actionError && (
          <div className="bg-[#EF4444]/15 border border-[#EF4444]/30 text-[#EF4444] px-4 py-3 rounded-xl text-sm">
            {actionError}
          </div>
        )}

        {/* Filters bar */}
        <div className="flex flex-wrap items-center gap-3 bg-[#111827] border border-[#1E293B] p-4 rounded-xl">
          <div className="relative flex-1 min-w-[200px]">
            <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
            <input
              type="text"
              placeholder="Qidiruv (nom, slug, tavsif)..."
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

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="bg-[#0B1220] border border-[#1E293B] rounded-lg px-3 py-1.5 text-xs text-gray-300 focus:outline-none focus:border-[#00E5FF]"
          >
            <option value="">Barcha Statuslar</option>
            <option value="published">E'lon qilingan</option>
            <option value="draft">Qoralama (Draft)</option>
            <option value="unpublished">Nashrdan olingan</option>
            <option value="archived">Arxivlangan</option>
          </select>
        </div>

        {/* Labs List / Table */}
        {isLoading ? (
          <div className="flex justify-center py-16">
            <LoadingSpinner size="lg" />
          </div>
        ) : isError ? (
          <div className="text-center py-12 text-red-400 text-sm">
            Laboratoriyalarni yuklashda xatolik yuz berdi.
          </div>
        ) : !labs || labs.length === 0 ? (
          <div className="text-center py-16 bg-[#111827] border border-[#1E293B] rounded-xl text-gray-400">
            <Terminal className="w-10 h-10 text-gray-500 mx-auto mb-2" />
            <p className="text-sm font-medium">Hech qanday laboratoriya topilmadi</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {labs.map((lab) => (
              <Card key={lab.id} className="bg-[#111827] border-[#1E293B] flex flex-col justify-between">
                <CardHeader className="pb-3">
                  <div className="flex items-center justify-between gap-2 mb-1.5">
                    <Badge variant="cyan">{lab.lab_type.toUpperCase()}</Badge>
                    <Badge
                      variant={
                        lab.status === "published"
                          ? "default"
                          : lab.status === "archived"
                          ? "destructive"
                          : "secondary"
                      }
                    >
                      {lab.status.toUpperCase()}
                    </Badge>
                  </div>
                  <CardTitle className="text-base text-white">{lab.title}</CardTitle>
                  <p className="text-xs text-gray-400 line-clamp-2 mt-1">{lab.description}</p>
                </CardHeader>

                <CardContent className="space-y-4 pt-0">
                  <div className="flex items-center justify-between text-xs text-gray-400 border-t border-[#1E293B] pt-3">
                    <span className="flex items-center gap-1">
                      <Clock className="w-3.5 h-3.5" /> {lab.estimated_time_minutes} daqiqa
                    </span>
                    <span className="font-mono text-[#00E5FF] font-semibold">{lab.points} ball</span>
                  </div>

                  <div className="flex items-center justify-between gap-2 border-t border-[#1E293B] pt-3">
                    <div className="flex items-center gap-1">
                      <Link href={`/admin/labs/${lab.id}/preview`}>
                        <Button variant="ghost" size="sm" className="h-8 px-2 text-gray-400 hover:text-white">
                          <Eye className="w-4 h-4" />
                        </Button>
                      </Link>
                      <Link href={`/admin/labs/${lab.id}/edit`}>
                        <Button variant="ghost" size="sm" className="h-8 px-2 text-[#00E5FF] hover:bg-[#00E5FF]/10">
                          <Edit className="w-4 h-4" />
                        </Button>
                      </Link>
                    </div>

                    <div className="flex items-center gap-1">
                      {lab.status === "published" ? (
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => unpublishMutation.mutate(lab.id)}
                          className="h-8 px-2 text-yellow-400 hover:bg-yellow-400/10"
                        >
                          <XCircle className="w-4 h-4 mr-1" /> Olish
                        </Button>
                      ) : (
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => publishMutation.mutate(lab.id)}
                          className="h-8 px-2 text-green-400 hover:bg-green-400/10"
                        >
                          <CheckCircle className="w-4 h-4 mr-1" /> E'lon
                        </Button>
                      )}

                      {!lab.is_archived && (
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => archiveMutation.mutate(lab.id)}
                          className="h-8 px-2 text-gray-400 hover:text-red-400"
                        >
                          <Archive className="w-4 h-4" />
                        </Button>
                      )}
                    </div>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </div>
    </ProtectedRoute>
  );
}
