import type { Metadata } from "next";
import "./globals.css";
import { Providers } from "./providers";
import { AppShell } from "@/components/layout/app-shell";

export const metadata: Metadata = {
  title: "Personal Cyber Academy — Cybersecurity Education Platform",
  description: "Amaliy kiberxavfsizlik kurslari, roadmaplar va izolyatsiyalangan virtual laboratoriyalar.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="uz" className="dark">
      <body className="bg-[#0B1220] text-slate-100 min-h-screen flex antialiased font-sans">
        <Providers>
          <AppShell>{children}</AppShell>
        </Providers>
      </body>
    </html>
  );
}
