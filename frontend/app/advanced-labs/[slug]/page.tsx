"use client";

import React, { useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import {
  fetchAdvancedLabDetail,
  startAdvancedLabApi,
  submitAdvancedLabFlagApi,
  unlockAdvancedLabHintApi,
  AdvancedLabDetailItem,
} from "@/lib/api";
import { ADVANCED_LABS_I18N, Locale } from "@/lib/advanced-labs-i18n";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { LoadingSpinner } from "@/components/ui/loading";
import {
  ArrowLeft,
  Play,
  Lock,
  CheckCircle2,
  Flag,
  Lightbulb,
  Award,
  AlertTriangle,
  ShieldCheck,
  ShieldAlert,
} from "lucide-react";

export default function AdvancedLabWorkspacePage() {
  const params = useParams();
  const slug = params.slug as string;
  const queryClient = useQueryClient();
  const { accessToken } = useAuth();

  const [locale, setLocale] = useState<Locale>("uz");
  const [selectedStageIdx, setSelectedStageIdx] = useState<number>(0);
  const [flagInputs, setFlagInputs] = useState<Record<string, string>>({});
  const [taskFeedback, setTaskFeedback] = useState<
    Record<string, { correct: boolean; message: string }>
  >({});
  const [envStatusMsg, setEnvStatusMsg] = useState<{
    status: string;
    message: string;
    isSimulated: boolean;
  } | null>(null);

  const t = ADVANCED_LABS_I18N[locale];

  const { data: lab, isLoading, isError } = useQuery<AdvancedLabDetailItem>({
    queryKey: ["advanced-lab-detail", slug, accessToken],
    queryFn: () => fetchAdvancedLabDetail(slug, accessToken),
    enabled: !!slug,
  });

  const startMutation = useMutation({
    mutationFn: () =>
      lab ? startAdvancedLabApi(lab.id, accessToken) : Promise.reject(),
    onSuccess: (res) => {
      setEnvStatusMsg({
        status: res.execution_status,
        message: res.message,
        isSimulated: res.is_simulated,
      });
      queryClient.invalidateQueries({ queryKey: ["advanced-lab-detail", slug] });
    },
    onError: (err: any) => {
      setEnvStatusMsg({
        status: "ERROR",
        message: err.message || "Xatolik yuz berdi",
        isSimulated: false,
      });
    },
  });

  const submitFlagMutation = useMutation({
    mutationFn: (payload: { taskId: string; flag: string }) =>
      lab
        ? submitAdvancedLabFlagApi(lab.id, payload.taskId, payload.flag, accessToken)
        : Promise.reject(),
    onSuccess: (res, vars) => {
      setTaskFeedback((prev) => ({
        ...prev,
        [vars.taskId]: { correct: res.correct, message: res.message },
      }));
      if (res.correct) {
        setFlagInputs((prev) => ({ ...prev, [vars.taskId]: "" }));
      }
      queryClient.invalidateQueries({ queryKey: ["advanced-lab-detail", slug] });
    },
    onError: (err: any, vars) => {
      setTaskFeedback((prev) => ({
        ...prev,
        [vars.taskId]: { correct: false, message: err.message || "Xatolik" },
      }));
    },
  });

  const unlockHintMutation = useMutation({
    mutationFn: (hintId: string) =>
      lab ? unlockAdvancedLabHintApi(lab.id, hintId, accessToken) : Promise.reject(),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["advanced-lab-detail", slug] });
    },
  });

  if (isLoading) {
    return (
      <div className="flex justify-center items-center min-h-[60vh]">
        <LoadingSpinner />
      </div>
    );
  }

  if (isError || !lab) {
    return (
      <div className="text-center py-20 space-y-4">
        <h2 className="text-xl text-red-400 font-semibold">
          Laboratoriya topilmadi
        </h2>
        <Link href="/advanced-labs">
          <Button>Katalogga qaytish</Button>
        </Link>
      </div>
    );
  }

  const activeStage = lab.stages[selectedStageIdx] || lab.stages[0];

  return (
    <div className="max-w-7xl mx-auto px-4 py-8 space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-4 border-b border-[#1E293B]">
        <div className="flex items-center gap-3">
          <Link
            href="/advanced-labs"
            className="p-2 rounded-lg bg-[#0F172A] border border-[#1E293B] text-gray-400 hover:text-white"
          >
            <ArrowLeft className="w-5 h-5" />
          </Link>
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <h1 className="text-2xl font-bold text-white">{lab.title}</h1>
              <Badge variant="cyan" className="font-mono text-xs">
                {t[`cat_${lab.category}`] || lab.category}
              </Badge>
              <Badge className="bg-[#111827] text-gray-300 border border-[#1E293B] text-xs font-mono uppercase">
                {lab.difficulty}
              </Badge>
            </div>
            <p className="text-xs text-gray-400 mt-1">{lab.description}</p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <div className="flex items-center gap-1 bg-[#0B1220] p-1 rounded-lg border border-[#1E293B]">
            {(["uz", "ru", "en"] as Locale[]).map((lang) => (
              <button
                key={lang}
                onClick={() => setLocale(lang)}
                className={`px-2 py-0.5 rounded text-[11px] font-mono uppercase ${
                  locale === lang
                    ? "bg-[#00E5FF] text-black font-bold"
                    : "text-gray-400 hover:text-white"
                }`}
              >
                {lang}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-2 bg-[#0F172A] border border-[#1E293B] px-3 py-1.5 rounded-lg">
            <Award className="w-4 h-4 text-[#22C55E]" />
            <span className="text-sm font-mono font-bold text-white">
              {lab.user_score} / {lab.max_score}
            </span>
          </div>
        </div>
      </div>

      {/* Completion Banner */}
      {lab.user_status === "completed" && (
        <div className="p-4 rounded-xl bg-emerald-950/50 border border-emerald-500/40 flex items-center justify-between">
          <div className="flex items-center gap-3 text-emerald-300">
            <CheckCircle2 className="w-6 h-6 text-emerald-400" />
            <div>
              <h3 className="font-bold text-sm">{t.resultTitle}: {t.completed}!</h3>
              <p className="text-xs text-emerald-200/80">
                {t.score}: {lab.user_score} / {lab.max_score}
              </p>
            </div>
          </div>
        </div>
      )}

      {/* Scenario & Environment Control */}
      <Card className="bg-[#0F172A] border-[#1E293B]">
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle className="text-base text-white">{t.scenario}</CardTitle>
          <Button
            onClick={() => startMutation.mutate()}
            disabled={startMutation.isPending || !accessToken}
            className="bg-[#00E5FF] hover:bg-[#00E5FF]/80 text-black font-semibold text-xs gap-2"
          >
            <Play className="w-3.5 h-3.5" />
            {t.startEnv} ({lab.environment_type.toUpperCase()})
          </Button>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-xs text-gray-300 leading-relaxed whitespace-pre-line">
            {lab.scenario}
          </p>

          {envStatusMsg && (
            <div
              className={`p-3 rounded-lg border text-xs flex items-center gap-2 ${
                envStatusMsg.status === "UNAVAILABLE" || envStatusMsg.status === "ERROR"
                  ? "bg-amber-950/40 border-amber-700/50 text-amber-300"
                  : "bg-emerald-950/40 border-emerald-700/50 text-emerald-300"
              }`}
            >
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span>
                <strong>[{envStatusMsg.status}]</strong> {envStatusMsg.message}
              </span>
            </div>
          )}

          {lab.learning_objectives.length > 0 && (
            <div className="pt-2 border-t border-[#1E293B]">
              <h4 className="text-xs font-semibold text-gray-300 mb-1.5">
                {t.objectives}:
              </h4>
              <ul className="list-disc list-inside text-xs text-gray-400 space-y-1">
                {lab.learning_objectives.map((obj, idx) => (
                  <li key={idx}>{obj}</li>
                ))}
              </ul>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Main Grid: Stage Sidebar + Active Stage Tasks */}
      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        {/* Stage Progression Navigation */}
        <div className="space-y-2">
          <h3 className="text-xs font-mono uppercase text-gray-400 px-1">
            {t.stages}
          </h3>
          {lab.stages.map((st, idx) => (
            <button
              key={st.id}
              onClick={() => st.is_unlocked && setSelectedStageIdx(idx)}
              disabled={!st.is_unlocked}
              className={`w-full text-left p-3.5 rounded-xl border transition-all flex items-center justify-between ${
                selectedStageIdx === idx
                  ? "bg-[#00E5FF]/10 border-[#00E5FF]/50 text-white"
                  : st.is_unlocked
                  ? "bg-[#0F172A] border-[#1E293B] text-gray-300 hover:border-gray-700"
                  : "bg-[#0B1220] border-[#1E293B] text-gray-600 cursor-not-allowed"
              }`}
            >
              <div className="min-w-0 pr-2">
                <div className="text-[10px] font-mono text-gray-400">
                  Stage {st.order_index}
                </div>
                <div className="text-xs font-semibold truncate">{st.title}</div>
              </div>
              {st.is_completed ? (
                <CheckCircle2 className="w-4 h-4 text-[#22C55E] shrink-0" />
              ) : !st.is_unlocked ? (
                <Lock className="w-4 h-4 text-gray-600 shrink-0" />
              ) : null}
            </button>
          ))}
        </div>

        {/* Active Stage Tasks */}
        <div className="lg:col-span-3 space-y-4">
          {activeStage && (
            <>
              <div className="bg-[#0F172A] border border-[#1E293B] rounded-xl p-5 space-y-1">
                <h2 className="text-lg font-bold text-white">
                  Stage {activeStage.order_index}: {activeStage.title}
                </h2>
                <p className="text-xs text-gray-400">{activeStage.description}</p>
              </div>

              {activeStage.tasks.map((task) => {
                const fb = taskFeedback[task.id];
                return (
                  <Card
                    key={task.id}
                    className="bg-[#0F172A] border-[#1E293B]"
                  >
                    <CardHeader className="flex flex-row items-center justify-between pb-2">
                      <CardTitle className="text-sm text-white flex items-center gap-2">
                        <Flag className="w-4 h-4 text-[#00E5FF]" />
                        {task.title}
                      </CardTitle>
                      <div className="flex items-center gap-2">
                        <Badge className="bg-[#111827] text-[#22C55E] border border-[#1E293B] font-mono text-xs">
                          +{task.points} pts
                        </Badge>
                        {task.is_completed && (
                          <Badge className="bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 text-xs">
                            {t.completed}
                          </Badge>
                        )}
                      </div>
                    </CardHeader>
                    <CardContent className="space-y-4">
                      <p className="text-xs text-gray-300 leading-relaxed">
                        {task.description}
                      </p>

                      {/* Progressive Hints */}
                      {task.hints.length > 0 && (
                        <div className="space-y-2 pt-2 border-t border-[#1E293B]">
                          {task.hints.map((hint) => (
                            <div
                              key={hint.id}
                              className="p-3 bg-[#111827] rounded-lg border border-[#1E293B] flex items-center justify-between gap-3"
                            >
                              {hint.is_unlocked && hint.content ? (
                                <p className="text-xs text-yellow-300/90 flex items-center gap-2">
                                  <Lightbulb className="w-4 h-4 text-yellow-400 shrink-0" />
                                  {hint.content}
                                </p>
                              ) : (
                                <>
                                  <span className="text-xs text-gray-400 flex items-center gap-2">
                                    <Lightbulb className="w-4 h-4 text-gray-500" />
                                    Hint #{hint.order_index} ({t.hintPenalty}: -{hint.point_penalty} pts)
                                  </span>
                                  <Button
                                    size="sm"
                                    variant="outline"
                                    disabled={!hint.is_available || unlockHintMutation.isPending || !accessToken}
                                    onClick={() => unlockHintMutation.mutate(hint.id)}
                                    className="text-xs border-[#1E293B] text-yellow-400 hover:border-yellow-500/50"
                                  >
                                    {t.unlockHint}
                                  </Button>
                                </>
                              )}
                            </div>
                          ))}
                        </div>
                      )}

                      {/* Flag Submission */}
                      {!task.is_completed && (
                        <div className="flex gap-2 pt-2">
                          <input
                            type="text"
                            value={flagInputs[task.id] || ""}
                            onChange={(e) =>
                              setFlagInputs((prev) => ({
                                ...prev,
                                [task.id]: e.target.value,
                              }))
                            }
                            placeholder={task.flag_format_hint || t.flagPlaceholder}
                            className="flex-1 bg-[#111827] border border-[#1E293B] rounded-lg px-3 py-2 text-xs font-mono text-white focus:outline-none focus:border-[#00E5FF]"
                          />
                          <Button
                            disabled={
                              !(flagInputs[task.id] || "").trim() ||
                              submitFlagMutation.isPending ||
                              !accessToken
                            }
                            onClick={() =>
                              submitFlagMutation.mutate({
                                taskId: task.id,
                                flag: flagInputs[task.id] || "",
                              })
                            }
                            className="bg-[#22C55E] hover:bg-[#22C55E]/80 text-black font-semibold text-xs px-4"
                          >
                            {t.submitFlag}
                          </Button>
                        </div>
                      )}

                      {fb && (
                        <div
                          className={`p-3 rounded-lg text-xs flex items-center gap-2 ${
                            fb.correct
                              ? "bg-green-950/40 border border-green-800 text-green-300"
                              : "bg-red-950/40 border border-red-800 text-red-300"
                          }`}
                        >
                          {fb.correct ? (
                            <ShieldCheck className="w-4 h-4 text-green-400" />
                          ) : (
                            <ShieldAlert className="w-4 h-4 text-red-400" />
                          )}
                          <span>{fb.message}</span>
                        </div>
                      )}
                    </CardContent>
                  </Card>
                );
              })}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
