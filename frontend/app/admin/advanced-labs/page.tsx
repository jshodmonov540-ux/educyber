"use client";

import React, { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import {
  adminListAdvancedLabsApi,
  adminCreateAdvancedLabApi,
  adminToggleAdvancedLabStatusApi,
  adminPreviewAdvancedLabApi,
  adminUpdateAdvancedLabApi,
  adminReorderStagesApi,
  AdvancedLabSummaryItem,
  AdvancedLabDetailItem,
} from "@/lib/api";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { LoadingSpinner } from "@/components/ui/loading";
import { Plus, Power, Shield, Eye, ArrowUp, ArrowDown, Edit3, Trash2 } from "lucide-react";

interface HintDraft {
  order_index: number;
  content: string;
  point_penalty: number;
  requires_previous_hint: boolean;
}

interface TaskDraft {
  order_index: number;
  title: string;
  description: string;
  points: number;
  flag: string;
  is_required: boolean;
  hints: HintDraft[];
}

interface StageDraft {
  order_index: number;
  title: string;
  description: string;
  stage_completion_bonus: number;
  requires_previous_stage: boolean;
  tasks: TaskDraft[];
}

export default function AdminAdvancedLabsPage() {
  const queryClient = useQueryClient();
  const { accessToken } = useAuth();

  const [editingLabId, setEditingLabId] = useState<string | null>(null);
  const [title, setTitle] = useState("");
  const [slug, setSlug] = useState("");
  const [category, setCategory] = useState("web_security");
  const [difficulty, setDifficulty] = useState("medium");
  const [envType, setEnvType] = useState("docker");
  const [scenario, setScenario] = useState("");
  const [prerequisitesText, setPrerequisitesText] = useState("HTTP Basics, Linux CLI");
  const [maxScore, setMaxScore] = useState(500);
  const [completionBonus, setCompletionBonus] = useState(50);
  const [maxAttempts, setMaxAttempts] = useState(10);
  const [incorrectPenalty, setIncorrectPenalty] = useState(0);

  const [stages, setStages] = useState<StageDraft[]>([
    {
      order_index: 1,
      title: "Stage 1: Reconnaissance",
      description: "Identify exposed services.",
      stage_completion_bonus: 20,
      requires_previous_stage: true,
      tasks: [
        {
          order_index: 1,
          title: "Identify target service",
          description: "Submit the discovered flag.",
          points: 100,
          flag: "PCA{demo_flag}",
          is_required: true,
          hints: [
            {
              order_index: 1,
              content: "Inspect HTTP response headers.",
              point_penalty: 10,
              requires_previous_hint: true,
            },
          ],
        },
      ],
    },
  ]);

  const [previewLab, setPreviewLab] = useState<AdvancedLabDetailItem | null>(null);
  const [formMsg, setFormMsg] = useState<string | null>(null);

  const { data: labs, isLoading } = useQuery<AdvancedLabSummaryItem[]>({
    queryKey: ["admin-advanced-labs", accessToken],
    queryFn: () =>
      accessToken ? adminListAdvancedLabsApi(accessToken) : Promise.resolve([]),
    enabled: !!accessToken,
  });

  const addStage = () => {
    setStages((prev) => [
      ...prev,
      {
        order_index: prev.length + 1,
        title: `Stage ${prev.length + 1}: Exploitation`,
        description: "Investigate and exploit the target.",
        stage_completion_bonus: 25,
        requires_previous_stage: true,
        tasks: [
          {
            order_index: 1,
            title: "Extract target flag",
            description: "Submit the verified flag.",
            points: 100,
            flag: "PCA{stage_flag}",
            is_required: true,
            hints: [],
          },
        ],
      },
    ]);
  };

  const moveStage = (idx: number, dir: -1 | 1) => {
    const target = idx + dir;
    if (target < 0 || target >= stages.length) return;
    const copy = [...stages];
    const [item] = copy.splice(idx, 1);
    copy.splice(target, 0, item);
    setStages(copy.map((s, i) => ({ ...s, order_index: i + 1 })));
  };

  const addTaskToStage = (stageIdx: number) => {
    setStages((prev) =>
      prev.map((st, i) =>
        i !== stageIdx
          ? st
          : {
              ...st,
              tasks: [
                ...st.tasks,
                {
                  order_index: st.tasks.length + 1,
                  title: `Task ${st.tasks.length + 1}`,
                  description: "Complete this practical task.",
                  points: 100,
                  flag: "PCA{task_flag}",
                  is_required: true,
                  hints: [],
                },
              ],
            }
      )
    );
  };

  const addHintToTask = (stageIdx: number, taskIdx: number) => {
    setStages((prev) =>
      prev.map((st, sI) =>
        sI !== stageIdx
          ? st
          : {
              ...st,
              tasks: st.tasks.map((t, tI) =>
                tI !== taskIdx
                  ? t
                  : {
                      ...t,
                      hints: [
                        ...t.hints,
                        {
                          order_index: t.hints.length + 1,
                          content: "Check service logs or config.",
                          point_penalty: 10,
                          requires_previous_hint: true,
                        },
                      ],
                    }
              ),
            }
      )
    );
  };

  const saveMutation = useMutation({
    mutationFn: async () => {
      if (!accessToken) throw new Error("Token mavjud emas");
      const prereqs = prerequisitesText
        .split(",")
        .map((x) => x.trim())
        .filter(Boolean);

      if (editingLabId) {
        return adminUpdateAdvancedLabApi(
          editingLabId,
          {
            title: title.trim(),
            description: `${title.trim()} — multi-stage practical scenario`,
            scenario: scenario.trim() || "Investigate the isolated target environment.",
            category,
            difficulty,
            environment_type: envType,
            prerequisites: prereqs,
            max_score: maxScore,
            completion_bonus: completionBonus,
            max_flag_attempts_per_task: maxAttempts,
            incorrect_attempt_penalty: incorrectPenalty,
          },
          accessToken
        );
      }

      return adminCreateAdvancedLabApi(
        {
          slug: slug.trim(),
          title: title.trim(),
          description: `${title.trim()} — multi-stage practical scenario`,
          scenario: scenario.trim() || "Investigate the isolated target environment.",
          category,
          difficulty,
          estimated_minutes: 60,
          prerequisites: prereqs,
          environment_type: envType,
          max_score: maxScore,
          completion_bonus: completionBonus,
          max_flag_attempts_per_task: maxAttempts,
          incorrect_attempt_penalty: incorrectPenalty,
          stages,
        },
        accessToken
      );
    },
    onSuccess: () => {
      setEditingLabId(null);
      setTitle("");
      setSlug("");
      setScenario("");
      setFormMsg("Laboratoriya muvaffaqiyatli saqlandi.");
      queryClient.invalidateQueries({ queryKey: ["admin-advanced-labs"] });
    },
    onError: (err: any) => {
      setFormMsg(err.message || "Xatolik yuz berdi");
    },
  });

  const handleLoadForEdit = async (labId: string) => {
    if (!accessToken) return;
    const detail = await adminPreviewAdvancedLabApi(labId, accessToken);
    setEditingLabId(detail.id);
    setTitle(detail.title);
    setSlug(detail.slug);
    setCategory(detail.category);
    setDifficulty(detail.difficulty);
    setEnvType(detail.environment_type);
    setScenario(detail.scenario);
    setPrerequisitesText((detail.prerequisites || []).join(", "));
    setMaxScore(detail.max_score);
    setCompletionBonus(detail.completion_bonus);
    setMaxAttempts(detail.max_flag_attempts_per_task);
    setIncorrectPenalty(detail.incorrect_attempt_penalty);
    setPreviewLab(detail);
  };

  const handlePreview = async (labId: string) => {
    if (!accessToken) return;
    const detail = await adminPreviewAdvancedLabApi(labId, accessToken);
    setPreviewLab(detail);
  };

  const handleReorderRemote = async (labId: string, stageIds: string[]) => {
    if (!accessToken) return;
    const updated = await adminReorderStagesApi(labId, stageIds, accessToken);
    setPreviewLab(updated);
  };

  const toggleMutation = useMutation({
    mutationFn: (p: { id: string; isActive: boolean }) =>
      accessToken
        ? adminToggleAdvancedLabStatusApi(p.id, p.isActive, accessToken)
        : Promise.reject(),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-advanced-labs"] });
    },
  });

  return (
    <div className="max-w-6xl mx-auto px-4 py-8 space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Shield className="w-6 h-6 text-[#00E5FF]" />
          <h1 className="text-2xl font-bold text-white">
            Admin: Kengaytirilgan Laboratoriyalar (Phase 9)
          </h1>
        </div>
        {editingLabId && (
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              setEditingLabId(null);
              setTitle("");
              setSlug("");
            }}
            className="text-xs"
          >
            Yangi yaratish rejimiga o'tish
          </Button>
        )}
      </div>

      {/* Create / Edit Form */}
      <Card className="bg-[#0F172A] border-[#1E293B]">
        <CardHeader>
          <CardTitle className="text-base text-white flex items-center gap-2">
            <Plus className="w-4 h-4 text-[#00E5FF]" />
            {editingLabId ? "Laboratoriya Ma'lumotlarini Tahrirlash" : "Ko'p Bosqichli Advanced Lab Yaratish"}
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <input
              type="text"
              placeholder="Sarlavha (Title)"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="bg-[#111827] border border-[#1E293B] rounded-lg px-3 py-2 text-xs text-white"
            />
            <input
              type="text"
              placeholder="Slug (web-sqli-challenge)"
              value={slug}
              disabled={!!editingLabId}
              onChange={(e) => setSlug(e.target.value)}
              className="bg-[#111827] border border-[#1E293B] rounded-lg px-3 py-2 text-xs text-white font-mono disabled:opacity-50"
            />
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="bg-[#111827] border border-[#1E293B] rounded-lg px-3 py-2 text-xs text-gray-300"
            >
              <option value="network_security">Network Security</option>
              <option value="web_security">Web Security</option>
              <option value="linux_security">Linux Security</option>
              <option value="digital_forensics">Digital Forensics</option>
              <option value="osint">OSINT</option>
              <option value="active_directory">Active Directory</option>
            </select>
            <select
              value={difficulty}
              onChange={(e) => setDifficulty(e.target.value)}
              className="bg-[#111827] border border-[#1E293B] rounded-lg px-3 py-2 text-xs text-gray-300"
            >
              <option value="beginner">Beginner</option>
              <option value="easy">Easy</option>
              <option value="medium">Medium</option>
              <option value="hard">Hard</option>
              <option value="insane">Insane</option>
            </select>
            <select
              value={envType}
              onChange={(e) => setEnvType(e.target.value)}
              className="bg-[#111827] border border-[#1E293B] rounded-lg px-3 py-2 text-xs text-gray-300"
            >
              <option value="docker">Docker Environment</option>
              <option value="vm">Virtual Machine (VM)</option>
              <option value="file_based">File-based / Forensic / OSINT</option>
              <option value="unavailable">Unavailable (Infra Pending)</option>
            </select>
            <input
              type="text"
              placeholder="Prerequisites (vergul bilan)"
              value={prerequisitesText}
              onChange={(e) => setPrerequisitesText(e.target.value)}
              className="bg-[#111827] border border-[#1E293B] rounded-lg px-3 py-2 text-xs text-white"
            />
          </div>

          {/* Scoring & Attempt Limits */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div>
              <label className="text-[10px] text-gray-400">Max Score</label>
              <input
                type="number"
                value={maxScore}
                onChange={(e) => setMaxScore(Number(e.target.value))}
                className="w-full bg-[#111827] border border-[#1E293B] rounded-lg px-3 py-1.5 text-xs text-white font-mono"
              />
            </div>
            <div>
              <label className="text-[10px] text-gray-400">Completion Bonus</label>
              <input
                type="number"
                value={completionBonus}
                onChange={(e) => setCompletionBonus(Number(e.target.value))}
                className="w-full bg-[#111827] border border-[#1E293B] rounded-lg px-3 py-1.5 text-xs text-white font-mono"
              />
            </div>
            <div>
              <label className="text-[10px] text-gray-400">Max Attempts / Task</label>
              <input
                type="number"
                value={maxAttempts}
                onChange={(e) => setMaxAttempts(Number(e.target.value))}
                className="w-full bg-[#111827] border border-[#1E293B] rounded-lg px-3 py-1.5 text-xs text-white font-mono"
              />
            </div>
            <div>
              <label className="text-[10px] text-gray-400">Wrong Attempt Penalty</label>
              <input
                type="number"
                value={incorrectPenalty}
                onChange={(e) => setIncorrectPenalty(Number(e.target.value))}
                className="w-full bg-[#111827] border border-[#1E293B] rounded-lg px-3 py-1.5 text-xs text-white font-mono"
              />
            </div>
          </div>

          <textarea
            placeholder="Ssenariy tavsifi..."
            value={scenario}
            onChange={(e) => setScenario(e.target.value)}
            rows={2}
            className="w-full bg-[#111827] border border-[#1E293B] rounded-lg px-3 py-2 text-xs text-white"
          />

          {/* Multi-Stage Builder (Creation Mode) */}
          {!editingLabId && (
            <div className="space-y-4 pt-2 border-t border-[#1E293B]">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-semibold text-gray-300 uppercase">
                  Bosqichlar ({stages.length})
                </h3>
                <Button size="sm" variant="outline" onClick={addStage} className="text-xs gap-1">
                  <Plus className="w-3.5 h-3.5" /> Bosqich Qo'shish
                </Button>
              </div>

              {stages.map((st, sIdx) => (
                <div key={sIdx} className="p-4 bg-[#111827] rounded-xl border border-[#1E293B] space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-mono text-[#00E5FF]">Stage #{st.order_index}</span>
                    <div className="flex items-center gap-1">
                      <Button size="sm" variant="outline" onClick={() => moveStage(sIdx, -1)} className="px-2 py-1">
                        <ArrowUp className="w-3 h-3" />
                      </Button>
                      <Button size="sm" variant="outline" onClick={() => moveStage(sIdx, 1)} className="px-2 py-1">
                        <ArrowDown className="w-3 h-3" />
                      </Button>
                      {stages.length > 1 && (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() =>
                            setStages((prev) =>
                              prev
                                .filter((_, i) => i !== sIdx)
                                .map((s, idx) => ({ ...s, order_index: idx + 1 }))
                            )
                          }
                          className="px-2 py-1 text-red-400"
                        >
                          <Trash2 className="w-3 h-3" />
                        </Button>
                      )}
                    </div>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    <input
                      type="text"
                      value={st.title}
                      onChange={(e) =>
                        setStages((prev) =>
                          prev.map((s, i) => (i === sIdx ? { ...s, title: e.target.value } : s))
                        )
                      }
                      placeholder="Stage Title"
                      className="bg-[#0B1220] border border-[#1E293B] rounded-lg px-3 py-1.5 text-xs text-white"
                    />
                    <input
                      type="text"
                      value={st.description}
                      onChange={(e) =>
                        setStages((prev) =>
                          prev.map((s, i) => (i === sIdx ? { ...s, description: e.target.value } : s))
                        )
                      }
                      placeholder="Stage Description"
                      className="bg-[#0B1220] border border-[#1E293B] rounded-lg px-3 py-1.5 text-xs text-white"
                    />
                  </div>

                  {/* Tasks in Stage */}
                  <div className="space-y-2 pl-3 border-l border-[#1E293B]">
                    {st.tasks.map((t, tIdx) => (
                      <div key={tIdx} className="p-3 bg-[#0B1220] rounded-lg border border-[#1E293B] space-y-2">
                        <div className="grid grid-cols-1 md:grid-cols-3 gap-2">
                          <input
                            type="text"
                            value={t.title}
                            onChange={(e) =>
                              setStages((prev) =>
                                prev.map((s, si) =>
                                  si === sIdx
                                    ? {
                                        ...s,
                                        tasks: s.tasks.map((tk, ti) =>
                                          ti === tIdx ? { ...tk, title: e.target.value } : tk
                                        ),
                                      }
                                    : s
                                )
                              )
                            }
                            placeholder="Task Title"
                            className="bg-[#111827] border border-[#1E293B] rounded px-2.5 py-1 text-xs text-white"
                          />
                          <input
                            type="text"
                            value={t.flag}
                            onChange={(e) =>
                              setStages((prev) =>
                                prev.map((s, si) =>
                                  si === sIdx
                                    ? {
                                        ...s,
                                        tasks: s.tasks.map((tk, ti) =>
                                          ti === tIdx ? { ...tk, flag: e.target.value } : tk
                                        ),
                                      }
                                    : s
                                )
                              )
                            }
                            placeholder="Expected Flag (hashed server-side)"
                            className="bg-[#111827] border border-[#1E293B] rounded px-2.5 py-1 text-xs font-mono text-white"
                          />
                          <div className="flex items-center gap-2">
                            <input
                              type="number"
                              value={t.points}
                              onChange={(e) =>
                                setStages((prev) =>
                                  prev.map((s, si) =>
                                    si === sIdx
                                      ? {
                                          ...s,
                                          tasks: s.tasks.map((tk, ti) =>
                                            ti === tIdx ? { ...tk, points: Number(e.target.value) } : tk
                                          ),
                                        }
                                      : s
                                  )
                                )
                              }
                              className="w-20 bg-[#111827] border border-[#1E293B] rounded px-2 py-1 text-xs font-mono text-white"
                            />
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => addHintToTask(sIdx, tIdx)}
                              className="text-[11px]"
                            >
                              + Hint
                            </Button>
                          </div>
                        </div>

                        {t.hints.map((h, hIdx) => (
                          <div key={hIdx} className="flex gap-2 items-center">
                            <input
                              type="text"
                              value={h.content}
                              onChange={(e) =>
                                setStages((prev) =>
                                  prev.map((s, si) =>
                                    si === sIdx
                                      ? {
                                          ...s,
                                          tasks: s.tasks.map((tk, ti) =>
                                            ti === tIdx
                                              ? {
                                                  ...tk,
                                                  hints: tk.hints.map((hn, hi) =>
                                                    hi === hIdx ? { ...hn, content: e.target.value } : hn
                                                  ),
                                                }
                                              : tk
                                          ),
                                        }
                                      : s
                                  )
                                )
                              }
                              placeholder={`Hint #${hIdx + 1}`}
                              className="flex-1 bg-[#111827] border border-[#1E293B] rounded px-2.5 py-1 text-xs text-yellow-200"
                            />
                            <input
                              type="number"
                              value={h.point_penalty}
                              onChange={(e) =>
                                setStages((prev) =>
                                  prev.map((s, si) =>
                                    si === sIdx
                                      ? {
                                          ...s,
                                          tasks: s.tasks.map((tk, ti) =>
                                            ti === tIdx
                                              ? {
                                                  ...tk,
                                                  hints: tk.hints.map((hn, hi) =>
                                                    hi === hIdx ? { ...hn, point_penalty: Number(e.target.value) } : hn
                                                  ),
                                                }
                                              : tk
                                          ),
                                        }
                                      : s
                                  )
                                )
                              }
                              className="w-16 bg-[#111827] border border-[#1E293B] rounded px-2 py-1 text-xs font-mono text-white"
                            />
                          </div>
                        ))}
                      </div>
                    ))}
                    <Button size="sm" variant="outline" onClick={() => addTaskToStage(sIdx)} className="text-xs">
                      + Task Qo'shish
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}

          {formMsg && <p className="text-xs text-[#00E5FF]">{formMsg}</p>}

          <Button
            onClick={() => saveMutation.mutate()}
            disabled={!title.trim() || (!editingLabId && !slug.trim()) || saveMutation.isPending}
            className="bg-[#00E5FF] hover:bg-[#00E5FF]/80 text-black font-semibold text-xs"
          >
            {editingLabId ? "O'zgarishlarni Saqlash" : "Saqlash va Yaratish"}
          </Button>
        </CardContent>
      </Card>

      {/* Preview Panel */}
      {previewLab && (
        <Card className="bg-[#0B1220] border-[#00E5FF]/40">
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle className="text-sm text-[#00E5FF]">
              Preview: {previewLab.title} ({previewLab.stages.length} bosqich)
            </CardTitle>
            <Button size="sm" variant="outline" onClick={() => setPreviewLab(null)} className="text-xs">
              Yopish
            </Button>
          </CardHeader>
          <CardContent className="space-y-3 text-xs text-gray-300">
            <p>{previewLab.scenario}</p>
            {previewLab.stages.map((st, idx) => (
              <div key={st.id} className="p-3 bg-[#111827] rounded border border-[#1E293B] flex items-center justify-between">
                <div>
                  <span className="font-bold text-white">Stage {st.order_index}: {st.title}</span>
                  <span className="text-gray-400 ml-2">({st.tasks.length} tasks)</span>
                </div>
                {idx > 0 && (
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => {
                      const ids = previewLab.stages.map((s) => s.id);
                      [ids[idx - 1], ids[idx]] = [ids[idx], ids[idx - 1]];
                      handleReorderRemote(previewLab.id, ids);
                    }}
                    className="text-[11px]"
                  >
                    Yuqoriga ko'tarish
                  </Button>
                )}
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {/* Existing Labs Table */}
      {isLoading ? (
        <LoadingSpinner />
      ) : (
        <div className="space-y-3">
          {labs?.map((lab) => (
            <div
              key={lab.id}
              className="p-4 bg-[#0F172A] border border-[#1E293B] rounded-xl flex items-center justify-between gap-4"
            >
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-sm font-bold text-white">{lab.title}</span>
                  <Badge className="text-[10px] font-mono">{lab.category}</Badge>
                  <Badge className="text-[10px] font-mono">{lab.environment_type}</Badge>
                </div>
                <span className="text-xs font-mono text-gray-500">{lab.slug}</span>
              </div>
              <div className="flex items-center gap-2">
                <Button size="sm" variant="outline" onClick={() => handlePreview(lab.id)} className="text-xs gap-1">
                  <Eye className="w-3.5 h-3.5" /> Preview
                </Button>
                <Button size="sm" variant="outline" onClick={() => handleLoadForEdit(lab.id)} className="text-xs gap-1">
                  <Edit3 className="w-3.5 h-3.5" /> Edit
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() =>
                    toggleMutation.mutate({ id: lab.id, isActive: !lab.is_active })
                  }
                  className={`text-xs gap-1.5 ${
                    lab.is_active ? "text-green-400" : "text-gray-400"
                  }`}
                >
                  <Power className="w-3.5 h-3.5" />
                  {lab.is_active ? "Faol" : "Nofaol"}
                </Button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
