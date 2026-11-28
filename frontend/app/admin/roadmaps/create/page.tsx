"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import { createRoadmapApi } from "@/lib/api";
import { ProtectedRoute } from "@/components/auth/protected-route";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { LoadingSpinner } from "@/components/ui/loading";
import {
  ArrowLeft,
  Compass,
  Plus,
  Trash2,
  Sparkles,
  Shield,
  Layers,
  CheckCircle2,
  AlertCircle,
} from "lucide-react";

export default function CreateRoadmapPage() {
  const router = useRouter();
  const { accessToken } = useAuth();
  const queryClient = useQueryClient();

  const [title, setTitle] = useState("");
  const [slug, setSlug] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState("SOC Analyst");
  const [difficulty, setDifficulty] = useState("beginner");
  const [estimatedHours, setEstimatedHours] = useState(40);
  const [requiredKnowledge, setRequiredKnowledge] = useState("Asosiy kompyuter va internet tushunchalari");
  const [objectives, setObjectives] = useState<string[]>([
    "Kiberxavfsizlik asoslari va tarmoq xavfsizligini tushunish",
    "Real xavf-xatarlarni tahlil qilish va bartaraf etish",
  ]);
  const [newObjective, setNewObjective] = useState("");
  const [skills, setSkills] = useState<string[]>(["Linux", "Networking", "Log Analysis"]);
  const [newSkill, setNewSkill] = useState("");
  const [isPublished, setIsPublished] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleTitleChange = (val: string) => {
    setTitle(val);
    const generated = val
      .toLowerCase()
      .trim()
      .replace(/[^\w\s-]/g, "")
      .replace(/[\s_-]+/g, "-")
      .replace(/^-+|-+$/g, "");
    setSlug(generated);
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

  const handleAddSkill = () => {
    if (newSkill.trim()) {
      setSkills([...skills, newSkill.trim()]);
      setNewSkill("");
    }
  };

  const handleRemoveSkill = (index: number) => {
    setSkills(skills.filter((_, i) => i !== index));
  };

  const createMutation = useMutation({
    mutationFn: () =>
      createRoadmapApi(
        {
          title: title.trim(),
          slug: slug.trim(),
          description: description.trim(),
          category,
          difficulty,
          estimated_hours: Number(estimatedHours),
          required_knowledge: requiredKnowledge.trim(),
          learning_objectives: objectives,
          skills_to_acquire: skills,
          is_published: isPublished,
        },
        accessToken!
      ),
    onSuccess: (roadmap) => {
      queryClient.invalidateQueries({ queryKey: ["admin-roadmaps"] });
      queryClient.invalidateQueries({ queryKey: ["roadmaps-catalog"] });
      router.push(`/admin/roadmaps/${roadmap.id}/edit`);
    },
    onError: (err: any) => {
      setErrorMessage(err.message || "Roadmap yaratishda xatolik yuz berdi");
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
        <div>
          <Link
            href="/admin/roadmaps"
            className="inline-flex items-center gap-2 text-xs font-medium text-slate-400 hover:text-[#00E5FF] transition-colors"
          >
            <ArrowLeft className="w-3.5 h-3.5" /> Roadmaplar boshqaruviga qaytish
          </Link>
        </div>

        <div className="border-b border-slate-800 pb-5">
          <Badge variant="cyan" className="font-mono text-xs mb-2">
            Roadmap Arxitektori
          </Badge>
          <h1 className="text-2xl md:text-3xl font-extrabold text-white tracking-tight">
            Yangi Kasbiy Roadmap Yaratish
          </h1>
          <p className="text-xs md:text-sm text-slate-400">
            Yo'nalish xaritasi parametrlarini belgilang, saqlagandan so'ng bosqichlar va mavzularni qo'shishingiz mumkin bo'ladi.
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
          <Card className="border-[rgba(255,255,255,0.06)] bg-[#111827]">
            <CardHeader>
              <CardTitle className="text-base font-bold text-white flex items-center gap-2">
                <Compass className="w-4 h-4 text-[#00E5FF]" /> 1. Asosiy Ma'lumotlar
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-300">
                  Roadmap nomi <span className="text-rose-400">*</span>
                </label>
                <Input
                  value={title}
                  onChange={(e) => handleTitleChange(e.target.value)}
                  placeholder="Masalan: SOC Analyst Career Path"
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
                  placeholder="soc-analyst-career-path"
                  required
                  className="bg-slate-900 border-slate-800 text-slate-300 font-mono text-xs"
                />
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-300">
                  Tavsif <span className="text-rose-400">*</span>
                </label>
                <textarea
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  rows={4}
                  placeholder="Ushbu kasbiy yo'l xaritasi qanday mutaxassis yetishtirishga mo'ljallangan..."
                  required
                  className="w-full px-3.5 py-2.5 rounded-xl bg-slate-900 border border-slate-800 text-xs md:text-sm text-white placeholder:text-slate-500 focus:outline-none focus:border-[#00E5FF]"
                />
              </div>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 pt-2">
                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-slate-300">Kategoriya</label>
                  <select
                    value={category}
                    onChange={(e) => setCategory(e.target.value)}
                    className="w-full px-3 py-2.5 rounded-xl bg-slate-900 border border-slate-800 text-xs text-white focus:outline-none focus:border-[#00E5FF]"
                  >
                    <option value="SOC Analyst">SOC Analyst</option>
                    <option value="Penetration Tester">Penetration Tester</option>
                    <option value="Network Security">Network Security</option>
                    <option value="Web Application Security">Web Security</option>
                    <option value="Security Engineer">Security Engineer</option>
                    <option value="DFIR">DFIR & Incident Response</option>
                    <option value="Cloud Security">Cloud Security</option>
                    <option value="Malware Analyst">Malware Analyst</option>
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

              <div className="space-y-1.5 pt-2">
                <label className="text-xs font-semibold text-slate-300">
                  Talab qilinadigan boshlang'ich bilimlar (Prerequisites)
                </label>
                <Input
                  value={requiredKnowledge}
                  onChange={(e) => setRequiredKnowledge(e.target.value)}
                  placeholder="Masalan: Linux buyruqlari va tarmoq asoslari"
                  className="bg-slate-900 border-slate-800 text-white text-xs"
                />
              </div>
            </CardContent>
          </Card>

          {/* Objectives and Skills */}
          <Card className="border-[rgba(255,255,255,0.06)] bg-[#111827]">
            <CardHeader>
              <CardTitle className="text-base font-bold text-white flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-[#8B5CF6]" /> 2. Maqsadlar va Ko'nikmalar
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-5">
              {/* Objectives */}
              <div className="space-y-3">
                <label className="text-xs font-semibold text-slate-300">Asosiy maqsadlar</label>
                <div className="flex items-center gap-2">
                  <Input
                    value={newObjective}
                    onChange={(e) => setNewObjective(e.target.value)}
                    placeholder="Yangi maqsad qo'shish..."
                    className="bg-slate-900 border-slate-800 text-xs text-white"
                    onKeyDown={(e) => {
                      if (e.key === "Enter") {
                        e.preventDefault();
                        handleAddObjective();
                      }
                    }}
                  />
                  <Button type="button" variant="secondary" onClick={handleAddObjective} className="text-xs gap-1 border-slate-700">
                    <Plus className="w-3.5 h-3.5" /> Qo'shish
                  </Button>
                </div>
                <div className="space-y-1.5">
                  {objectives.map((obj, i) => (
                    <div key={i} className="flex items-center justify-between p-2 rounded-xl bg-slate-900/60 border border-slate-800 text-xs text-slate-200">
                      <span>✓ {obj}</span>
                      <button type="button" onClick={() => handleRemoveObjective(i)} className="text-slate-500 hover:text-rose-400 p-1">
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  ))}
                </div>
              </div>

              {/* Skills */}
              <div className="space-y-3 pt-3 border-t border-slate-800">
                <label className="text-xs font-semibold text-slate-300">Shakllanadigan ko'nikmalar (Skills)</label>
                <div className="flex items-center gap-2">
                  <Input
                    value={newSkill}
                    onChange={(e) => setNewSkill(e.target.value)}
                    placeholder="Masalan: Splunk, Wireshark, Suricata..."
                    className="bg-slate-900 border-slate-800 text-xs text-white"
                    onKeyDown={(e) => {
                      if (e.key === "Enter") {
                        e.preventDefault();
                        handleAddSkill();
                      }
                    }}
                  />
                  <Button type="button" variant="secondary" onClick={handleAddSkill} className="text-xs gap-1 border-slate-700">
                    <Plus className="w-3.5 h-3.5" /> Qo'shish
                  </Button>
                </div>
                <div className="flex flex-wrap gap-2">
                  {skills.map((skill, i) => (
                    <span key={i} className="px-3 py-1 rounded-xl bg-slate-900 border border-slate-800 text-xs text-cyan-300 flex items-center gap-1.5">
                      {skill}
                      <button type="button" onClick={() => handleRemoveSkill(i)} className="text-slate-500 hover:text-rose-400">
                        ✕
                      </button>
                    </span>
                  ))}
                </div>
              </div>

              <div className="pt-3 border-t border-slate-800 flex items-center gap-3">
                <input
                  type="checkbox"
                  id="pub_check"
                  checked={isPublished}
                  onChange={(e) => setIsPublished(e.target.checked)}
                  className="w-4 h-4 rounded bg-slate-900 border-slate-800 text-[#00E5FF] focus:ring-0"
                />
                <label htmlFor="pub_check" className="text-xs text-white font-medium cursor-pointer">
                  Roadmapni darhol ommaviy ko'rinadigan qilib chop etish (Published)
                </label>
              </div>
            </CardContent>
          </Card>

          <div className="flex items-center justify-end gap-3 pt-4">
            <Link href="/admin/roadmaps">
              <Button type="button" variant="secondary" className="text-xs">
                Bekor qilish
              </Button>
            </Link>
            <Button
              type="submit"
              disabled={createMutation.isPending}
              className="bg-[#00E5FF] text-black font-bold hover:bg-[#00E5FF]/90 text-xs px-6 h-10 shadow-lg shadow-[#00E5FF20]"
            >
              {createMutation.isPending ? <LoadingSpinner size="sm" /> : "Saqlash va bosqichlar qo'shish"}
            </Button>
          </div>
        </form>
      </div>
    </ProtectedRoute>
  );
}
