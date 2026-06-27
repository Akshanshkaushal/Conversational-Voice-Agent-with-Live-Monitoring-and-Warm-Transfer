import { cn } from "@/lib/utils";

const tones: Record<string, string> = {
  connected: "bg-emerald-500/[0.14] text-emerald-200 ring-emerald-400/30",
  listening: "bg-sky-500/[0.14] text-sky-200 ring-sky-400/30",
  thinking: "bg-amber-500/[0.14] text-amber-200 ring-amber-400/30",
  speaking: "bg-violet-500/[0.14] text-violet-200 ring-violet-400/30",
  transferring: "bg-orange-500/[0.14] text-orange-200 ring-orange-400/30",
  ended: "bg-slate-500/[0.14] text-slate-200 ring-slate-400/30",
  accepted: "bg-emerald-500/[0.14] text-emerald-200 ring-emerald-400/30",
  declined: "bg-rose-500/[0.14] text-rose-200 ring-rose-400/30",
};

export function StatusBadge({ value, className }: { value: string; className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex h-7 items-center rounded px-2.5 text-xs font-semibold capitalize ring-1",
        tones[value] ?? "bg-slate-500/[0.14] text-slate-200 ring-slate-400/30",
        className,
      )}
    >
      {value.replaceAll("_", " ")}
    </span>
  );
}
