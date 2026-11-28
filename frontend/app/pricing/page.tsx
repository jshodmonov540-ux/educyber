"use client";

import React, { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import {
  listSubscriptionPlansApi,
  getMySubscriptionApi,
  startFreeTrialApi,
  initiateCheckoutApi,
  SubscriptionPlanItem,
  CheckoutResponseItem,
} from "@/lib/api";
import { MONETIZATION_I18N, MonetizationLocale } from "@/lib/monetization-i18n";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { LoadingSpinner } from "@/components/ui/loading";
import { Check, CreditCard, ShieldCheck, Sparkles, AlertTriangle } from "lucide-react";

export default function PricingPage() {
  const { accessToken } = useAuth();
  const queryClient = useQueryClient();

  const [locale, setLocale] = useState<MonetizationLocale>("uz");
  const [interval, setInterval] = useState<"monthly" | "annual">("monthly");
  const [provider, setProvider] = useState<"payme" | "click">("payme");
  const [feedback, setFeedback] = useState<string | null>(null);
  const [checkoutInfo, setCheckoutInfo] = useState<CheckoutResponseItem | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const t = MONETIZATION_I18N[locale];

  const { data: plans = [], isLoading } = useQuery({
    queryKey: ["monetization-plans"],
    queryFn: listSubscriptionPlansApi,
  });

  const { data: mySub } = useQuery({
    queryKey: ["my-subscription"],
    queryFn: () => getMySubscriptionApi(accessToken!),
    enabled: Boolean(accessToken),
  });

  const trialMut = useMutation({
    mutationFn: (planSlug: string) => startFreeTrialApi(planSlug, accessToken!),
    onSuccess: (sub) => {
      setErrorMsg(null);
      setFeedback(`Trial faollashtirildi: ${sub.plan_name}`);
      queryClient.invalidateQueries({ queryKey: ["my-subscription"] });
    },
    onError: (err: Error) => {
      setFeedback(null);
      setErrorMsg(err.message);
    },
  });

  const checkoutMut = useMutation({
    mutationFn: (planSlug: string) =>
      initiateCheckoutApi(
        {
          plan_slug: planSlug,
          billing_interval: interval,
          provider,
          idempotency_key: `chk-${planSlug}-${interval}-${Date.now()}`,
        },
        accessToken!
      ),
    onSuccess: (res) => {
      setErrorMsg(null);
      setCheckoutInfo(res);
      setFeedback(res.message);
    },
    onError: (err: Error) => {
      setFeedback(null);
      setErrorMsg(err.message);
    },
  });

  const formatMoney = (val: string, cur: string) => {
    const num = Number(val);
    if (num <= 0) return t.freeForever;
    return `${num.toLocaleString("en-US")} ${cur}`;
  };

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-950 text-white">
        <LoadingSpinner />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 py-12 px-4 sm:px-6 lg:px-8">
      <div className="max-w-6xl mx-auto space-y-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-3xl font-bold text-white flex items-center gap-2">
              <Sparkles className="w-7 h-7 text-cyan-400" />
              {t.pricingTitle}
            </h1>
            <p className="text-slate-400 mt-1">{t.pricingSubtitle}</p>
          </div>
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

        <div className="flex flex-wrap items-center justify-between gap-4 bg-slate-900/80 border border-slate-800 rounded-xl p-4">
          <div className="flex items-center gap-2">
            <Button
              variant={interval === "monthly" ? "default" : "outline"}
              onClick={() => setInterval("monthly")}
            >
              {t.monthly}
            </Button>
            <Button
              variant={interval === "annual" ? "default" : "outline"}
              onClick={() => setInterval("annual")}
            >
              {t.annual}
            </Button>
            <Badge variant="secondary" className="bg-emerald-500/20 text-emerald-300 border-emerald-500/30">
              {t.saveBadge}
            </Badge>
          </div>

          <div className="flex items-center gap-2">
            <span className="text-sm text-slate-400">{t.selectProvider}:</span>
            <Button
              variant={provider === "payme" ? "default" : "outline"}
              size="sm"
              onClick={() => setProvider("payme")}
            >
              Payme
            </Button>
            <Button
              variant={provider === "click" ? "default" : "outline"}
              size="sm"
              onClick={() => setProvider("click")}
            >
              Click
            </Button>
          </div>
        </div>

        {errorMsg && (
          <div className="p-4 rounded-lg bg-red-950/60 border border-red-700 text-red-200 flex items-center gap-2">
            <AlertTriangle className="w-5 h-5 shrink-0" />
            <span>{errorMsg}</span>
          </div>
        )}

        {feedback && (
          <div className="p-4 rounded-lg bg-cyan-950/60 border border-cyan-700 text-cyan-200 space-y-2">
            <div className="flex items-center gap-2 font-medium">
              <ShieldCheck className="w-5 h-5 shrink-0" />
              <span>{feedback}</span>
            </div>
            {checkoutInfo && (
              <div className="text-xs text-slate-300 space-y-1">
                <div>
                  Payment ID: <code className="text-cyan-300">{checkoutInfo.payment_id}</code> | Provider:{" "}
                  <span className="uppercase">{checkoutInfo.provider}</span> | Amount:{" "}
                  {checkoutInfo.amount} {checkoutInfo.currency}
                </div>
                {(!checkoutInfo.is_configured || checkoutInfo.is_sandbox) && (
                  <div className="text-amber-300">{t.sandboxNotice}</div>
                )}
              </div>
            )}
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {plans.map((plan: SubscriptionPlanItem) => {
            const isCurrent = mySub?.plan_slug === plan.slug && ["active", "trialing"].includes(mySub.status);
            const price = interval === "monthly" ? plan.price_monthly : plan.price_annual;
            const isFree = Number(price) <= 0;

            return (
              <Card
                key={plan.id}
                className={`bg-slate-900 border ${
                  plan.slug === "pro" ? "border-cyan-500/60 shadow-lg shadow-cyan-500/10" : "border-slate-800"
                } flex flex-col justify-between`}
              >
                <CardHeader>
                  <div className="flex items-center justify-between">
                    <CardTitle className="text-xl text-white">{plan.name}</CardTitle>
                    {isCurrent && <Badge className="bg-emerald-600">{t.currentPlan}</Badge>}
                  </div>
                  <p className="text-sm text-slate-400 mt-1">{plan.description}</p>
                  <div className="mt-4">
                    <span className="text-3xl font-bold text-white">{formatMoney(price, plan.currency)}</span>
                    {!isFree && (
                      <span className="text-sm text-slate-400 ml-1">
                        {interval === "monthly" ? t.perMonth : t.perYear}
                      </span>
                    )}
                  </div>
                </CardHeader>

                <CardContent className="space-y-4">
                  <ul className="space-y-2 text-sm text-slate-300">
                    <li className="flex items-center gap-2">
                      <Check className="w-4 h-4 text-cyan-400" />
                      Max Active Labs: {plan.max_active_labs}
                    </li>
                    <li className="flex items-center gap-2">
                      <Check className="w-4 h-4 text-cyan-400" />
                      Lab Runtime: {plan.max_lab_runtime_minutes} min
                    </li>
                    <li className="flex items-center gap-2">
                      <Check className="w-4 h-4 text-cyan-400" />
                      VM Profile: {plan.vm_resource_profile}
                    </li>
                    {plan.features.map((f) => (
                      <li key={f.feature_key} className="flex items-center gap-2">
                        <Check className="w-4 h-4 text-emerald-400" />
                        <span>
                          {f.feature_key}: <strong>{f.feature_value}</strong>
                        </span>
                      </li>
                    ))}
                  </ul>

                  <div className="pt-4 space-y-2">
                    {!isFree && accessToken && (
                      <Button
                        className="w-full"
                        disabled={checkoutMut.isPending || isCurrent}
                        onClick={() => checkoutMut.mutate(plan.slug)}
                      >
                        <CreditCard className="w-4 h-4 mr-2" />
                        {isCurrent ? t.currentPlan : t.subscribeNow}
                      </Button>
                    )}

                    {plan.is_trial_eligible && plan.trial_days > 0 && accessToken && !mySub && (
                      <Button
                        variant="outline"
                        className="w-full"
                        disabled={trialMut.isPending}
                        onClick={() => trialMut.mutate(plan.slug)}
                      >
                        {t.startTrial}
                      </Button>
                    )}

                    {!accessToken && (
                      <a href="/login" className="block w-full">
                        <Button variant="outline" className="w-full">
                          Tizimga kirish
                        </Button>
                      </a>
                    )}
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      </div>
    </div>
  );
}
