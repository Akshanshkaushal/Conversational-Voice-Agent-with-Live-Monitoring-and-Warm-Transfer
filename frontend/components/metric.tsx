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
    <div className="rounded border border-white/10 bg-white/[0.045] p-4">
      <div className="mb-3 flex items-center justify-between text-slate-400">
        <span className="text-xs font-semibold uppercase tracking-wide">{label}</span>
        <Icon size={17} />
      </div>
      <div className="truncate text-2xl font-bold text-white">{value}</div>
    </div>
  );
}
