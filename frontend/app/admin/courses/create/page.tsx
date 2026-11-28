"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import { createCourseApi, uploadCourseAssetApi } from "@/lib/api";
import { ProtectedRoute } from "@/components/auth/protected-route";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { LoadingSpinner } from "@/components/ui/loading";
import {
  ArrowLeft,
  Plus,
  Trash2,
  Upload,
  Sparkles,
  Shield,
  Layers,
  CheckCircle2,
  AlertCircle,
} from "lucide-react";

export default function CreateCoursePage() {
  const router = useRouter();
  const { accessToken } = useAuth();
  const queryClient = useQueryClient();

  const [title, setTitle] = useState("");
  const [slug, setSlug] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState("SOC");
  const [difficulty, setDifficulty] = useState("beginner");
  const [accessType, setAccessType] = useState<"free" | "paid">("free");
  const [price, setPrice] = useState(0);
  const [freePreviewCount, setFreePreviewCount] = useState(2);
  const [estimatedHours, setEstimatedHours] = useState(10);
  const [objectives, setObjectives] = useState<string[]>([
    "Kiberxavfsizlik asosiy tushunchalarini o'rganish",
    "Real laboratoriya muhitida amaliyot o'tash",
  ]);
  const [newObjective, setNewObjective] = useState("");
  const [coverImageUrl, setCoverImageUrl] = useState<string | null>(null);
  const [isPublished, setIsPublished] = useState(false);

  const [uploadingImage, setUploadingImage] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Auto-slug generator
  const handleTitleChange = (val: string) => {
    setTitle(val);
    const generatedSlug = val
      .toLowerCase()
      .trim()
      .replace(/[^\w\s-]/g, "")
      .replace(/[\s_-]+/g, "-")
      .replace(/^-+|-+$/g, "");
    setSlug(generatedSlug);
  };

  const handleAddObjective = () => {
    if (newObjective.trim()) {
      setObjectives([...objectives, newObjective.trim()]);
      setNewObjective("");
    }
  };

  const handleRemoveObjective = (index: number) => {
    setObjectives(objectives.filter((_, i) => i !== index));
  };

  const handleImageUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setUploadingImage(true);
    setErrorMessage(null);
    try {
      const result = await uploadCourseAssetApi(file, "courses", accessToken!);
      setCoverImageUrl(result.url);
    } catch (err: any) {
      setErrorMessage(err.message || "Rasmni yuklashda xatolik yuz berdi");
    } finally {
      setUploadingImage(false);
    }
  };

  const createMutation = useMutation({
    mutationFn: () =>
      createCourseApi(
        {
          title: title.trim(),
          slug: slug.trim(),
          description: description.trim(),
          category,
          difficulty,
          access_type: accessType,
          price: accessType === "free" ? 0 : Number(price),
          free_preview_lessons_count: Number(freePreviewCount),
          estimated_hours: Number(estimatedHours),
          learning_objectives: objectives,
          cover_image_url: coverImageUrl,
          is_published: isPublished,
        },
        accessToken!
      ),
    onSuccess: (course) => {
      queryClient.invalidateQueries({ queryKey: ["admin-courses"] });
      queryClient.invalidateQueries({ queryKey: ["courses-catalog"] });
      router.push("/admin/courses");
    },
    onError: (err: any) => {
      setErrorMessage(err.message || "Kurs yaratishda xatolik yuz berdi");
    },
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !slug.trim() || !description.trim()) {
      setErrorMessage("Iltimos, barcha majburiy maydonlarni to'ldiring");
      return;
    }
    createMutation.mutate();
  };

  return (
    <ProtectedRoute allowedRoles={["admin", "instructor"]}>
      <div className="max-w-4xl mx-auto space-y-8 pb-16">
        {/* Back Link */}
        <div>
          <Link
            href="/admin/courses"
            className="inline-flex items-center gap-2 text-xs font-medium text-slate-400 hover:text-[#00E5FF] transition-colors"
          >
            <ArrowLeft className="w-3.5 h-3.5" /> Kurslar boshqaruviga qaytish
          </Link>
        </div>

        {/* Header */}
        <div className="border-b border-slate-800 pb-5">
          <Badge variant="cyan" className="font-mono text-xs mb-2">
            Kurs Yaratuvchi
          </Badge>
          <h1 className="text-2xl md:text-3xl font-extrabold text-white tracking-tight">
            Yangi Kiberxavfsizlik Kursi Yaratish
          </h1>
          <p className="text-xs md:text-sm text-slate-400">
            Yangi ta'lim dasturini tizimga kiriting, dars preview chegaralarini va narxini sozlang.
          </p>
        </div>

        {errorMessage && (
          <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs flex items-center justify-between">
            <div className="flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{errorMessage}</span>
            </div>
            <button onClick={() => setErrorMessage(null)} className="text-white">✕</button>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-6">
          {/* 1. Asosiy ma'lumotlar */}
          <Card className="border-[rgba(255,255,255,0.06)] bg-[#111827]">
            <CardHeader>
              <CardTitle className="text-base font-bold text-white flex items-center gap-2">
                <Shield className="w-4 h-4 text-[#00E5FF]" /> 1. Asosiy Ma'lumotlar
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-300">
                  Kurs nomi <span className="text-rose-400">*</span>
                </label>
                <Input
                  value={title}
                  onChange={(e) => handleTitleChange(e.target.value)}
                  placeholder="Masalan: SOC Analyst Fundamentals"
                  required
                  className="bg-slate-900 border-slate-800 text-white"
                />
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-300">
                  URL Slug (avtomatik yaratiladi) <span className="text-rose-400">*</span>
                </label>
                <Input
                  value={slug}
                  onChange={(e) => setSlug(e.target.value)}
                  placeholder="soc-analyst-fundamentals"
                  required
                  className="bg-slate-900 border-slate-800 text-slate-300 font-mono text-xs"
                />
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-300">
                  Qisqacha tavsif <span className="text-rose-400">*</span>
                </label>
                <textarea
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  rows={4}
                  placeholder="Ushbu kurs kimlar uchun, qanday bilimlar beriladi va qanday ko'nikmalar shakllanadi..."
                  required
                  className="w-full px-3.5 py-2.5 rounded-xl bg-slate-900 border border-slate-800 text-xs md:text-sm text-white placeholder:text-slate-500 focus:outline-none focus:border-[#00E5FF]"
                />
              </div>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 pt-2">
                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-slate-300">Yo'nalish (Kategoriya)</label>
                  <select
                    value={category}
                    onChange={(e) => setCategory(e.target.value)}
                    className="w-full px-3 py-2.5 rounded-xl bg-slate-900 border border-slate-800 text-xs text-white focus:outline-none focus:border-[#00E5FF]"
                  >
                    <option value="SOC">SOC Analyst</option>
                    <option value="Pentest">Penetration Testing</option>
                    <option value="Network Security">Tarmoq Xavfsizligi</option>
                    <option value="Linux">Linux Administration</option>
                    <option value="Incident Response">Incident Response</option>
                  </select>
                </div>

                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-slate-300">Qiyinlik darajasi</label>
                  <select
                    value={difficulty}
                    onChange={(e) => setDifficulty(e.target.value)}
                    className="w-full px-3 py-2.5 rounded-xl bg-slate-900 border border-slate-800 text-xs text-white focus:outline-none focus:border-[#00E5FF]"
                  >
                    <option value="beginner">Boshlang'ich</option>
                    <option value="intermediate">O'rta</option>
                    <option value="advanced">Murakkab</option>
                  </select>
                </div>

                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-slate-300">Taxminiy soat</label>
                  <Input
                    type="number"
                    min={1}
                    value={estimatedHours}
                    onChange={(e) => setEstimatedHours(Number(e.target.value))}
                    className="bg-slate-900 border-slate-800 text-white text-xs"
                  />
                </div>
              </div>
            </CardContent>
          </Card>

          {/* 2. Narx va Ruxsat Sozlamalari */}
          <Card className="border-[rgba(255,255,255,0.06)] bg-[#111827]">
            <CardHeader>
              <CardTitle className="text-base font-bold text-white flex items-center gap-2">
                <Layers className="w-4 h-4 text-[#8B5CF6]" /> 2. Narx va Bepul Preview Sozlamalari
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-slate-300">Kurs turi</label>
                  <select
                    value={accessType}
                    onChange={(e) => setAccessType(e.target.value as "free" | "paid")}
                    className="w-full px-3 py-2.5 rounded-xl bg-slate-900 border border-slate-800 text-xs text-white focus:outline-none focus:border-[#00E5FF]"
                  >
                    <option value="free">Bepul (Free)</option>
                    <option value="paid">Pullik (Paid)</option>
                  </select>
                </div>

                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-slate-300">Narx (UZS)</label>
                  <Input
                    type="number"
                    min={0}
                    step={10000}
                    disabled={accessType === "free"}
                    value={price}
                    onChange={(e) => setPrice(Number(e.target.value))}
                    placeholder="Masalan: 350000"
                    className="bg-slate-900 border-slate-800 text-white text-xs"
                  />
                </div>

                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-slate-300">
                    Bepul Preview Darslar Soni
                  </label>
                  <Input
                    type="number"
                    min={0}
                    max={20}
                    value={freePreviewCount}
                    onChange={(e) => setFreePreviewCount(Number(e.target.value))}
                    className="bg-slate-900 border-slate-800 text-white text-xs"
                  />
                  <p className="text-[10px] text-slate-400">
                    O'quvchi ro'yxatdan o'tmasdan ham ko'rishi mumkin bo'lgan dastlabki darslar soni.
                  </p>
                </div>
              </div>
            </CardContent>
          </Card>

          {/* 3. Nimalarni o'rganasiz (Learning Objectives) */}
          <Card className="border-[rgba(255,255,255,0.06)] bg-[#111827]">
            <CardHeader>
              <CardTitle className="text-base font-bold text-white flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-400" /> 3. Nimalarni O'rganasiz?
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex items-center gap-2">
                <Input
                  value={newObjective}
                  onChange={(e) => setNewObjective(e.target.value)}
                  placeholder="Yangi o'rganish maqsadi qo'shish..."
                  className="bg-slate-900 border-slate-800 text-xs text-white"
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      e.preventDefault();
                      handleAddObjective();
                    }
                  }}
                />
                <Button
                  type="button"
                  variant="secondary"
                  onClick={handleAddObjective}
                  className="text-xs gap-1 border-slate-700"
                >
                  <Plus className="w-3.5 h-3.5" /> Qo'shish
                </Button>
              </div>

              <div className="space-y-2">
                {objectives.map((obj, i) => (
                  <div
                    key={i}
                    className="flex items-center justify-between p-2.5 rounded-xl bg-slate-900/60 border border-slate-800 text-xs text-slate-200"
                  >
                    <div className="flex items-center gap-2">
                      <span className="text-[#00E5FF] font-bold">✓</span>
                      <span>{obj}</span>
                    </div>
                    <button
                      type="button"
                      onClick={() => handleRemoveObjective(i)}
                      className="text-slate-500 hover:text-rose-400 p-1"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>

          {/* 4. Muqova rasmi va Chop etish */}
          <Card className="border-[rgba(255,255,255,0.06)] bg-[#111827]">
            <CardHeader>
              <CardTitle className="text-base font-bold text-white flex items-center gap-2">
                <Upload className="w-4 h-4 text-amber-400" /> 4. Muqova Rasmi va Nashr Holati
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-2">
                <label className="text-xs font-semibold text-slate-300">
                  Kurs muqovasi (Thumbnail)
                </label>
                <div className="flex items-center gap-4">
                  <input
                    type="file"
                    accept="image/png,image/jpeg,image/webp"
                    onChange={handleImageUpload}
                    className="text-xs text-slate-400 file:mr-3 file:py-2 file:px-4 file:rounded-xl file:border-0 file:text-xs file:font-semibold file:bg-slate-800 file:text-white hover:file:bg-slate-700 cursor-pointer"
                  />
                  {uploadingImage && <LoadingSpinner size="sm" />}
                </div>
                {coverImageUrl && (
                  <div className="text-xs text-emerald-400 font-mono mt-1">
                    Yuklangan rasm: {coverImageUrl}
                  </div>
                )}
              </div>

              <div className="pt-3 border-t border-slate-800 flex items-center gap-3">
                <input
                  type="checkbox"
                  id="publish_check"
                  checked={isPublished}
                  onChange={(e) => setIsPublished(e.target.checked)}
                  className="w-4 h-4 rounded bg-slate-900 border-slate-800 text-[#00E5FF] focus:ring-0"
                />
                <label htmlFor="publish_check" className="text-xs text-white font-medium cursor-pointer">
                  Kursni darhol ommaviy katalogda chop etish (Published)
                </label>
              </div>
            </CardContent>
          </Card>

          {/* Action Buttons */}
          <div className="flex items-center justify-end gap-3 pt-4">
            <Link href="/admin/courses">
              <Button type="button" variant="secondary" className="text-xs">
                Bekor qilish
              </Button>
            </Link>
            <Button
              type="submit"
              disabled={createMutation.isPending}
              className="bg-[#00E5FF] text-black font-bold hover:bg-[#00E5FF]/90 text-xs px-6 h-10 shadow-lg shadow-[#00E5FF20]"
            >
              {createMutation.isPending ? (
                <LoadingSpinner size="sm" />
              ) : (
                "Kursni saqlash va yaratish"
              )}
            </Button>
          </div>
        </form>
      </div>
    </ProtectedRoute>
  );
}
