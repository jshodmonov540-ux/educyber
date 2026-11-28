import { LoadingSpinner } from "@/components/ui/loading";

export default function Loading() {
  return (
    <div className="flex h-[60vh] w-full items-center justify-center">
      <div className="flex flex-col items-center gap-3">
        <LoadingSpinner size="lg" />
        <p className="text-xs text-slate-400 font-mono tracking-widest uppercase animate-pulse">
          Tizim yuklanmoqda...
        </p>
      </div>
    </div>
  );
}
