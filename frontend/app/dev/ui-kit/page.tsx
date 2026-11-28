import React from "react";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Layers, Terminal, Lock } from "lucide-react";

export default function DevUiKitPage() {
  if (process.env.NODE_ENV === "production") {
    return (
      <div className="max-w-xl mx-auto py-16 text-center space-y-3">
        <Lock className="w-10 h-10 text-slate-500 mx-auto" />
        <h1 className="text-xl font-bold text-white">Faqat ishlab chiqish muhiti uchun</h1>
        <p className="text-sm text-slate-400">
          Design Tokens &amp; UI Kit sahifasi production muhitida yopiq.
        </p>
      </div>
    );
  }

  return (
    <div className="max-w-6xl mx-auto space-y-6 pb-12">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold text-white flex items-center gap-2">
          <Layers className="w-6 h-6 text-[#00E5FF]" />
          Dizayn Tizimi (Design Tokens &amp; UI Kit)
        </h1>
        <Badge variant="violet">Development Preview</Badge>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Tugmalar (Buttons)</CardTitle>
          <CardDescription>
            Cyber Navy, Cyan va Violet accentlari bilan jihozlangan holatli tugmalar
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-3">
          <Button variant="cyan">Cyan Accent (Asosiy)</Button>
          <Button variant="violet">Violet Accent (Ikkinchi)</Button>
          <Button variant="secondary">Secondary Dark</Button>
          <Button variant="outline">Cyan Outline</Button>
          <Button variant="ghost">Ghost State</Button>
          <Button variant="destructive">Destructive Error</Button>
          <Button variant="cyan" isLoading>Yuklanmoqda...</Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Belgilar (Badges)</CardTitle>
          <CardDescription>
            Kurslar, lablar, xavflilik darajasi va statuslar uchun indikatorlar
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-2.5">
          <Badge variant="cyan">Cyan: Boshlang&apos;ich</Badge>
          <Badge variant="violet">Violet: SOC Analyst</Badge>
          <Badge variant="success">Success: Bajarildi</Badge>
          <Badge variant="warning">Warning: 10 daqiqa qoldi</Badge>
          <Badge variant="destructive">Error: Flag xato</Badge>
          <Badge variant="neutral">Neutral: Linux 22.04</Badge>
          <Badge variant="outline">Outline: 2 vCPU</Badge>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Kiritish maydonlari (Inputs)</CardTitle>
          <CardDescription>
            Fokus holatida Cyan effektiga ega zamonaviy inputlar
          </CardDescription>
        </CardHeader>
        <CardContent className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <Input placeholder="Foydalanuvchi nomi yoki email" />
          <Input placeholder="Qidiruv matnini kiriting..." icon={<Terminal className="w-4 h-4" />} />
        </CardContent>
      </Card>
    </div>
  );
}
