"use client";

import React, { useState } from "react";
import Link from "next/link";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { MailCheck, ArrowLeft, RefreshCw, AlertCircle, Mail } from "lucide-react";
import { verifyEmailApi, sendVerificationApi } from "@/lib/api";

export default function VerifyEmailPage() {
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [verified, setVerified] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [isResending, setIsResending] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    if (code.length !== 6) {
      setErrorMessage("Tasdiqlash kodi 6 ta raqamdan iborat bo'lishi kerak");
      return;
    }

    setIsLoading(true);
    setErrorMessage(null);
    setMessage(null);
    try {
      await verifyEmailApi({
        code: code.trim(),
        email: email ? email.trim() : undefined,
      });
      setVerified(true);
    } catch (err: any) {
      setErrorMessage(err.message || "Tasdiqlash kodi noto'g'ri yoki muddati tugagan");
    } finally {
      setIsLoading(false);
    }
  };

  const handleResend = async () => {
    if (!email) {
      setErrorMessage("Kodni qayta yuborish uchun emailingizni kiriting");
      return;
    }
    setIsResending(true);
    setErrorMessage(null);
    setMessage(null);
    try {
      await sendVerificationApi(email.trim());
      setMessage("Yangi tasdiqlash kodi emailingizga yuborildi");
    } catch (err: any) {
      setErrorMessage(err.message || "Kodni qayta yuborishda xatolik yuz berdi");
    } finally {
      setIsResending(false);
    }
  };

  return (
    <div className="min-h-[80vh] flex items-center justify-center p-4">
      <Card className="w-full max-w-md border border-[rgba(255,255,255,0.08)] bg-[#131D31]/95 backdrop-blur-xl shadow-2xl">
        <CardHeader className="text-center pb-2">
          <div className="w-12 h-12 rounded-2xl bg-[#8B5CF620] border border-[#8B5CF640] flex items-center justify-center text-[#8B5CF6] mx-auto mb-3">
            <MailCheck className="w-6 h-6" />
          </div>
          <CardTitle className="text-2xl font-extrabold text-white">
            Emailni tasdiqlash
          </CardTitle>
          <CardDescription className="text-slate-400 text-xs">
            Email manzilingizga yuborilgan 6 xonali tasdiqlash kodini kiriting
          </CardDescription>
        </CardHeader>

        <CardContent className="pt-4">
          {errorMessage && (
            <div className="mb-4 p-3 rounded-lg bg-red-500/10 border border-red-500/30 flex items-center gap-2 text-xs text-red-400">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{errorMessage}</span>
            </div>
          )}

          {message && (
            <div className="mb-4 p-3 rounded-lg bg-[#22C55E1A] border border-[#22C55E40] text-xs text-[#22C55E]">
              {message}
            </div>
          )}

          {verified ? (
            <div className="text-center space-y-4 py-4">
              <p className="text-sm text-[#22C55E] font-semibold">
                Email manzilingiz muvaffaqiyatli tasdiqlandi!
              </p>
              <Link href="/login">
                <Button variant="cyan" className="w-full">
                  Kirish sahifasiga o'tish
                </Button>
              </Link>
            </div>
          ) : (
            <form onSubmit={handleVerify} className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">
                  Email manzilingiz (ixtiyoriy)
                </label>
                <Input
                  type="email"
                  placeholder="azizbek@domain.uz"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  icon={<Mail className="w-4 h-4" />}
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">
                  Tasdiqlash kodi (6 xonali)
                </label>
                <Input
                  type="text"
                  maxLength={6}
                  required
                  placeholder="123456"
                  className="text-center tracking-widest text-lg font-mono"
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                />
              </div>

              <Button
                type="submit"
                variant="violet"
                className="w-full mt-2"
                isLoading={isLoading}
              >
                Tasdiqlash
              </Button>

              <div className="flex items-center justify-between pt-2 text-xs">
                <Link
                  href="/login"
                  className="inline-flex items-center text-slate-400 hover:text-white"
                >
                  <ArrowLeft className="w-3.5 h-3.5 mr-1" />
                  Ortga
                </Link>
                <button
                  type="button"
                  onClick={handleResend}
                  disabled={isResending}
                  className="text-[#00E5FF] hover:underline inline-flex items-center gap-1 disabled:opacity-50"
                >
                  <RefreshCw className={`w-3 h-3 ${isResending ? "animate-spin" : ""}`} /> Kodni qayta yuborish
                </button>
              </div>
            </form>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
