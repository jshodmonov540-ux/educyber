"use client";

import React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ProtectedRoute } from "@/components/auth/protected-route";
import { useAuth } from "@/lib/auth-context";
import { fetchCourseCatalog, fetchManagedLabs, fetchRoadmaps } from "@/lib/api";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { LoadingSpinner } from "@/components/ui/loading";
import { BookOpen, Map, Terminal, PlusCircle, ArrowRight, FileCode2, GraduationCap } from "lucide-react";

export default function InstructorDashboardPage() {
  const { user, accessToken } = useAuth();

  const { data: coursesData, isLoading: coursesLoading } = useQuery({
    queryKey: ["instructor-courses-summary", user?.id],
    queryFn: () => fetchCourseCatalog({ instructor_only: true, limit: 50, accessToken }),
    enabled: Boolean(accessToken),
  });

  const { data: labsData, isLoading: labsLoading } = useQuery({
    queryKey: ["instructor-labs-summary", user?.id],
    queryFn: () => fetchManagedLabs({}, accessToken || ""),
    enabled: Boolean(accessToken),
  });

  const { data: roadmapsData, isLoading: roadmapsLoading } = useQuery({
    queryKey: ["instructor-roadmaps-summary", user?.id],
    queryFn: () => fetchRoadmaps({ instructor_only: true, limit: 50, accessToken }),
    enabled: Boolean(accessToken),
  });

  const courses = coursesData?.items || [];
  const labs = labsData || [];
  const roadmaps = roadmapsData?.items || [];
  const isLoading = coursesLoading || labsLoading || roadmapsLoading;

  return (
    <ProtectedRoute allowedRoles={["instructor", "admin"]}>
      <div className="max-w-7xl mx-auto space-y-8 pb-12">
        <div className="rounded-3xl bg-gradient-to-r from-[#111827] via-[#152238] to-[#1A1635] border border-[rgba(255,255,255,0.08)] p-6 md:p-8 flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div className="space-y-2 max-w-2xl">
            <Badge variant="violet">O&apos;qituvchi Studiyasi</Badge>
            <h1 className="text-2xl md:text-3xl font-extrabold text-white">
              Xush kelibsiz, <span className="text-[#00E5FF]">{user?.full_name}</span>
            </h1>
            <p className="text-sm text-slate-300">
              Kurslaringiz, o&apos;quv roadmaplaringiz va amaliy laboratoriyalaringizni boshqaring.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Link href="/instructor/courses/create">
              <Button variant="cyan" size="md">
                <PlusCircle className="w-4 h-4 mr-2" />
                Yangi kurs
              </Button>
            </Link>
            <Link href="/instructor/labs/create">
              <Button variant="secondary" size="md">
                <Terminal className="w-4 h-4 mr-2" />
                Yangi lab
              </Button>
            </Link>
          </div>
        </div>

        {isLoading ? (
          <div className="flex justify-center py-12">
            <LoadingSpinner size="lg" />
          </div>
        ) : (
          <>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <Card className="bg-[#111827]">
                <CardContent className="p-5 flex items-center justify-between">
                  <div>
                    <p className="text-xs text-slate-400">Mening kurslarim</p>
                    <p className="text-2xl font-bold text-white mt-1">{courses.length}</p>
                  </div>
                  <BookOpen className="w-7 h-7 text-[#00E5FF]" />
                </CardContent>
              </Card>
              <Card className="bg-[#111827]">
                <CardContent className="p-5 flex items-center justify-between">
                  <div>
                    <p className="text-xs text-slate-400">Laboratoriyalar</p>
                    <p className="text-2xl font-bold text-white mt-1">{labs.length}</p>
                  </div>
                  <Terminal className="w-7 h-7 text-[#8B5CF6]" />
                </CardContent>
              </Card>
              <Card className="bg-[#111827]">
                <CardContent className="p-5 flex items-center justify-between">
                  <div>
                    <p className="text-xs text-slate-400">Roadmaplar</p>
                    <p className="text-2xl font-bold text-white mt-1">{roadmaps.length}</p>
                  </div>
                  <Map className="w-7 h-7 text-[#22C55E]" />
                </CardContent>
              </Card>
              <Card className="bg-[#111827]">
                <CardContent className="p-5 flex items-center justify-between">
                  <div>
                    <p className="text-xs text-slate-400">Chop etilgan kurslar</p>
                    <p className="text-2xl font-bold text-white mt-1">
                      {courses.filter((c) => c.is_published).length}
                    </p>
                  </div>
                  <GraduationCap className="w-7 h-7 text-[#F59E0B]" />
                </CardContent>
              </Card>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <Card className="bg-[#111827]">
                <CardHeader className="flex flex-row items-center justify-between">
                  <CardTitle className="text-base text-white">So&apos;nggi kurslar</CardTitle>
                  <Link href="/instructor/courses" className="text-xs text-[#00E5FF] hover:underline flex items-center gap-1">
                    Barchasi <ArrowRight className="w-3.5 h-3.5" />
                  </Link>
                </CardHeader>
                <CardContent className="space-y-3">
                  {courses.length === 0 ? (
                    <p className="text-sm text-slate-400">Hozircha kurs yaratilmagan.</p>
                  ) : (
                    courses.slice(0, 5).map((course) => (
                      <div key={course.id} className="p-3 rounded-xl bg-[#0B1220] border border-slate-800 flex items-center justify-between gap-3">
                        <div className="min-w-0">
                          <p className="text-sm font-semibold text-white truncate">{course.title}</p>
                          <p className="text-xs text-slate-400">{course.category} • {course.difficulty}</p>
                        </div>
                        <Badge variant={course.is_published ? "success" : "warning"}>
                          {course.is_published ? "Published" : "Draft"}
                        </Badge>
                      </div>
                    ))
                  )}
                </CardContent>
              </Card>

              <Card className="bg-[#111827]">
                <CardHeader className="flex flex-row items-center justify-between">
                  <CardTitle className="text-base text-white">Laboratoriyalar va shablonlar</CardTitle>
                  <Link href="/instructor/labs" className="text-xs text-[#00E5FF] hover:underline flex items-center gap-1">
                    Lab Builder <ArrowRight className="w-3.5 h-3.5" />
                  </Link>
                </CardHeader>
                <CardContent className="space-y-3">
                  {labs.length === 0 ? (
                    <p className="text-sm text-slate-400">Hozircha laboratoriya yaratilmagan.</p>
                  ) : (
                    labs.slice(0, 5).map((lab) => (
                      <div key={lab.id} className="p-3 rounded-xl bg-[#0B1220] border border-slate-800 flex items-center justify-between gap-3">
                        <div className="min-w-0">
                          <p className="text-sm font-semibold text-white truncate">{lab.title}</p>
                          <p className="text-xs text-slate-400">{lab.lab_type} • {lab.difficulty}</p>
                        </div>
                        <Link href={`/instructor/labs/${lab.id}/edit`}>
                          <Button variant="outline" size="sm">Tahrirlash</Button>
                        </Link>
                      </div>
                    ))
                  )}
                  <div className="pt-2">
                    <Link href="/instructor/lab-templates">
                      <Button variant="ghost" size="sm" className="w-full justify-start text-slate-300">
                        <FileCode2 className="w-4 h-4 mr-2 text-[#00E5FF]" />
                        Lab Shablonlari kutubxonasini ochish
                      </Button>
                    </Link>
                  </div>
                </CardContent>
              </Card>
            </div>
          </>
        )}
      </div>
    </ProtectedRoute>
  );
}
