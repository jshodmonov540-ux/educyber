"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { KeyRound, Mail, ArrowLeft, CheckCircle, Lock, AlertCircle } from "lucide-react";
import { forgotPasswordApi, resetPasswordApi } from "@/lib/api";

export default function ForgotPasswordPage() {
  const searchParams = useSearchParams();
  const tokenParam = searchParams.get("token");

  const [email, setEmail] = useState("");
  const [token, setToken] = useState(tokenParam || "");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");

  const [isSubmitted, setIsSubmitted] = useState(false);
  const [isResetSuccess, setIsResetSuccess] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    if (tokenParam) {
      setToken(tokenParam);
    }
  }, [tokenParam]);

  const handleForgotSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);
    setErrorMessage(null);
    try {
      await forgotPasswordApi(email);
      setIsSubmitted(true);
    } catch (err: any) {
      setErrorMessage(err.message || "Xatolik yuz berdi. Qayta urinib ko'ring.");
    } finally {
      setIsLoading(false);
    }
  };

  const handleResetSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (newPassword !== confirmPassword) {
      setErrorMessage("Parollar bir-biriga mos kelmadi");
      return;
    }
    if (newPassword.length < 8) {
      setErrorMessage("Parol kamida 8 ta belgidan iborat bo'lishi kerak");
      return;
    }

    setIsLoading(true);
    setErrorMessage(null);
    try {
      await resetPasswordApi({ token, new_password: newPassword });
      setIsResetSuccess(true);
    } catch (err: any) {
      setErrorMessage(err.message || "Parolni o'zgartirishda xatolik yuz berdi");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-[80vh] flex items-center justify-center p-4">
      <Card className="w-full max-w-md border border-[rgba(255,255,255,0.08)] bg-[#131D31]/95 backdrop-blur-xl shadow-2xl">
        <CardHeader className="text-center pb-2">
          <div className="w-12 h-12 rounded-2xl bg-[#00E5FF15] border border-[#00E5FF40] flex items-center justify-center text-[#00E5FF] mx-auto mb-3">
            <KeyRound className="w-6 h-6" />
          </div>
          <CardTitle className="text-2xl font-extrabold text-white">
            {token ? "Yangi parol o'rnatish" : "Parolni qayta tiklash"}
          </CardTitle>
          <CardDescription className="text-slate-400 text-xs">
            {token
              ? "Xavfsiz yangi parol kiriting"
              : "Ro'yxatdan o'tgan emailingizni kiriting, tiklash yo'riqnomasini yuboramiz"}
          </CardDescription>
        </CardHeader>

        <CardContent className="pt-4">
          {errorMessage && (
            <div className="mb-4 p-3 rounded-lg bg-red-500/10 border border-red-500/30 flex items-center gap-2 text-xs text-red-400">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{errorMessage}</span>
            </div>
          )}

          {token ? (
            // Reset Password with Token form
            isResetSuccess ? (
              <div className="text-center space-y-4 py-4">
                <div className="w-12 h-12 rounded-full bg-[#22C55E1A] text-[#22C55E] flex items-center justify-center mx-auto">
                  <CheckCircle className="w-6 h-6" />
                </div>
                <p className="text-sm text-slate-200">
                  Parolingiz muvaffaqiyatli yangilandi! Endi yangi parol orqali tizimga kirishingiz mumkin.
                </p>
                <Link href="/login">
                  <Button variant="cyan" className="w-full mt-4">
                    Kirish sahifasiga o'tish
                  </Button>
                </Link>
              </div>
            ) : (
              <form onSubmit={handleResetSubmit} className="space-y-4">
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1.5">
                    Yangi parol
                  </label>
                  <Input
                    type="password"
                    required
                    placeholder="••••••••"
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    icon={<Lock className="w-4 h-4" />}
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1.5">
                    Yangi parolni tasdiqlang
                  </label>
                  <Input
                    type="password"
                    required
                    placeholder="••••••••"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    icon={<Lock className="w-4 h-4" />}
                  />
                </div>

                <Button
                  type="submit"
                  variant="cyan"
                  className="w-full mt-2"
                  isLoading={isLoading}
                >
                  Parolni saqlash
                </Button>

                <div className="pt-2 text-center">
                  <Link
                    href="/login"
                    className="inline-flex items-center text-xs text-slate-400 hover:text-white"
                  >
                    <ArrowLeft className="w-3.5 h-3.5 mr-1" />
                    Kirishga qaytish
                  </Link>
                </div>
              </form>
            )
          ) : isSubmitted ? (
            <div className="text-center space-y-4 py-4">
              <div className="w-12 h-12 rounded-full bg-[#22C55E1A] text-[#22C55E] flex items-center justify-center mx-auto">
                <CheckCircle className="w-6 h-6" />
              </div>
              <p className="text-sm text-slate-300">
                Agar ushbu email tizimimizda mavjud bo'lsa, parolni qayta tiklash havolasi yuborildi:{" "}
                <span className="text-[#00E5FF] font-semibold">{email}</span>
              </p>
              <Link href="/login">
                <Button variant="cyan" className="w-full mt-4">
                  Kirish sahifasiga qaytish
                </Button>
              </Link>
            </div>
          ) : (
            <form onSubmit={handleForgotSubmit} className="space-y-4">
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

              <Button
                type="submit"
                variant="cyan"
                className="w-full mt-2"
                isLoading={isLoading}
              >
                Tiklash havolasini yuborish
              </Button>

              <div className="pt-2 text-center">
                <Link
                  href="/login"
                  className="inline-flex items-center text-xs text-slate-400 hover:text-white"
                >
                  <ArrowLeft className="w-3.5 h-3.5 mr-1" />
                  Kirishga qaytish
                </Link>
              </div>
            </form>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
