export type MonetizationLocale = "uz" | "ru" | "en";

export const MONETIZATION_I18N: Record<
  MonetizationLocale,
  {
    pricingTitle: string;
    pricingSubtitle: string;
    monthly: string;
    annual: string;
    saveBadge: string;
    startTrial: string;
    subscribeNow: string;
    currentPlan: string;
    perMonth: string;
    perYear: string;
    freeForever: string;
    selectProvider: string;
    paymeLabel: string;
    clickLabel: string;
    sandboxNotice: string;
    subscriptionTitle: string;
    noSubscription: string;
    statusLabel: string;
    validUntil: string;
    cancelAtPeriodEnd: string;
    cancelImmediate: string;
    cancelledNotice: string;
    paymentHistory: string;
    noPayments: string;
    referralTitle: string;
    referralCode: string;
    applyReferral: string;
    referralPlaceholder: string;
    totalReferrals: string;
    qualifiedReferrals: string;
    rewardDays: string;
    adminTitle: string;
    grossRevenue: string;
    totalRefunded: string;
    netRevenue: string;
    activeSubs: string;
    trialSubs: string;
    refundAction: string;
    expireSweep: string;
  }
> = {
  uz: {
    pricingTitle: "Tariflar va Obuna Rejalari",
    pricingSubtitle: "Personal Cyber Academy bilan kiberxavfsizlik ko'nikmalaringizni keyingi bosqichga olib chiqing.",
    monthly: "Oylik",
    annual: "Yillik",
    saveBadge: "2 oy tejamkorlik",
    startTrial: "7 kunlik bepul sinov",
    subscribeNow: "Obuna bo'lish",
    currentPlan: "Joriy tarif",
    perMonth: "/ oy",
    perYear: "/ yil",
    freeForever: "Doimiy bepul",
    selectProvider: "To'lov tizimini tanlang",
    paymeLabel: "Payme orqali to'lash",
    clickLabel: "Click orqali to'lash",
    sandboxNotice: "To'lov provayderi hozirda Sandbox / sozlanmagan rejimda. Haqiqiy tranzaksiya uchun merchant kalitlari talab qilinadi.",
    subscriptionTitle: "Mening Obunam va To'lovlar",
    noSubscription: "Sizda hozircha faol obuna mavjud emas.",
    statusLabel: "Holat",
    validUntil: "Amal qilish muddati",
    cancelAtPeriodEnd: "Davr oxirida bekor qilish",
    cancelImmediate: "Darhol bekor qilish",
    cancelledNotice: "Obuna davr oxirida bekor qilinishi belgilangan.",
    paymentHistory: "To'lovlar tarixi",
    noPayments: "Hozircha to'lovlar mavjud emas.",
    referralTitle: "Referal Dasturi",
    referralCode: "Sizning referal kodingiz",
    applyReferral: "Kodni qo'llash",
    referralPlaceholder: "PCA-XXXXXXXX",
    totalReferrals: "Jami takliflar",
    qualifiedReferrals: "Tasdiqlangan (to'lov qilgan)",
    rewardDays: "Olingan bonus kunlar",
    adminTitle: "Monetizatsiya va Moliyaviy Boshqaruv",
    grossRevenue: "Umumiy tushum",
    totalRefunded: "Qaytarilgan summa",
    netRevenue: "Sof daromad",
    activeSubs: "Faol obunalar",
    trialSubs: "Sinov obunalari",
    refundAction: "Qaytarish (Refund)",
    expireSweep: "Muddati tugaganlarni yopish",
  },
  ru: {
    pricingTitle: "Тарифы и Подписки",
    pricingSubtitle: "Развивайте навыки кибербезопасности с Personal Cyber Academy.",
    monthly: "Ежемесячно",
    annual: "Ежегодно",
    saveBadge: "Экономия 2 месяца",
    startTrial: "7 дней бесплатно",
    subscribeNow: "Оформить подписку",
    currentPlan: "Текущий тариф",
    perMonth: "/ мес",
    perYear: "/ год",
    freeForever: "Бесплатно навсегда",
    selectProvider: "Выберите способ оплаты",
    paymeLabel: "Оплатить через Payme",
    clickLabel: "Оплатить через Click",
    sandboxNotice: "Платёжный провайдер работает в режиме Sandbox / не настроен. Для реальных платежей требуются ключи мерчанта.",
    subscriptionTitle: "Моя подписка и платежи",
    noSubscription: "У вас пока нет активной подписки.",
    statusLabel: "Статус",
    validUntil: "Действует до",
    cancelAtPeriodEnd: "Отменить в конце периода",
    cancelImmediate: "Отменить немедленно",
    cancelledNotice: "Подписка будет отменена по окончании текущего периода.",
    paymentHistory: "История платежей",
    noPayments: "Платежей пока нет.",
    referralTitle: "Реферальная программа",
    referralCode: "Ваш реферальный код",
    applyReferral: "Применить код",
    referralPlaceholder: "PCA-XXXXXXXX",
    totalReferrals: "Всего приглашено",
    qualifiedReferrals: "Оплативших",
    rewardDays: "Бонусные дни",
    adminTitle: "Управление монетизацией и финансами",
    grossRevenue: "Валовая выручка",
    totalRefunded: "Возвраты",
    netRevenue: "Чистая выручка",
    activeSubs: "Активные подписки",
    trialSubs: "Пробные подписки",
    refundAction: "Возврат (Refund)",
    expireSweep: "Закрыть истёкшие",
  },
  en: {
    pricingTitle: "Pricing & Subscription Plans",
    pricingSubtitle: "Level up your cybersecurity skills with Personal Cyber Academy.",
    monthly: "Monthly",
    annual: "Annual",
    saveBadge: "Save 2 months",
    startTrial: "7-day free trial",
    subscribeNow: "Subscribe Now",
    currentPlan: "Current Plan",
    perMonth: "/ mo",
    perYear: "/ yr",
    freeForever: "Free forever",
    selectProvider: "Select Payment Provider",
    paymeLabel: "Pay with Payme",
    clickLabel: "Pay with Click",
    sandboxNotice: "Payment provider is currently in Sandbox / unconfigured mode. Live transactions require merchant credentials.",
    subscriptionTitle: "My Subscription & Billing",
    noSubscription: "You do not have an active subscription yet.",
    statusLabel: "Status",
    validUntil: "Valid Until",
    cancelAtPeriodEnd: "Cancel at Period End",
    cancelImmediate: "Cancel Immediately",
    cancelledNotice: "Subscription is scheduled to cancel at the end of the billing period.",
    paymentHistory: "Payment History",
    noPayments: "No payments found yet.",
    referralTitle: "Referral Program",
    referralCode: "Your Referral Code",
    applyReferral: "Apply Code",
    referralPlaceholder: "PCA-XXXXXXXX",
    totalReferrals: "Total Referrals",
    qualifiedReferrals: "Qualified (Paid)",
    rewardDays: "Reward Days Earned",
    adminTitle: "Monetization & Financial Operations",
    grossRevenue: "Gross Revenue",
    totalRefunded: "Total Refunded",
    netRevenue: "Net Revenue",
    activeSubs: "Active Subscriptions",
    trialSubs: "Trialing Subscriptions",
    refundAction: "Issue Refund",
    expireSweep: "Run Expiration Sweep",
  },
};
