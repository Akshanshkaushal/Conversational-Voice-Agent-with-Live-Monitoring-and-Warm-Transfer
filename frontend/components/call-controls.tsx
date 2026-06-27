"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { PhoneForwarded, PhoneOff, RotateCcw, UserRoundCheck, UserRoundX } from "lucide-react";
import { useState } from "react";
import { api } from "@/lib/api";
import type { CallSession } from "@/lib/types";

function IconButton({
  label,
  onClick,
  disabled,
  children,
}: {
  label: string;
  onClick: () => void;
  disabled?: boolean;
  children: React.ReactNode;
}) {
  return (
    <button
      title={label}
      aria-label={label}
      disabled={disabled}
      onClick={onClick}
      className="focus-ring grid size-10 place-items-center rounded border border-white/10 bg-white/[0.08] text-slate-100 transition hover:bg-white/[0.14] disabled:cursor-not-allowed disabled:opacity-40"
    >
      {children}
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
    },
    onError: (err) => {
      setError(err instanceof Error ? err.message : "Action failed");
    },
  });
  const disabled = !call || mutate.isPending || ["ended", "transferred"].includes(call.status);

  return (
    <div className="flex max-w-xl flex-col gap-2">
      <div className="flex flex-wrap gap-2">
        <IconButton
          label={call?.takeover_active ? "Return control to AI" : "Take over call"}
          disabled={disabled}
          onClick={() => mutate.mutate(call?.takeover_active ? "return" : "takeover")}
        >
          {call?.takeover_active ? <RotateCcw size={18} /> : <UserRoundCheck size={18} />}
        </IconButton>
        <IconButton label="Start warm transfer" disabled={disabled} onClick={() => mutate.mutate("transfer")}>
          <PhoneForwarded size={18} />
        </IconButton>
        <IconButton label="Accept transfer" disabled={disabled} onClick={() => mutate.mutate("accept")}>
          <UserRoundCheck size={18} />
        </IconButton>
        <IconButton label="Decline transfer" disabled={disabled} onClick={() => mutate.mutate("decline")}>
          <UserRoundX size={18} />
        </IconButton>
        <IconButton label="End call" disabled={disabled} onClick={() => mutate.mutate("end")}>
          <PhoneOff size={18} />
        </IconButton>
      </div>
      {error ? (
        <div className="max-w-sm rounded border border-rose-400/25 bg-rose-500/[0.12] px-3 py-2 text-xs leading-5 text-rose-100">
          {error}
        </div>
      ) : null}
    </div>
  );
}
