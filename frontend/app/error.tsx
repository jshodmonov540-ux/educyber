"use client";

import { useEffect } from "react";
import { ErrorState } from "@/components/ui/error-state";

export default function ErrorBoundary({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error("Next.js Error Boundary caught:", error);
  }, [error]);

  return (
    <div className="flex h-[60vh] w-full items-center justify-center">
      <ErrorState
        title="Sahifani yuklashda xatolik yuz berdi"
        message={error.message || "Kutilmagan xatolik. Iltimos, qaytadan urinib ko'ring."}
        onRetry={reset}
      />
    </div>
  );
}
