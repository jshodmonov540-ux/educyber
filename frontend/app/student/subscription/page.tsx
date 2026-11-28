"use client";

import React, { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import {
  getMySubscriptionApi,
  cancelMySubscriptionApi,
  listMyPaymentsApi,
  getReferralDashboardApi,
  applyReferralCodeApi,
} from "@/lib/api";
import { MONETIZATION_I18N, MonetizationLocale } from "@/lib/monetization-i18n";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { LoadingSpinner } from "@/components/ui/loading";
import { CreditCard, Gift, Shield, XCircle } from "lucide-react";

export default function StudentSubscriptionPage() {
  const { accessToken } = useAuth();
  const queryClient = useQueryClient();

  const [locale, setLocale] = useState<MonetizationLocale>("uz");
  const [referralInput, setReferralInput] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  const t = MONETIZATION_I18N[locale];

  const { data: sub, isLoading: subLoading } = useQuery({
    queryKey: ["my-subscription"],
    queryFn: () => getMySubscriptionApi(accessToken!),
    enabled: Boolean(accessToken),
  });

  const { data: payments = [] } = useQuery({
    queryKey: ["my-payments"],
    queryFn: () => listMyPaymentsApi(accessToken!),
    enabled: Boolean(accessToken),
  });

  const { data: referralDash } = useQuery({
    queryKey: ["my-referrals"],
    queryFn: () => getReferralDashboardApi(accessToken!),
    enabled: Boolean(accessToken),
  });

  const cancelMut = useMutation({
    mutationFn: (immediate: boolean) => cancelMySubscriptionApi(immediate, accessToken!),
    onSuccess: () => {
      setErrMsg(null);
      setMsg("Obuna yangilandi.");
      queryClient.invalidateQueries({ queryKey: ["my-subscription"] });
    },
    onError: (err: Error) => {
      setMsg(null);
      setErrMsg(err.message);
    },
  });

  const applyRefMut = useMutation({
    mutationFn: (code: string) => applyReferralCodeApi(code, accessToken!),
    onSuccess: () => {
      setErrMsg(null);
      setMsg("Referal kodi qo'llandi.");
      setReferralInput("");
      queryClient.invalidateQueries({ queryKey: ["my-referrals"] });
    },
    onError: (err: Error) => {
      setMsg(null);
      setErrMsg(err.message);
    },
  });

  if (!accessToken || subLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-950 text-white">
        <LoadingSpinner />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 py-10 px-4 sm:px-6 lg:px-8">
      <div className="max-w-5xl mx-auto space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <h1 className="text-2xl font-bold text-white flex items-center gap-2">
            <Shield className="w-6 h-6 text-cyan-400" />
            {t.subscriptionTitle}
          </h1>
          <div className="flex items-center gap-2">
            {(["uz", "ru", "en"] as MonetizationLocale[]).map((loc) => (
              <Button
                key={loc}
                variant={locale === loc ? "default" : "outline"}
                size="sm"
                onClick={() => setLocale(loc)}
              >
                {loc.toUpperCase()}
              </Button>
            ))}
          </div>
        </div>

        {errMsg && <div className="p-3 rounded bg-red-950/60 border border-red-700 text-red-200">{errMsg}</div>}
        {msg && <div className="p-3 rounded bg-emerald-950/60 border border-emerald-700 text-emerald-200">{msg}</div>}

        <Card className="bg-slate-900 border-slate-800">
          <CardHeader>
            <CardTitle className="text-lg text-white">Obuna Holati</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            {!sub ? (
              <div className="text-slate-400 flex items-center justify-between">
                <span>{t.noSubscription}</span>
                <a href="/pricing">
                  <Button>{t.subscribeNow}</Button>
                </a>
              </div>
            ) : (
              <div className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="text-xl font-semibold text-white">{sub.plan_name}</span>
                    <Badge className="ml-3 uppercase">{sub.status}</Badge>
                  </div>
                  <div className="text-sm text-slate-400">
                    {t.validUntil}:{" "}
                    <span className="text-slate-200">
                      {sub.current_period_end ? new Date(sub.current_period_end).toLocaleDateString() : "—"}
                    </span>
                  </div>
                </div>

                {sub.cancel_at_period_end && (
                  <div className="text-sm text-amber-300">{t.cancelledNotice}</div>
                )}

                {["active", "trialing"].includes(sub.status) && !sub.cancel_at_period_end && (
                  <div className="flex flex-wrap gap-3 pt-2">
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={cancelMut.isPending}
                      onClick={() => cancelMut.mutate(false)}
                    >
                      <XCircle className="w-4 h-4 mr-2" />
                      {t.cancelAtPeriodEnd}
                    </Button>
                    <Button
                      variant="destructive"
                      size="sm"
                      disabled={cancelMut.isPending}
                      onClick={() => cancelMut.mutate(true)}
                    >
                      {t.cancelImmediate}
                    </Button>
                  </div>
                )}
              </div>
            )}
          </CardContent>
        </Card>

        {referralDash && (
          <Card className="bg-slate-900 border-slate-800">
            <CardHeader>
              <CardTitle className="text-lg text-white flex items-center gap-2">
                <Gift className="w-5 h-5 text-emerald-400" />
                {t.referralTitle}
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div className="p-3 rounded bg-slate-950 border border-slate-800">
                  <div className="text-xs text-slate-400">{t.referralCode}</div>
                  <div className="text-lg font-mono text-cyan-300 mt-1">{referralDash.referral_code}</div>
                </div>
                <div className="p-3 rounded bg-slate-950 border border-slate-800">
                  <div className="text-xs text-slate-400">
                    {t.totalReferrals} / {t.qualifiedReferrals}
                  </div>
                  <div className="text-lg font-bold text-white mt-1">
                    {referralDash.total_referrals} / {referralDash.qualified_referrals}
                  </div>
                </div>
                <div className="p-3 rounded bg-slate-950 border border-slate-800">
                  <div className="text-xs text-slate-400">{t.rewardDays}</div>
                  <div className="text-lg font-bold text-emerald-400 mt-1">+{referralDash.total_reward_days}</div>
                </div>
              </div>

              <div className="flex gap-2">
                <input
                  value={referralInput}
                  onChange={(e) => setReferralInput(e.target.value)}
                  placeholder={t.referralPlaceholder}
                  className="flex-1 bg-slate-950 border border-slate-700 rounded px-3 py-2 text-sm text-white"
                />
                <Button
                  disabled={!referralInput.trim() || applyRefMut.isPending}
                  onClick={() => applyRefMut.mutate(referralInput.trim())}
                >
                  {t.applyReferral}
                </Button>
              </div>
            </CardContent>
          </Card>
        )}

        <Card className="bg-slate-900 border-slate-800">
          <CardHeader>
            <CardTitle className="text-lg text-white flex items-center gap-2">
              <CreditCard className="w-5 h-5 text-cyan-400" />
              {t.paymentHistory}
            </CardTitle>
          </CardHeader>
          <CardContent>
            {payments.length === 0 ? (
              <div className="text-slate-400 text-sm">{t.noPayments}</div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm text-left">
                  <thead className="text-xs uppercase text-slate-400 border-b border-slate-800">
                    <tr>
                      <th className="py-2 pr-4">Provider</th>
                      <th className="py-2 pr-4">Amount</th>
                      <th className="py-2 pr-4">Status</th>
                      <th className="py-2">Date</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800">
                    {payments.map((p) => (
                      <tr key={p.id}>
                        <td className="py-2 pr-4 uppercase">{p.provider}</td>
                        <td className="py-2 pr-4">
                          {p.amount} {p.currency}
                        </td>
                        <td className="py-2 pr-4">
                          <Badge variant="outline">{p.status}</Badge>
                        </td>
                        <td className="py-2 text-slate-400">{new Date(p.created_at).toLocaleString()}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
