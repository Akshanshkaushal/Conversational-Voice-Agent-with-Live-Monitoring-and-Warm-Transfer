import { cn } from "@/lib/utils";

export function Panel({
  children,
  className,
}: Readonly<{ children: React.ReactNode; className?: string }>) {
  return (
    <section className={cn("rounded border border-white/10 bg-white/[0.055] p-4 shadow-soft", className)}>
      {children}
    </section>
  );
}
