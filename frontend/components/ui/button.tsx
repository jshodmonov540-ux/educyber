import * as React from "react";
import { cn } from "@/lib/utils";

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "default" | "cyan" | "violet" | "outline" | "ghost" | "destructive" | "danger" | "secondary";
  size?: "sm" | "md" | "lg" | "icon";
  isLoading?: boolean;
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  (
    {
      className,
      children,
      variant = "cyan",
      size = "md",
      isLoading = false,
      disabled,
      ...props
    },
    ref
  ) => {
    const baseStyles =
      "inline-flex items-center justify-center font-medium rounded-xl transition-all duration-200 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-offset-[#0B1220] disabled:opacity-50 disabled:cursor-not-allowed select-none";

    const variants = {
      default: "bg-[#00E5FF] text-[#0B1220] hover:bg-[#33EBFFAA] hover:shadow-cyan-glow font-semibold focus:ring-[#00E5FF]",
      cyan: "bg-[#00E5FF] text-[#0B1220] hover:bg-[#33EBFFAA] hover:shadow-cyan-glow font-semibold focus:ring-[#00E5FF]",
      violet:
        "bg-[#8B5CF6] text-white hover:bg-[#7C3AED] hover:shadow-violet-glow font-semibold focus:ring-[#8B5CF6]",
      secondary:
        "bg-[#131D31] text-slate-200 hover:bg-[#1A2642] border border-[rgba(255,255,255,0.08)] focus:ring-slate-500",
      outline:
        "border border-[#00E5FF] text-[#00E5FF] hover:bg-[#00E5FF15] focus:ring-[#00E5FF]",
      ghost:
        "text-slate-400 hover:text-white hover:bg-[rgba(255,255,255,0.06)] focus:ring-slate-400",
      destructive:
        "bg-[#EF4444] text-white hover:bg-[#DC2626] focus:ring-[#EF4444]",
      danger:
        "bg-[#EF4444] text-white hover:bg-[#DC2626] focus:ring-[#EF4444]",
    };

    const sizes = {
      sm: "text-xs px-3 py-1.5 gap-1.5",
      md: "text-sm px-4 py-2.5 gap-2",
      lg: "text-base px-6 py-3.5 gap-2.5",
      icon: "p-2.5 h-10 w-10",
    };

    return (
      <button
        ref={ref}
        disabled={disabled || isLoading}
        className={cn(baseStyles, variants[variant], sizes[size], className)}
        {...props}
      >
        {isLoading && (
          <svg
            className="animate-spin -ml-1 mr-2 h-4 w-4 text-current"
            xmlns="http://www.w3.org/2000/svg"
            fill="none"
            viewBox="0 0 24 24"
          >
            <circle
              className="opacity-25"
              cx="12"
              cy="12"
              r="10"
              stroke="currentColor"
              strokeWidth="4"
            ></circle>
            <path
              className="opacity-75"
              fill="currentColor"
              d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
            ></path>
          </svg>
        )}
        {children}
      </button>
    );
  }
);

Button.displayName = "Button";
