import type { LucideIcon } from "lucide-react";

export function Metric({
  label,
  value,
  icon: Icon,
}: {
  label: string;
  value: string;
  icon: LucideIcon;
}) {
  return (
    <div className="min-w-0 rounded border border-white/10 bg-white/[0.045] p-3">
      <div className="mb-2 flex items-center justify-between gap-2 text-slate-400">
        <span className="text-xs font-semibold uppercase tracking-wide">{label}</span>
        <Icon size={17} />
      </div>
      <div className="truncate text-xl font-bold text-white">{value}</div>
    </div>
  );
}
