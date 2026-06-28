import type { CallSession } from "@/lib/types";
import { formatDuration } from "@/lib/utils";
import { Panel } from "@/components/panel";
import { StatusBadge } from "@/components/status-badge";

function cleanSummaryText(text: string) {
  return text
    .replace(/\*\*/g, "")
    .replace(/^[-*\s]+/, "")
    .replace(/\s+/g, " ")
    .trim();
}

function parseSummary(summary: string) {
  const rows = summary
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line) => cleanSummaryText(line))
    .filter((line) => !/^post-call summary:?$/i.test(line));

  const sections = rows
    .map((line) => {
      const match = line.match(/^([^:]{2,40}):\s*(.+)$/);
      if (!match) return null;
      return { label: match[1].trim(), value: match[2].trim() };
    })
    .filter((item): item is { label: string; value: string } => Boolean(item));

  if (sections.length > 0) return sections;
  const cleaned = cleanSummaryText(summary);
  return cleaned ? [{ label: "Overview", value: cleaned }] : [];
}

export function PostCallSummary({ call, compact = false }: { call: CallSession; compact?: boolean }) {
  const summary = call.summary;
  if (!summary) {
    return (
      <Panel>
        <h2 className="mb-2 text-base font-bold text-white">Post-call Summary</h2>
        <p className="text-sm text-slate-400">Summary is generated when the call ends.</p>
      </Panel>
    );
  }

  const sections = parseSummary(summary.summary);
  const highlights = [
    ["Customer", summary.customer_name ?? call.collected_name ?? "Not captured"],
    ["Intent", summary.primary_intent.replaceAll("_", " ")],
    ["Duration", formatDuration(summary.duration_seconds)],
    ["Transfer", summary.transfer_occurred ? "completed" : "none"],
  ];

  return (
    <Panel>
      <div className="mb-3 flex items-start justify-between gap-3">
        <div>
          <h2 className="text-base font-bold text-white">Post-call Summary</h2>
          <p className="mt-1 text-xs text-slate-500">Generated after the call ended</p>
        </div>
        <StatusBadge value={summary.sentiment} />
      </div>

      <div className="mb-3 grid gap-2 sm:grid-cols-2">
        {highlights.map(([label, value]) => (
          <div key={label} className="rounded border border-white/[0.08] bg-black/[0.14] px-2.5 py-2">
            <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
              {label}
            </div>
            <div className="mt-1 break-words text-sm font-medium capitalize text-white">{value}</div>
          </div>
        ))}
      </div>

      <div className={compact ? "max-h-44 overflow-y-auto pr-1" : "space-y-2"}>
        <div className="space-y-2">
          {sections.map((section) => (
            <div key={section.label} className="rounded border border-white/[0.08] bg-black/[0.16] p-3">
              <div className="text-[11px] font-semibold uppercase tracking-wide text-brand">
                {section.label}
              </div>
              <p className="mt-1 text-sm leading-5 text-slate-200">{section.value}</p>
            </div>
          ))}
        </div>
      </div>
    </Panel>
  );
}
