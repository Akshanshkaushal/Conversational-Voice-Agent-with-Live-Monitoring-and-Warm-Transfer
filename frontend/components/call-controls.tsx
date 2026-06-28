"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { PhoneForwarded, PhoneOff, RotateCcw, UserRoundCheck, UserRoundX } from "lucide-react";
import { useState } from "react";
import { api } from "@/lib/api";
import type { CallSession } from "@/lib/types";

function ActionButton({
  label,
  onClick,
  disabled,
  tone = "neutral",
  children,
}: {
  label: string;
  onClick: () => void;
  disabled?: boolean;
  tone?: "neutral" | "transfer" | "accept" | "decline" | "danger";
  children: React.ReactNode;
}) {
  const tones = {
    neutral: "border-white/10 bg-white/[0.08] text-slate-100 hover:bg-white/[0.14]",
    transfer: "border-sky-300/20 bg-sky-400/[0.1] text-sky-100 hover:bg-sky-400/[0.16]",
    accept: "border-emerald-300/20 bg-emerald-400/[0.1] text-emerald-100 hover:bg-emerald-400/[0.16]",
    decline: "border-rose-300/20 bg-rose-400/[0.1] text-rose-100 hover:bg-rose-400/[0.16]",
    danger: "border-orange-300/20 bg-orange-400/[0.1] text-orange-100 hover:bg-orange-400/[0.16]",
  };
  return (
    <button
      title={label}
      aria-label={label}
      disabled={disabled}
      onClick={onClick}
      className={`focus-ring inline-flex h-10 items-center gap-2 rounded border px-3 text-xs font-bold transition disabled:cursor-not-allowed disabled:opacity-40 ${tones[tone]}`}
    >
      {children}
      <span className="hidden sm:inline">{label}</span>
    </button>
  );
}

export function CallControls({ call }: { call: CallSession | null }) {
  const queryClient = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const mutate = useMutation({
    mutationFn: async (action: string) => {
      if (!call) return null;
      setError(null);
      if (action === "takeover") return api.takeOver(call.id);
      if (action === "return") return api.returnControl(call.id);
      if (action === "transfer") return api.startTransfer(call.id);
      if (action === "accept") return api.acceptTransfer(call.id);
      if (action === "decline") return api.declineTransfer(call.id);
      return api.endCall(call.id);
    },
    onSuccess: () => {
      if (call) void queryClient.invalidateQueries({ queryKey: ["call", call.id] });
      void queryClient.invalidateQueries({ queryKey: ["calls"] });
    },
    onError: (err) => {
      setError(err instanceof Error ? err.message : "Action failed");
    },
  });
  const disabled = !call || mutate.isPending || ["ended", "transferred"].includes(call.status);

  return (
    <div className="flex max-w-xl flex-col gap-2">
      <div className="flex flex-wrap gap-2">
        <ActionButton
          label={call?.takeover_active ? "Return" : "Take over"}
          disabled={disabled}
          onClick={() => mutate.mutate(call?.takeover_active ? "return" : "takeover")}
        >
          {call?.takeover_active ? <RotateCcw size={18} /> : <UserRoundCheck size={18} />}
        </ActionButton>
        <ActionButton
          label="Warm transfer"
          tone="transfer"
          disabled={disabled}
          onClick={() => mutate.mutate("transfer")}
        >
          <PhoneForwarded size={18} />
        </ActionButton>
        <ActionButton label="Accept" tone="accept" disabled={disabled} onClick={() => mutate.mutate("accept")}>
          <UserRoundCheck size={18} />
        </ActionButton>
        <ActionButton label="Decline" tone="decline" disabled={disabled} onClick={() => mutate.mutate("decline")}>
          <UserRoundX size={18} />
        </ActionButton>
        <ActionButton label="End" tone="danger" disabled={disabled} onClick={() => mutate.mutate("end")}>
          <PhoneOff size={18} />
        </ActionButton>
      </div>
      {error ? (
        <div className="max-w-sm rounded border border-rose-400/25 bg-rose-500/[0.12] px-3 py-2 text-xs leading-5 text-rose-100">
          {error}
        </div>
      ) : null}
    </div>
  );
}
