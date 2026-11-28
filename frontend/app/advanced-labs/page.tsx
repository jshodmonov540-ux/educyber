"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import { fetchAdvancedLabs, AdvancedLabSummaryItem } from "@/lib/api";
import { ADVANCED_LABS_I18N, Locale } from "@/lib/advanced-labs-i18n";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { LoadingSpinner } from "@/components/ui/loading";
import {
  Shield,
  Search,
  Clock,
  Award,
  ArrowRight,
  Network,
  Globe,
  Terminal,
  FileSearch,
  Eye,
  Server,
} from "lucide-react";

const CATEGORIES = [
  "network_security",
  "web_security",
  "linux_security",
  "digital_forensics",
  "osint",
  "active_directory",
];

export default function AdvancedLabsCatalogPage() {
  const { accessToken } = useAuth();
  const [locale, setLocale] = useState<Locale>("uz");
  const [category, setCategory] = useState<string>("");
  const [difficulty, setDifficulty] = useState<string>("");
  const [search, setSearch] = useState<string>("");

  const t = ADVANCED_LABS_I18N[locale];

  const { data: labs, isLoading } = useQuery<AdvancedLabSummaryItem[]>({
    queryKey: ["advanced-labs", category, difficulty, search, accessToken],
    queryFn: () =>
      fetchAdvancedLabs({
        category: category || undefined,
        difficulty: difficulty || undefined,
        search: search.trim() || undefined,
        accessToken,
      }),
  });

  const getCategoryIcon = (cat: string) => {
    switch (cat) {
      case "network_security":
        return Network;
      case "web_security":
        return Globe;
      case "linux_security":
        return Terminal;
      case "digital_forensics":
        return FileSearch;
      case "osint":
        return Eye;
      case "active_directory":
        return Server;
      default:
        return Shield;
    }
  };

  return (
    <div className="max-w-7xl mx-auto space-y-8 pb-16 px-4 pt-6">
      {/* Hero Header */}
      <div className="relative overflow-hidden rounded-3xl bg-gradient-to-b from-[#111827] to-[#0B1220] border border-[rgba(255,255,255,0.08)] p-8 md:p-10">
        <div className="flex flex-col md:flex-row md:items-start justify-between gap-4">
          <div className="max-w-2xl space-y-3">
            <Badge variant="cyan" className="font-mono text-xs">
              Phase 9 • Advanced Practical Labs
            </Badge>
            <h1 className="text-3xl md:text-4xl font-black text-white tracking-tight">
              {t.pageTitle}
            </h1>
            <p className="text-sm text-gray-300 leading-relaxed">{t.pageSubtitle}</p>
          </div>

          {/* Language Switcher (UZ / RU / EN) */}
          <div className="flex items-center gap-1.5 bg-[#0B1220] p-1 rounded-xl border border-[#1E293B] self-start">
            {(["uz", "ru", "en"] as Locale[]).map((lang) => (
              <button
                key={lang}
                onClick={() => setLocale(lang)}
                className={`px-3 py-1 rounded-lg text-xs font-mono uppercase transition-all ${
                  locale === lang
                    ? "bg-[#00E5FF] text-black font-bold"
                    : "text-gray-400 hover:text-white"
                }`}
              >
                {lang}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Category Pills */}
      <div className="flex flex-wrap gap-2">
        <button
          onClick={() => setCategory("")}
          className={`px-3.5 py-2 rounded-xl text-xs font-semibold border transition-all ${
            category === ""
              ? "bg-[#00E5FF]/15 text-[#00E5FF] border-[#00E5FF]/40"
              : "bg-[#111827] text-gray-400 border-[#1E293B] hover:text-white"
          }`}
        >
          {t.allCategories}
        </button>
        {CATEGORIES.map((cat) => {
          const Icon = getCategoryIcon(cat);
          return (
            <button
              key={cat}
              onClick={() => setCategory(cat)}
              className={`flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold border transition-all ${
                category === cat
                  ? "bg-[#00E5FF]/15 text-[#00E5FF] border-[#00E5FF]/40"
                  : "bg-[#111827] text-gray-400 border-[#1E293B] hover:text-white"
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              {t[`cat_${cat}`] || cat}
            </button>
          );
        })}
      </div>

      {/* Search & Difficulty Filter */}
      <div className="flex flex-wrap items-center gap-3 bg-[#111827] border border-[#1E293B] p-4 rounded-2xl">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400" />
          <input
            type="text"
            placeholder={t.searchPlaceholder}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full bg-[#0B1220] border border-[#1E293B] rounded-xl pl-10 pr-4 py-2.5 text-xs text-white placeholder-gray-500 focus:outline-none focus:border-[#00E5FF]"
          />
        </div>

        <select
          value={difficulty}
          onChange={(e) => setDifficulty(e.target.value)}
          className="bg-[#0B1220] border border-[#1E293B] rounded-xl px-3 py-2.5 text-xs text-gray-300 focus:outline-none focus:border-[#00E5FF]"
        >
          <option value="">{t.allDifficulties}</option>
          <option value="beginner">Beginner</option>
          <option value="easy">Easy</option>
          <option value="medium">Medium</option>
          <option value="hard">Hard</option>
          <option value="insane">Insane</option>
        </select>
      </div>

      {/* Labs Grid */}
      {isLoading ? (
        <div className="flex justify-center py-16">
          <LoadingSpinner />
        </div>
      ) : labs && labs.length > 0 ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {labs.map((lab) => {
            const Icon = getCategoryIcon(lab.category);
            return (
              <Card
                key={lab.id}
                className="bg-[#0F172A] border-[#1E293B] hover:border-[#00E5FF]/40 transition-all flex flex-col justify-between"
              >
                <CardHeader className="space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <Badge className="bg-[#111827] text-[#00E5FF] border border-[#1E293B] text-[10px] font-mono flex items-center gap-1">
                      <Icon className="w-3 h-3" />
                      {t[`cat_${lab.category}`] || lab.category}
                    </Badge>
                    <Badge className="bg-[#111827] text-gray-300 border border-[#1E293B] text-[10px] font-mono uppercase">
                      {lab.difficulty}
                    </Badge>
                  </div>
                  <CardTitle className="text-lg text-white leading-snug">
                    {lab.title}
                  </CardTitle>
                </CardHeader>

                <CardContent className="space-y-4">
                  <p className="text-xs text-gray-400 line-clamp-3 leading-relaxed">
                    {lab.description}
                  </p>

                  <div className="flex items-center justify-between text-xs text-gray-400 pt-2 border-t border-[#1E293B]">
                    <span className="flex items-center gap-1">
                      <Clock className="w-3.5 h-3.5 text-[#00E5FF]" />
                      {lab.estimated_minutes} min
                    </span>
                    <span className="flex items-center gap-1 font-mono text-[#22C55E]">
                      <Award className="w-3.5 h-3.5" />
                      {lab.user_score}/{lab.max_score}
                    </span>
                  </div>

                  <Link href={`/advanced-labs/${lab.slug}`} className="block">
                    <Button className="w-full bg-[#00E5FF] hover:bg-[#00E5FF]/80 text-black font-semibold text-xs gap-2">
                      {t.openLab} <ArrowRight className="w-3.5 h-3.5" />
                    </Button>
                  </Link>
                </CardContent>
              </Card>
            );
          })}
        </div>
      ) : (
        <div className="text-center py-16 bg-[#0F172A] rounded-2xl border border-[#1E293B] text-gray-400 text-sm">
          Hozircha bu toifada kengaytirilgan laboratoriyalar mavjud emas.
        </div>
      )}
    </div>
  );
}
