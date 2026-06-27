"use client";

import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Panel } from "@/components/panel";
import { StatusBadge } from "@/components/status-badge";
import { TranscriptStream } from "@/components/transcript-stream";

export default function CallDetailPage() {
  const params = useParams<{ id: string }>();
  const { data: call } = useQuery({ queryKey: ["call", params.id], queryFn: () => api.getCall(params.id) });
  const { data: events = [] } = useQuery({ queryKey: ["events", params.id], queryFn: () => api.getEvents(params.id) });

  if (!call) {
    return <div className="text-slate-400">Loading call...</div>;
  }

  return (
    <div className="space-y-5">
      <header className="flex flex-col justify-between gap-3 md:flex-row md:items-center">
        <div>
          <h1 className="text-3xl font-bold text-white">{call.room_name}</h1>
          <p className="mt-2 text-sm text-slate-400">{call.caller_identity}</p>
        </div>
        <div className="flex gap-2">
          <StatusBadge value={call.status} />
          <StatusBadge value={call.detected_intent} />
          <StatusBadge value={call.transfer_state} />
        </div>
      </header>

      <section className="grid gap-5 lg:grid-cols-[1.2fr_0.8fr]">
        <Panel>
          <h2 className="mb-4 text-lg font-bold text-white">Transcript</h2>
          <TranscriptStream transcripts={call.transcripts} />
        </Panel>
        <div className="space-y-5">
          <Panel>
            <h2 className="mb-3 text-lg font-bold text-white">Summary</h2>
            <p className="text-sm leading-6 text-slate-300">{call.summary?.summary ?? "Summary is generated when the call ends."}</p>
          </Panel>
          <Panel>
            <h2 className="mb-3 text-lg font-bold text-white">Timeline</h2>
            <div className="max-h-[420px] space-y-2 overflow-y-auto">
              {events.map((event) => (
                <div key={event.created_at + event.type} className="rounded border border-white/10 bg-black/[0.16] p-3 text-xs">
                  <div className="font-bold text-white">{event.type}</div>
                  <div className="mt-1 text-slate-500">{new Date(event.created_at).toLocaleString()}</div>
                  <div className="mt-2 break-words text-slate-300">{JSON.stringify(event.payload)}</div>
                </div>
              ))}
            </div>
          </Panel>
        </div>
      </section>
    </div>
  );
}
