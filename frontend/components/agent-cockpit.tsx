import { Bot, CalendarCheck2, DatabaseZap, PhoneForwarded, RadioTower, UserCheck, UserX } from "lucide-react";
import type { CallSession, MonitorEvent } from "@/lib/types";
import { cn } from "@/lib/utils";

const steps = [
  {
    id: "collect",
    label: "Collect",
    icon: Bot,
  },
  {
    id: "check_availability",
    label: "DB Check",
    icon: DatabaseZap,
  },
  {
    id: "book_appointment",
    label: "Book",
    icon: CalendarCheck2,
  },
  {
    id: "warm_transfer",
    label: "Transfer",
    icon: PhoneForwarded,
  },
];

function stepState(stepId: string, call: CallSession | null, events: MonitorEvent[]) {
  if (!call) return "idle";
  if (stepId === "collect") {
    return call.collected_name || call.collected_reason || call.collected_preferred_datetime
      ? "done"
      : call.status === "connected"
        ? "active"
        : "idle";
  }
  if (stepId === "warm_transfer") {
    if (["accepted", "declined"].includes(call.transfer_state)) return "done";
    if (call.status === "transferring" || call.active_tool === "warm_transfer") return "active";
    return "idle";
  }
  const related = events.filter(
    (event) =>
      (event.type === "ToolStarted" || event.type === "ToolFinished") &&
      event.payload.tool === stepId,
  );
  if (related.some((event) => event.type === "ToolFinished")) return "done";
  if (call.active_tool === stepId || related.some((event) => event.type === "ToolStarted")) {
    return "active";
  }
  return "idle";
}

function ringClass(state: string) {
  if (state === "listening") return "ring-sky-400/50";
  if (state === "thinking") return "ring-amber-300/50";
  if (state === "speaking") return "ring-emerald-300/50";
  if (state === "paused") return "ring-violet-300/50";
  return "ring-white/15";
}

export function AgentCockpit({
  call,
  events,
  action,
  toolActivity,
  voiceLabel,
  isRecording,
}: {
  call: CallSession | null;
  events: MonitorEvent[];
  action: string;
  toolActivity: string;
  voiceLabel: string;
  isRecording: boolean;
}) {
  const state = call?.agent_state ?? "offline";
  const transferAccepted = call?.transfer_state === "accepted";
  const transferDeclined = call?.transfer_state === "declined";

  return (
    <section className="rounded border border-white/10 bg-[linear-gradient(135deg,rgba(20,184,166,0.14),rgba(15,23,42,0.68)_48%,rgba(79,70,229,0.12))] p-3 shadow-soft">
      <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
        <div className="flex min-w-0 items-center gap-3">
          <div
            className={cn(
              "relative grid size-14 shrink-0 place-items-center rounded-full bg-ink text-brand ring-4",
              ringClass(state),
            )}
          >
            <Bot size={28} />
            <span
              className={cn(
                "absolute -right-0.5 -top-0.5 size-3 rounded-full",
                isRecording ? "animate-ping bg-sky-300" : "bg-emerald-300",
              )}
            />
          </div>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-bold text-white">Asha</h2>
              <span className="rounded-full bg-black/25 px-2 py-1 text-[11px] font-semibold uppercase tracking-wide text-slate-300 ring-1 ring-white/10">
                {voiceLabel}
              </span>
            </div>
            <p className="mt-1 break-words text-sm leading-5 text-slate-200">{action}</p>
            <p className="mt-1 break-words text-xs text-slate-400">{toolActivity}</p>
          </div>
        </div>

        <div className="grid gap-2 sm:grid-cols-2">
          <div className="rounded border border-emerald-300/20 bg-emerald-400/[0.08] px-3 py-2">
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-emerald-200">
              <UserCheck size={14} />
              Accept
            </div>
            <p className="mt-1 text-xs leading-4 text-slate-300">
              Thanks. I will connect you with the caller now. Asha is leaving the call.
            </p>
          </div>
          <div className="rounded border border-rose-300/20 bg-rose-400/[0.08] px-3 py-2">
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-rose-200">
              <UserX size={14} />
              Decline
            </div>
            <p className="mt-1 text-xs leading-4 text-slate-300">
              The team isn&apos;t available right now. I can keep helping here or capture a callback request.
            </p>
          </div>
        </div>
      </div>

      <div className="mt-3 grid gap-2 sm:grid-cols-4">
        {steps.map((step) => {
          const Icon = step.icon;
          const stateForStep = stepState(step.id, call, events);
          return (
            <div
              key={step.id}
              className={cn(
                "flex items-center gap-2 rounded border px-2.5 py-2 text-xs font-semibold",
                stateForStep === "done" &&
                  "border-emerald-300/25 bg-emerald-400/[0.1] text-emerald-100",
                stateForStep === "active" &&
                  "border-sky-300/30 bg-sky-400/[0.12] text-sky-100",
                stateForStep === "idle" &&
                  "border-white/[0.08] bg-black/[0.12] text-slate-400",
              )}
            >
              <Icon size={15} />
              <span>{step.label}</span>
              {stateForStep === "active" ? (
                <RadioTower size={14} className="ml-auto animate-pulse" />
              ) : null}
            </div>
          );
        })}
      </div>

      {(transferAccepted || transferDeclined) && (
        <div className="mt-3 rounded border border-white/[0.08] bg-black/[0.18] px-3 py-2 text-xs text-slate-300">
          {transferAccepted
            ? "Human accepted. Asha exited and the call is marked transferred."
            : "Human declined. Asha returned to the caller with the unavailable-team message."}
        </div>
      )}
    </section>
  );
}
