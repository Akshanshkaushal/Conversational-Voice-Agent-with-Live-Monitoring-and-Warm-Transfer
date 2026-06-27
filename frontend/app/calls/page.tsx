"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { FileText } from "lucide-react";
import { api } from "@/lib/api";
import { formatDuration } from "@/lib/utils";
import { Panel } from "@/components/panel";
import { StatusBadge } from "@/components/status-badge";

export default function CallsPage() {
  const { data = [] } = useQuery({ queryKey: ["calls"], queryFn: api.listCalls });

  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-3xl font-bold text-white">Past Calls</h1>
        <p className="mt-2 text-sm text-slate-400">Call history, transfer outcomes, and post-call summaries.</p>
      </header>
      <Panel>
        {data.length === 0 ? (
          <div className="grid h-72 place-items-center text-center text-slate-400">
            <div>
              <FileText className="mx-auto mb-4 text-slate-500" size={36} />
              <div className="font-semibold text-white">No calls captured</div>
              <div className="mt-1 text-sm">Start a call from Monitor or Connect.</div>
            </div>
          </div>
        ) : (
          <div className="grid gap-3">
            {data.map((call) => (
              <Link
                key={call.id}
                href={`/calls/${call.id}`}
                className="rounded border border-white/10 bg-black/[0.16] p-4 transition hover:bg-white/[0.08]"
              >
                <div className="flex flex-col justify-between gap-3 md:flex-row md:items-center">
                  <div>
                    <div className="font-bold text-white">{call.room_name}</div>
                    <div className="mt-1 text-sm text-slate-400">
                      {call.caller_identity} · {new Date(call.started_at).toLocaleString()}
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusBadge value={call.status} />
                    <StatusBadge value={call.detected_intent} />
                    <span className="text-sm text-slate-400">
                      {formatDuration(call.summary?.duration_seconds ?? 0)}
                    </span>
                  </div>
                </div>
              </Link>
            ))}
          </div>
        )}
      </Panel>
    </div>
  );
}
