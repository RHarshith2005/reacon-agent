import { cn } from "@/lib/utils";

interface SkeletonProps extends React.HTMLAttributes<HTMLDivElement> {
  variant?: "default" | "circular" | "rectangular";
}

export function Skeleton({ className, variant = "default", ...props }: SkeletonProps) {
  return (
    <div
      className={cn(
        "animate-pulse rounded-md bg-muted",
        {
          "rounded-full h-10 w-10": variant === "circular",
          "h-4 w-full": variant === "rectangular",
        },
        className
      )}
      {...props}
    />
  );
}