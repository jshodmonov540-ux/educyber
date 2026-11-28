import { AlertCircle, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";

interface ErrorStateProps {
  title?: string;
  message?: string;
  onRetry?: () => void;
}

export function ErrorState({
  title = "Xatolik yuz berdi",
  message = "Kutilmagan xatolik yuz berdi. Iltimos, qayta urinib ko'ring.",
  onRetry,
}: ErrorStateProps) {
  return (
    <div className="flex flex-col items-center justify-center p-8 text-center rounded-2xl bg-[#131D31] border border-[#EF444433] max-w-md mx-auto my-8">
      <div className="w-12 h-12 rounded-full bg-[#EF44441A] flex items-center justify-center text-[#EF4444] mb-4">
        <AlertCircle className="w-6 h-6" />
      </div>
      <h3 className="text-lg font-bold text-white mb-2">{title}</h3>
      <p className="text-sm text-slate-400 mb-6">{message}</p>
      {onRetry && (
        <Button variant="outline" size="sm" onClick={onRetry}>
          <RefreshCw className="w-4 h-4 mr-2" />
          Qayta urinish
        </Button>
      )}
    </div>
  );
}
