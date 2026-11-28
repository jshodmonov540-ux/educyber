import { cn } from "@/lib/utils";

export function LoadingSpinner({
  className,
  size = "md",
}: {
  className?: string;
  size?: "sm" | "md" | "lg";
}) {
  const sizes = {
    sm: "h-4 w-4 border-2",
    md: "h-8 w-8 border-2",
    lg: "h-12 w-12 border-3",
  };

  return (
    <div className="flex items-center justify-center p-4">
      <div
        className={cn(
          "rounded-full border-[#00E5FF] border-t-transparent animate-spin",
          sizes[size],
          className
        )}
      />
    </div>
  );
}

export function Skeleton({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "animate-pulse rounded-xl bg-[#131D31]/80 border border-[rgba(255,255,255,0.05)]",
        className
      )}
      {...props}
    />
  );
}
