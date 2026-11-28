"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Shield, Mail, Lock, User, Eye, EyeOff, AlertCircle, CheckCircle2 } from "lucide-react";

export default function RegisterPage() {
  const router = useRouter();
  const { register } = useAuth();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (password.length < 8) {
      setError("Parol kamida 8 ta belgidan iborat bo'lishi kerak");
      return;
    }

    setIsLoading(true);
    try {
      await register(email, fullName, password);
      router.push("/");
    } catch (err: any) {
      setError(err.message || "Ro'yxatdan o'tishda xatolik yuz berdi");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-[80vh] flex items-center justify-center p-4">
      <Card className="w-full max-w-md border border-[rgba(255,255,255,0.08)] bg-[#131D31]/95 backdrop-blur-xl shadow-2xl">
        <CardHeader className="text-center pb-2">
          <div className="w-12 h-12 rounded-2xl bg-gradient-to-tr from-[#00E5FF20] to-[#8B5CF620] border border-[#00E5FF40] flex items-center justify-center text-[#00E5FF] mx-auto mb-3">
            <Shield className="w-6 h-6" />
          </div>
          <CardTitle className="text-2xl font-extrabold text-white">
            Ro'yxatdan o'tish
          </CardTitle>
          <CardDescription className="text-slate-400 text-xs">
            CyberAcademy talabasi sifatida yangi hisob yaratish
          </CardDescription>
        </CardHeader>

        <CardContent className="pt-4">
          {error && (
            <div className="mb-4 p-3 rounded-xl bg-[#EF444415] border border-[#EF444440] flex items-center gap-2.5 text-[#EF4444] text-xs">
              <AlertCircle className="w-4 h-4 flex-shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                Ism va familiyangiz
              </label>
              <Input
                type="text"
                required
                placeholder="Azizbek Aliyev"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                icon={<User className="w-4 h-4" />}
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                Email manzilingiz
              </label>
              <Input
                type="email"
                required
                placeholder="azizbek@domain.uz"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                icon={<Mail className="w-4 h-4" />}
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                Parol yarating
              </label>
              <div className="relative">
                <Input
                  type={showPassword ? "text" : "password"}
                  required
                  placeholder="Kamida 8 belgi, harf va raqam"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  icon={<Lock className="w-4 h-4" />}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-3.5 top-2.5 text-slate-400 hover:text-white"
                >
                  {showPassword ? (
                    <EyeOff className="w-4 h-4" />
                  ) : (
                    <Eye className="w-4 h-4" />
                  )}
                </button>
              </div>
              <p className="text-[11px] text-slate-500 mt-1.5 flex items-center gap-1">
                <CheckCircle2 className="w-3 h-3 text-[#00E5FF]" />
                Parol kamida 8 ta belgi, harf va raqamdan iborat bo'lishi lozim
              </p>
            </div>

            <Button
              type="submit"
              variant="cyan"
              className="w-full mt-2"
              isLoading={isLoading}
            >
              Akkaunt yaratish
            </Button>
          </form>

          <div className="mt-6 text-center text-xs text-slate-400">
            Akkauntingiz bormi?{" "}
            <Link
              href="/login"
              className="text-[#00E5FF] font-semibold hover:underline"
            >
              Tizimga kirish
            </Link>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
