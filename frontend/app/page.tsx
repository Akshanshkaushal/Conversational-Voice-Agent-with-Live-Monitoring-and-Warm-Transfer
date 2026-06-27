"use client";

import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, Clock3, Gauge, Mic, PhoneCall, UsersRound, Wrench } from "lucide-react";
import { Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ApiError, api, wsBase } from "@/lib/api";
import type { CallSession, MonitorEvent, Transcript } from "@/lib/types";
import { formatDuration, parseApiDate } from "@/lib/utils";
import { useCallStore } from "@/store/call-store";
import { CallControls } from "@/components/call-controls";
import { Metric } from "@/components/metric";
import { Panel } from "@/components/panel";
import { StatusBadge } from "@/components/status-badge";
import { TranscriptStream } from "@/components/transcript-stream";

function useElapsed(call: CallSession | null) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const id = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, []);
  if (!call) return 0;
  const end = call.ended_at ? parseApiDate(call.ended_at).getTime() : now;
  return Math.max(0, Math.floor((end - parseApiDate(call.started_at).getTime()) / 1000));
}

export default function MonitorPage() {
  const queryClient = useQueryClient();
  const { activeCall, setActiveCall, events, pushEvent, resetEvents } = useCallStore();
  const [callerText, setCallerText] = useState("");
  const [watcherText, setWatcherText] = useState("");
  const [liveTranscripts, setLiveTranscripts] = useState<Transcript[]>([]);

  const callsQuery = useQuery({ queryKey: ["calls"], queryFn: api.listCalls, refetchInterval: 3500 });
  const call = activeCall ?? callsQuery.data?.find((item) => item.status !== "ended") ?? callsQuery.data?.[0] ?? null;
  const elapsed = useElapsed(call);

  const callQuery = useQuery({
    queryKey: ["call", call?.id],
    queryFn: () => api.getCall(call!.id),
    enabled: Boolean(call?.id),
    refetchInterval: 4000,
    retry: (failureCount, error) =>
      !(error instanceof ApiError && error.status === 404) && failureCount < 2,
  });
  const callNotFound = callQuery.error instanceof ApiError && callQuery.error.status === 404;
  const current = callNotFound ? null : (callQuery.data ?? call);

  useEffect(() => {
    if (!callNotFound) return;
    setActiveCall(null);
    setLiveTranscripts([]);
    resetEvents();
    void queryClient.invalidateQueries({ queryKey: ["calls"] });
  }, [callNotFound, queryClient, resetEvents, setActiveCall]);

  useEffect(() => {
    if (!current) return;
    setActiveCall(current);
    setLiveTranscripts(current.transcripts ?? []);
  }, [current, setActiveCall]);

  useEffect(() => {
    if (!call?.id) return;
    resetEvents();
    const socket = new WebSocket(`${wsBase}/ws/calls/${call.id}`);
    socket.onmessage = (message) => {
      const event = JSON.parse(message.data) as MonitorEvent;
      pushEvent(event);
      if (event.type === "TranscriptReceived") {
        const payload = event.payload as { speaker?: string; text?: string; sequence?: number };
        setLiveTranscripts((existing) => [
          ...existing,
          {
            id: `${event.created_at}-${payload.sequence ?? existing.length}`,
            speaker: payload.speaker ?? "unknown",
            text: payload.text ?? "",
            sequence: payload.sequence ?? existing.length,
            created_at: event.created_at,
          },
        ]);
      }
      void queryClient.invalidateQueries({ queryKey: ["call", call.id] });
    };
    return () => socket.close();
  }, [call?.id, pushEvent, queryClient, resetEvents]);

  const startCall = useMutation({
    mutationFn: () => api.createCall(`browser-${Date.now()}`),
    onSuccess: (created) => {
      setActiveCall(created);
      setLiveTranscripts(created.transcripts ?? []);
      void queryClient.invalidateQueries({ queryKey: ["calls"] });
    },
  });

  const sendCaller = useMutation({
    mutationFn: (text: string) => api.utterance(current!.id, text),
    onSuccess: () => {
      setCallerText("");
      void queryClient.invalidateQueries({ queryKey: ["call", current?.id] });
    },
  });

  const sendWatcher = useMutation({
    mutationFn: (text: string) => api.watcherUtterance(current!.id, text),
    onSuccess: () => {
      setWatcherText("");
      void queryClient.invalidateQueries({ queryKey: ["call", current?.id] });
    },
  });

  const latencyData = useMemo(
    () =>
      events.slice(-12).map((event, index) => ({
        name: index + 1,
        latency: event.type.includes("Tool") ? 420 : event.type.includes("Transcript") ? 180 : 260,
      })),
    [events],
  );

  return (
    <div className="space-y-5">
      <header className="flex flex-col justify-between gap-4 border-b border-white/10 pb-5 lg:flex-row lg:items-center">
        <div>
          <h1 className="text-3xl font-bold text-white">Live Monitoring</h1>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-400">
            Watch Agent A handle calls, book appointments, pause for human takeover, and warm-transfer through Twilio.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={() => startCall.mutate()}
            className="focus-ring inline-flex h-10 items-center gap-2 rounded bg-brand px-4 text-sm font-bold text-ink transition hover:bg-emerald-300"
          >
            <PhoneCall size={18} />
            Start Call
          </button>
          <CallControls call={current} />
        </div>
      </header>

      <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <Metric label="Call Status" value={current?.status ?? "idle"} icon={Activity} />
        <Metric label="Agent State" value={current?.agent_state ?? "offline"} icon={Mic} />
        <Metric label="Intent" value={current?.detected_intent?.replaceAll("_", " ") ?? "none"} icon={Gauge} />
        <Metric label="Duration" value={formatDuration(elapsed)} icon={Clock3} />
      </section>

      <section className="grid gap-5 lg:grid-cols-[1.45fr_0.85fr]">
        <Panel>
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-lg font-bold text-white">Transcript</h2>
              <div className="mt-1 flex flex-wrap gap-2">
                <StatusBadge value={current?.status ?? "idle"} />
                <StatusBadge value={current?.agent_state ?? "offline"} />
                <StatusBadge value={current?.transfer_state ?? "idle"} />
              </div>
            </div>
            <div className="text-right text-xs text-slate-400">
              <div>{current?.room_name ?? "No active room"}</div>
              <div>{current?.caller_identity ?? "Caller not connected"}</div>
            </div>
          </div>
          <TranscriptStream transcripts={liveTranscripts} />
          <div className="mt-4 grid gap-3 md:grid-cols-2">
            <form
              onSubmit={(event) => {
                event.preventDefault();
                if (callerText.trim() && current) sendCaller.mutate(callerText.trim());
              }}
              className="flex gap-2"
            >
              <input
                value={callerText}
                onChange={(event) => setCallerText(event.target.value)}
                placeholder="Caller says..."
                className="focus-ring h-11 min-w-0 flex-1 rounded border border-white/10 bg-black/20 px-3 text-sm text-white placeholder:text-slate-500"
              />
              <button className="focus-ring rounded bg-signal px-4 text-sm font-bold text-ink">Send</button>
            </form>
            <form
              onSubmit={(event) => {
                event.preventDefault();
                if (watcherText.trim() && current) sendWatcher.mutate(watcherText.trim());
              }}
              className="flex gap-2"
            >
              <input
                value={watcherText}
                onChange={(event) => setWatcherText(event.target.value)}
                placeholder="Watcher says..."
                className="focus-ring h-11 min-w-0 flex-1 rounded border border-white/10 bg-black/20 px-3 text-sm text-white placeholder:text-slate-500"
              />
              <button className="focus-ring rounded bg-amber px-4 text-sm font-bold text-ink">Speak</button>
            </form>
          </div>
        </Panel>

        <div className="space-y-5">
          <Panel>
            <h2 className="mb-4 text-lg font-bold text-white">Collected Information</h2>
            <dl className="space-y-3 text-sm">
              {[
                ["Name", current?.collected_name],
                ["Reason", current?.collected_reason],
                ["Preferred Time", current?.collected_preferred_datetime],
                ["Contact", current?.collected_contact_number],
                ["Active Tool", current?.active_tool],
              ].map(([label, value]) => (
                <div key={label} className="flex items-start justify-between gap-3 border-b border-white/[0.08] pb-3">
                  <dt className="text-slate-400">{label}</dt>
                  <dd className="max-w-[60%] text-right font-medium text-white">{value ?? "Not captured"}</dd>
                </div>
              ))}
            </dl>
          </Panel>

          <Panel>
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-lg font-bold text-white">Participants</h2>
              <UsersRound size={18} className="text-slate-400" />
            </div>
            <div className="space-y-2 text-sm text-slate-300">
              <div className="flex justify-between">
                <span>Caller</span>
                <StatusBadge
                  value={current && !["ended", "transferred"].includes(current.status) ? "connected" : "ended"}
                />
              </div>
              <div className="flex justify-between"><span>Agent A</span><StatusBadge value={current?.agent_state ?? "ended"} /></div>
              <div className="flex justify-between"><span>Watcher</span><StatusBadge value={current?.takeover_active ? "speaking" : "listening"} /></div>
            </div>
          </Panel>

          <Panel>
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-lg font-bold text-white">Latency</h2>
              <Wrench size={18} className="text-slate-400" />
            </div>
            <div className="h-36">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={latencyData}>
                  <XAxis dataKey="name" hide />
                  <YAxis hide domain={[0, 600]} />
                  <Tooltip contentStyle={{ background: "#111827", border: "1px solid rgba(255,255,255,.12)" }} />
                  <Line type="monotone" dataKey="latency" stroke="#38bdf8" strokeWidth={2} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </Panel>

          <Panel>
            <h2 className="mb-4 text-lg font-bold text-white">Activity Log</h2>
            <div className="max-h-72 space-y-2 overflow-y-auto pr-1">
              {events.slice().reverse().map((event, index) => (
                <div key={`${event.created_at}-${index}`} className="rounded border border-white/10 bg-black/[0.16] p-2 text-xs">
                  <div className="font-bold text-white">{event.type}</div>
                  <div className="mt-1 truncate text-slate-400">{JSON.stringify(event.payload)}</div>
                </div>
              ))}
            </div>
          </Panel>
        </div>
      </section>
    </div>
  );
}
