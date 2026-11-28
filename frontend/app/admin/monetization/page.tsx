"use client";

import React, { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import {
  adminGetFinancialAnalyticsApi,
  adminListMonetizationPlansApi,
  adminListMonetizationSubscriptionsApi,
  adminListMonetizationPaymentsApi,
  adminRefundPaymentApi,
  adminRunExpireSweepApi,
} from "@/lib/api";
import { MONETIZATION_I18N } from "@/lib/monetization-i18n";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { LoadingSpinner } from "@/components/ui/loading";
import { DollarSign, RefreshCw, RotateCcw } from "lucide-react";

export default function AdminMonetizationPage() {
  const { accessToken } = useAuth();
  const queryClient = useQueryClient();
  const t = MONETIZATION_I18N.uz;
  const [feedback, setFeedback] = useState<string | null>(null);

  const { data: analytics, isLoading } = useQuery({
    queryKey: ["admin-monetization-analytics"],
    queryFn: () => adminGetFinancialAnalyticsApi(accessToken!),
    enabled: Boolean(accessToken),
  });

  const { data: plans = [] } = useQuery({
    queryKey: ["admin-monetization-plans"],
    queryFn: () => adminListMonetizationPlansApi(accessToken!),
    enabled: Boolean(accessToken),
  });

  const { data: subscriptions = [] } = useQuery({
    queryKey: ["admin-monetization-subscriptions"],
    queryFn: () => adminListMonetizationSubscriptionsApi(accessToken!),
    enabled: Boolean(accessToken),
  });

  const { data: payments = [] } = useQuery({
    queryKey: ["admin-monetization-payments"],
    queryFn: () => adminListMonetizationPaymentsApi(accessToken!),
    enabled: Boolean(accessToken),
  });

  const refundMut = useMutation({
    mutationFn: (paymentId: string) =>
      adminRefundPaymentApi(paymentId, "Admin dashboard refund", accessToken!),
    onSuccess: () => {
      setFeedback("To'lov qaytarildi (refund).");
      queryClient.invalidateQueries({ queryKey: ["admin-monetization-analytics"] });
      queryClient.invalidateQueries({ queryKey: ["admin-monetization-payments"] });
      queryClient.invalidateQueries({ queryKey: ["admin-monetization-subscriptions"] });
    },
    onError: (err: Error) => setFeedback(err.message),
  });

  const sweepMut = useMutation({
    mutationFn: () => adminRunExpireSweepApi(accessToken!),
    onSuccess: (res) => {
      setFeedback(`Muddati tugagan obunalar yopildi: ${res.expired_count}`);
      queryClient.invalidateQueries({ queryKey: ["admin-monetization-analytics"] });
      queryClient.invalidateQueries({ queryKey: ["admin-monetization-subscriptions"] });
    },
  });

  if (!accessToken || isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-950 text-white">
        <LoadingSpinner />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 py-10 px-4 sm:px-6 lg:px-8">
      <div className="max-w-6xl mx-auto space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <h1 className="text-2xl font-bold text-white flex items-center gap-2">
            <DollarSign className="w-6 h-6 text-emerald-400" />
            {t.adminTitle}
          </h1>
          <Button variant="outline" onClick={() => sweepMut.mutate()} disabled={sweepMut.isPending}>
            <RefreshCw className="w-4 h-4 mr-2" />
            {t.expireSweep}
          </Button>
        </div>

        {feedback && (
          <div className="p-3 rounded bg-cyan-950/60 border border-cyan-700 text-cyan-200">{feedback}</div>
        )}

        {analytics && (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <Card className="bg-slate-900 border-slate-800">
              <CardHeader className="pb-2">
                <CardTitle className="text-sm text-slate-400">{t.grossRevenue}</CardTitle>
              </CardHeader>
              <CardContent className="text-2xl font-bold text-white">
                {analytics.gross_collected_amount} {analytics.currency}
              </CardContent>
            </Card>
            <Card className="bg-slate-900 border-slate-800">
              <CardHeader className="pb-2">
                <CardTitle className="text-sm text-slate-400">{t.totalRefunded}</CardTitle>
              </CardHeader>
              <CardContent className="text-2xl font-bold text-amber-400">
                {analytics.total_refunded_amount} {analytics.currency}
              </CardContent>
            </Card>
            <Card className="bg-slate-900 border-slate-800">
              <CardHeader className="pb-2">
                <CardTitle className="text-sm text-slate-400">{t.netRevenue}</CardTitle>
              </CardHeader>
              <CardContent className="text-2xl font-bold text-emerald-400">
                {analytics.net_revenue_amount} {analytics.currency}
              </CardContent>
            </Card>
            <Card className="bg-slate-900 border-slate-800">
              <CardHeader className="pb-2">
                <CardTitle className="text-sm text-slate-400">
                  {t.activeSubs} / {t.trialSubs}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-2xl font-bold text-cyan-400">
                {analytics.active_subscriptions_count} / {analytics.trialing_subscriptions_count}
              </CardContent>
            </Card>
          </div>
        )}

        <Card className="bg-slate-900 border-slate-800">
          <CardHeader>
            <CardTitle className="text-lg text-white">Tarif Rejalari ({plans.length})</CardTitle>
          </CardHeader>
          <CardContent className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {plans.map((p) => (
              <div key={p.id} className="p-3 rounded bg-slate-950 border border-slate-800 space-y-1">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-white">{p.name}</span>
                  <Badge variant={p.is_active ? "default" : "secondary"}>
                    {p.is_active ? "active" : "inactive"}
                  </Badge>
                </div>
                <div className="text-sm text-slate-400">
                  {p.price_monthly} / {p.price_annual} {p.currency}
                </div>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card className="bg-slate-900 border-slate-800">
          <CardHeader>
            <CardTitle className="text-lg text-white">To'lovlar ({payments.length})</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead className="text-xs uppercase text-slate-400 border-b border-slate-800">
                  <tr>
                    <th className="py-2 pr-4">Provider</th>
                    <th className="py-2 pr-4">Amount</th>
                    <th className="py-2 pr-4">Status</th>
                    <th className="py-2 pr-4">Date</th>
                    <th className="py-2">Action</th>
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
                      <td className="py-2 pr-4 text-slate-400">{new Date(p.created_at).toLocaleString()}</td>
                      <td className="py-2">
                        {p.status === "paid" && (
                          <Button
                            variant="destructive"
                            size="sm"
                            disabled={refundMut.isPending}
                            onClick={() => refundMut.mutate(p.id)}
                          >
                            <RotateCcw className="w-3 h-3 mr-1" />
                            {t.refundAction}
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardContent>
        </Card>

        <Card className="bg-slate-900 border-slate-800">
          <CardHeader>
            <CardTitle className="text-lg text-white">Obunalar ({subscriptions.length})</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead className="text-xs uppercase text-slate-400 border-b border-slate-800">
                  <tr>
                    <th className="py-2 pr-4">Plan</th>
                    <th className="py-2 pr-4">Status</th>
                    <th className="py-2 pr-4">Interval</th>
                    <th className="py-2">Period End</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800">
                  {subscriptions.map((s) => (
                    <tr key={s.id}>
                      <td className="py-2 pr-4 font-medium">{s.plan_name}</td>
                      <td className="py-2 pr-4">
                        <Badge variant="outline">{s.status}</Badge>
                      </td>
                      <td className="py-2 pr-4">{s.billing_interval}</td>
                      <td className="py-2 text-slate-400">
                        {s.current_period_end ? new Date(s.current_period_end).toLocaleDateString() : "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
