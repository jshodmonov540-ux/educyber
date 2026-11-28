import * as React from "react";
import { cn } from "@/lib/utils";

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?:
    | "default"
    | "cyan"
    | "violet"
    | "success"
    | "warning"
    | "destructive"
    | "danger"
    | "neutral"
    | "secondary"
    | "outline";
}

export function Badge({
  className,
  variant = "cyan",
  ...props
}: BadgeProps) {
  const variants = {
    default: "bg-[#00E5FF1A] text-[#00E5FF] border border-[#00E5FF40]",
    cyan: "bg-[#00E5FF1A] text-[#00E5FF] border border-[#00E5FF40]",
    violet: "bg-[#8B5CF61A] text-[#8B5CF6] border border-[#8B5CF640]",
    success: "bg-[#22C55E1A] text-[#22C55E] border border-[#22C55E40]",
    warning: "bg-[#F59E0B1A] text-[#F59E0B] border border-[#F59E0B40]",
    destructive: "bg-[#EF44441A] text-[#EF4444] border border-[#EF444440]",
    danger: "bg-[#EF44441A] text-[#EF4444] border border-[#EF444440]",
    neutral: "bg-slate-800 text-slate-300 border border-slate-700",
    secondary: "bg-slate-800 text-slate-300 border border-slate-700",
    outline: "border border-slate-600 text-slate-300",
  };

  return (
    <span
      className={cn(
        "inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold tracking-wide select-none",
        variants[variant],
        className
      )}
      {...props}
    />
  );
}
