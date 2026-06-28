"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, Clock3, Gauge, Mic, PhoneCall, UsersRound, Wrench } from "lucide-react";
import { Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ApiError, api, wsBase } from "@/lib/api";
import type { CallSession, MonitorEvent, Transcript } from "@/lib/types";
import { formatDuration, parseApiDate } from "@/lib/utils";
import { useCallStore } from "@/store/call-store";
import { AgentCockpit } from "@/components/agent-cockpit";
import { CallControls } from "@/components/call-controls";
import { Metric } from "@/components/metric";
import { Panel } from "@/components/panel";
import { PostCallSummary } from "@/components/post-call-summary";
import { StatusBadge } from "@/components/status-badge";
import { TranscriptStream } from "@/components/transcript-stream";

type VoiceStatus = "idle" | "requesting" | "listening" | "processing" | "speaking" | "paused" | "error";

const LISTEN_WINDOW_MS = 14000;
const RESTART_DELAY_MS = 450;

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

function canUseVoice(call: CallSession | null) {
  return Boolean(call && call.status === "connected");
}

function callIsClosed(call: CallSession | null) {
  return Boolean(call && ["ended", "transferred"].includes(call.status));
}

function voiceLabel(status: VoiceStatus, call: CallSession | null) {
  if (!call) return "Idle";
  if (call.status === "transferring") return "Warm transfer";
  if (["ended", "transferred"].includes(call.status)) return "Call ended";
  if (call.takeover_active && status === "listening") return "Watcher listening";
  if (status === "requesting") return "Requesting mic";
  if (status === "listening") return "Listening";
  if (status === "processing") return "Thinking";
  if (status === "speaking") return "Speaking";
  if (status === "error") return "Mic error";
  if (status === "paused") return "Paused";
  return "Ready";
}

function latestToolActivity(events: MonitorEvent[]) {
  const toolEvent = [...events]
    .reverse()
    .find((event) => event.type === "ToolStarted" || event.type === "ToolFinished");
  const tool = typeof toolEvent?.payload.tool === "string" ? toolEvent.payload.tool : null;
  if (!toolEvent || !tool) return "No tool called yet";
  if (toolEvent.type === "ToolStarted") {
    if (tool === "check_availability") {
      return "calling tool: checking existing appointment database...";
    }
    if (tool === "book_appointment") return "calling tool: booking appointment...";
    if (tool === "warm_transfer") return "calling tool: warm transfer...";
    return `calling tool: ${tool}`;
  }
  if (tool === "check_availability") {
    return toolEvent.payload.available === true
      ? "existing appointment database checked: slot available"
      : "existing appointment database checked: slot unavailable";
  }
  if (tool === "book_appointment") return "booking tool completed";
  if (tool === "warm_transfer") return "warm transfer tool completed";
  return `${tool} completed`;
}

function actionLabel(call: CallSession | null, events: MonitorEvent[]) {
  const toolActivity = latestToolActivity(events);
  if (!call) return "Waiting for call";
  if (toolActivity.startsWith("calling tool:")) return toolActivity;
  if (call.active_tool === "check_availability") return "checking existing appointment database...";
  if (call.active_tool === "book_appointment") return "booking...";
  if (call.active_tool === "appointment_booked") return "appointment booked";
  if (call.active_tool === "availability_failed") return "slot unavailable";
  if (call.active_tool === "booking_failed") return "booking failed";
  if (call.active_tool === "warm_transfer") return "transferring...";
  if (call.status === "transferring") return "transferring...";
  if (call.transfer_state === "dialing_human") return "dialing human agent...";
  if (call.takeover_active) return "watcher takeover active";
  if (call.agent_state === "listening") return "listening...";
  if (call.agent_state === "thinking") return "thinking...";
  if (call.agent_state === "speaking") return "speaking...";
  return call.agent_state;
}

function toolLabel(tool: string | null | undefined) {
  if (tool === "check_availability") return "Checking existing appointment database";
  if (tool === "book_appointment") return "Booking appointment";
  if (tool === "appointment_booked") return "Appointment booked";
  if (tool === "availability_failed") return "Slot unavailable";
  if (tool === "booking_failed") return "Booking failed";
  if (tool === "warm_transfer") return "Warm transfer";
  return "Idle";
}

function eventSummary(event: MonitorEvent) {
  const tool = typeof event.payload.tool === "string" ? event.payload.tool : null;
  if (event.type === "ToolStarted" && tool === "check_availability") {
    return "Checking the existing appointment database for the requested slot.";
  }
  if (event.type === "ToolFinished" && tool === "check_availability") {
    return event.payload.available
      ? "Existing appointment database checked. Slot is available."
      : `Existing appointment database checked. ${String(event.payload.reason ?? "Slot unavailable.")}`;
  }
  if (event.type === "ToolStarted" && tool === "book_appointment") {
    return "Writing the appointment to the database.";
  }
  if (event.type === "ToolFinished" && tool === "book_appointment") {
    return `Appointment booked. Code: ${String(event.payload.booking_code ?? "not captured")}.`;
  }
  if (event.type === "TransferStarted") return "Asha started a warm transfer and sent the caller summary.";
  if (event.type === "TransferAccepted") return "Human accepted the transfer. Asha exited the call.";
  if (event.type === "TransferDeclined") return "Human declined. Asha returned to the caller.";
  if (event.type === "SummaryGenerated") return "Post-call summary generated.";
  if (event.type === "TranscriptReceived") {
    const speaker = String(event.payload.speaker ?? "speaker");
    const text = String(event.payload.text ?? "");
    return `${speaker}: ${text}`;
  }
  return JSON.stringify(event.payload);
}

function InfoGrid({ rows }: { rows: Array<[string, React.ReactNode]> }) {
  return (
    <dl className="grid gap-2 sm:grid-cols-2">
      {rows.map(([label, value]) => (
        <div key={label} className="min-w-0 rounded border border-white/[0.08] bg-black/[0.14] px-2.5 py-2">
          <dt className="truncate text-[11px] font-semibold uppercase tracking-wide text-slate-500">
            {label}
          </dt>
          <dd className="mt-1 min-w-0 break-words text-sm font-medium leading-5 text-white">
            {value || "Not captured"}
          </dd>
        </div>
      ))}
    </dl>
  );
}

export default function MonitorPage() {
  const queryClient = useQueryClient();
  const { activeCall, setActiveCall, events, pushEvent, resetEvents } = useCallStore();
  const [liveTranscripts, setLiveTranscripts] = useState<Transcript[]>([]);
  const [isRecording, setIsRecording] = useState(false);
  const [voiceStatus, setVoiceStatus] = useState<VoiceStatus>("idle");
  const [voiceBusy, setVoiceBusy] = useState(false);
  const [voiceError, setVoiceError] = useState<string | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const currentRef = useRef<CallSession | null>(null);
  const autoListenRef = useRef(false);
  const listenTimerRef = useRef<number | null>(null);
  const restartTimerRef = useRef<number | null>(null);
  const lastSpokenSequenceRef = useRef<number | null>(null);

  const callsQuery = useQuery({ queryKey: ["calls"], queryFn: api.listCalls, refetchInterval: 3500 });
  const liveCall = callsQuery.data?.find((item) => !callIsClosed(item)) ?? null;
  const call = activeCall ?? liveCall;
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
  const eventsQuery = useQuery({
    queryKey: ["events", call?.id],
    queryFn: () => api.getEvents(call!.id),
    enabled: Boolean(call?.id),
    refetchInterval: current && callIsClosed(current) ? false : 5000,
  });
  const eventFeed = events.length > 0 ? events : (eventsQuery.data ?? []);
  const displayVoiceStatus = voiceLabel(voiceStatus, current);
  const displayAction = actionLabel(current, eventFeed);
  const displayToolActivity = latestToolActivity(eventFeed);
  const currentClosed = callIsClosed(current);

  function clearListenTimers() {
    if (listenTimerRef.current) window.clearTimeout(listenTimerRef.current);
    if (restartTimerRef.current) window.clearTimeout(restartTimerRef.current);
    listenTimerRef.current = null;
    restartTimerRef.current = null;
  }

  function stopActiveRecorder() {
    const recorder = recorderRef.current;
    if (recorder?.state === "recording") recorder.stop();
    recorderRef.current = null;
    setIsRecording(false);
  }

  function stopVoiceLoop(status: VoiceStatus = "idle") {
    autoListenRef.current = false;
    clearListenTimers();
    stopActiveRecorder();
    setVoiceBusy(false);
    setVoiceStatus(status);
  }

  function scheduleNextListen(delay = RESTART_DELAY_MS) {
    if (restartTimerRef.current) window.clearTimeout(restartTimerRef.current);
    if (!autoListenRef.current || !canUseVoice(currentRef.current)) {
      setVoiceStatus(currentRef.current ? "paused" : "idle");
      return;
    }
    restartTimerRef.current = window.setTimeout(() => {
      void startListeningTurn();
    }, delay);
  }

  async function playSpeech(text: string) {
    setVoiceStatus("speaking");
    setVoiceBusy(true);
    try {
      const audioBlob = await api.tts(text);
      const url = URL.createObjectURL(audioBlob);
      const audio = new Audio(url);
      await new Promise<void>((resolve, reject) => {
        audio.onended = () => resolve();
        audio.onerror = () => reject(new Error("Could not play speech."));
        audio.play().catch(reject);
      });
      URL.revokeObjectURL(url);
    } catch (error) {
      setVoiceError(error instanceof Error ? error.message : "Could not play speech.");
    } finally {
      setVoiceBusy(false);
    }
  }

  async function playLatestAgentLine(callToSpeak: CallSession) {
    const lastAgentLine = [...(callToSpeak.transcripts ?? [])]
      .reverse()
      .find((line) => line.speaker === "agent");
    if (!lastAgentLine || lastAgentLine.sequence === lastSpokenSequenceRef.current) return;
    lastSpokenSequenceRef.current = lastAgentLine.sequence;
    await playSpeech(lastAgentLine.text);
  }

  async function processVoiceTurn(chunks: Blob[]) {
    setIsRecording(false);
    if (!autoListenRef.current) return;
    const active = currentRef.current;
    if (!active || !canUseVoice(active)) {
      setVoiceStatus("paused");
      return;
    }
    const audioBlob = new Blob(chunks, { type: "audio/webm" });
    if (audioBlob.size < 500) {
      scheduleNextListen();
      return;
    }

    setVoiceStatus("processing");
    setVoiceBusy(true);
    try {
      const updated = active.takeover_active
        ? await api.watcherAudioUtterance(active.id, audioBlob)
        : await api.audioUtterance(active.id, audioBlob);
      currentRef.current = updated;
      setActiveCall(updated);
      setLiveTranscripts(updated.transcripts ?? []);
      void queryClient.invalidateQueries({ queryKey: ["calls"] });
      void queryClient.invalidateQueries({ queryKey: ["call", updated.id] });
      if (!active.takeover_active) await playLatestAgentLine(updated);
    } catch (error) {
      const noSpeech =
        error instanceof ApiError &&
        error.status === 422 &&
        /did not detect speech|No audio was recorded/i.test(error.message);
      if (!noSpeech) {
        setVoiceStatus("error");
        setVoiceError(error instanceof Error ? error.message : "Could not process microphone audio.");
        autoListenRef.current = false;
        return;
      }
    } finally {
      setVoiceBusy(false);
    }

    scheduleNextListen();
  }

  async function startListeningTurn() {
    const active = currentRef.current;
    if (!autoListenRef.current || !canUseVoice(active) || recorderRef.current?.state === "recording") return;
    if (!navigator.mediaDevices?.getUserMedia) {
      setVoiceStatus("error");
      setVoiceError("This browser does not expose microphone capture.");
      autoListenRef.current = false;
      return;
    }

    setVoiceError(null);
    setVoiceStatus("requesting");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          autoGainControl: true,
          echoCancellation: true,
          noiseSuppression: true,
        },
      });
      const chunks: Blob[] = [];
      const mimeType = MediaRecorder.isTypeSupported("audio/webm") ? "audio/webm" : "";
      const recorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) chunks.push(event.data);
      };
      recorder.onstop = () => {
        stream.getTracks().forEach((track) => track.stop());
        recorderRef.current = null;
        void processVoiceTurn(chunks);
      };
      recorderRef.current = recorder;
      recorder.start();
      setIsRecording(true);
      setVoiceStatus("listening");
      listenTimerRef.current = window.setTimeout(() => {
        if (recorder.state === "recording") recorder.stop();
      }, LISTEN_WINDOW_MS);
    } catch (error) {
      setVoiceStatus("error");
      const message = error instanceof Error ? error.message : "Microphone permission failed.";
      const denied = /permission denied|notallowed|denied/i.test(message);
      setVoiceError(
        denied
          ? "Microphone permission denied. Allow microphone access for 127.0.0.1:3000, then click Start Call again."
          : message,
      );
      autoListenRef.current = false;
    }
  }

  useEffect(() => {
    if (!callNotFound) return;
    stopVoiceLoop("idle");
    setActiveCall(null);
    setLiveTranscripts([]);
    resetEvents();
    void queryClient.invalidateQueries({ queryKey: ["calls"] });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [callNotFound, queryClient, resetEvents, setActiveCall]);

  useEffect(() => {
    currentRef.current = current;
    if (!current) return;
    setActiveCall(current);
    setLiveTranscripts(current.transcripts ?? []);
    if (["ended", "transferred"].includes(current.status)) {
      stopVoiceLoop("idle");
      return;
    }
    if (autoListenRef.current && current.status === "connected" && voiceStatus === "paused" && !voiceBusy) {
      scheduleNextListen();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [current, setActiveCall, voiceBusy, voiceStatus]);

  useEffect(() => {
    return () => stopVoiceLoop("idle");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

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
      void queryClient.invalidateQueries({ queryKey: ["events", call.id] });
    };
    return () => socket.close();
  }, [call?.id, pushEvent, queryClient, resetEvents]);

  const startCall = useMutation({
    mutationFn: () => api.createCall(`browser-${Date.now()}`),
    onSuccess: (created) => {
      resumeVoice(created);
      void queryClient.invalidateQueries({ queryKey: ["calls"] });
    },
  });

  function resumeVoice(callToResume: CallSession) {
    lastSpokenSequenceRef.current = null;
    autoListenRef.current = true;
    currentRef.current = callToResume;
    setActiveCall(callToResume);
    setLiveTranscripts(callToResume.transcripts ?? []);
    setVoiceError(null);
    void playLatestAgentLine(callToResume).then(() => scheduleNextListen(150));
  }

  function handleStartCall() {
    startCall.mutate();
  }

  const latencyData = useMemo(
    () =>
      events.slice(-12).map((event, index) => ({
        name: index + 1,
        latency: event.type.includes("Tool") ? 420 : event.type.includes("Transcript") ? 180 : 260,
      })),
    [events],
  );

  return (
    <div className="space-y-3 xl:flex xl:h-[calc(100vh-2.5rem)] xl:min-h-0 xl:flex-col xl:overflow-hidden">
      <header className="flex shrink-0 flex-col justify-between gap-3 border-b border-white/10 pb-3 lg:flex-row lg:items-center">
        <div>
          <h1 className="text-2xl font-bold text-white">Live Monitoring</h1>
          <p className="mt-1 max-w-2xl text-sm leading-5 text-slate-400">
            Watch Asha handle calls, book appointments, pause for human takeover, and warm-transfer through Twilio.
          </p>
        </div>
        <div className="flex flex-wrap items-center justify-start gap-2 lg:justify-end">
          <button
            onClick={handleStartCall}
            disabled={startCall.isPending}
            className="focus-ring inline-flex h-10 items-center gap-2 rounded bg-brand px-4 text-sm font-bold text-ink transition hover:bg-emerald-300 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <PhoneCall size={18} />
            Start Call
          </button>
          <CallControls call={current} />
        </div>
      </header>

      {voiceError ? (
        <div className="rounded border border-rose-400/25 bg-rose-500/[0.12] px-4 py-3 text-sm text-rose-100">
          {voiceError}
        </div>
      ) : null}

      <AgentCockpit
        call={current}
        events={eventFeed}
        action={displayAction}
        toolActivity={displayToolActivity}
        voiceLabel={displayVoiceStatus}
        isRecording={isRecording}
      />

      <section className="grid shrink-0 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Metric label="Call Status" value={current?.status ?? "idle"} icon={Activity} />
        <Metric label="Agent State" value={current?.agent_state ?? "offline"} icon={Mic} />
        <Metric label="Intent" value={current?.detected_intent?.replaceAll("_", " ") ?? "none"} icon={Gauge} />
        <Metric label="Duration" value={formatDuration(elapsed)} icon={Clock3} />
      </section>

      <section className="grid min-h-0 gap-3 xl:flex-1 xl:grid-cols-[minmax(0,1fr)_minmax(360px,0.82fr)] xl:overflow-hidden">
        <Panel className="flex min-h-0 flex-col overflow-hidden">
          <div className="mb-3 flex items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-bold text-white">Transcript</h2>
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

          <div className="mb-3 flex items-center justify-between rounded border border-white/10 bg-black/[0.18] px-3 py-2 text-sm">
            <div className="flex items-center gap-2 font-semibold text-white">
              <span
                className={`size-2.5 rounded-full ${
                  isRecording ? "animate-pulse bg-brand" : voiceBusy ? "bg-amber" : "bg-slate-500"
                }`}
              />
              {displayVoiceStatus}
            </div>
            <span className="text-xs text-slate-400">
              {current?.takeover_active ? "Watcher takeover" : "Asha"}
            </span>
          </div>

          <TranscriptStream transcripts={liveTranscripts} className="xl:min-h-0 xl:flex-1" />
        </Panel>

        <div className="grid min-w-0 gap-3 lg:grid-cols-2 xl:h-full xl:grid-cols-1 xl:overflow-y-auto xl:pr-1">
          <Panel>
            <h2 className="mb-3 text-base font-bold text-white">Live State</h2>
            <InfoGrid
              rows={[
                ["Call Status", current?.status ?? "idle"],
                ["Agent State", current?.agent_state ?? "offline"],
                ["Detected Intent", current?.detected_intent?.replaceAll("_", " ") ?? "none"],
                ["Action", displayAction],
                ["Tool Activity", displayToolActivity],
                ["Transfer State", current?.transfer_state ?? "idle"],
                ["Takeover", current?.takeover_active ? "watcher speaking" : "Asha active"],
              ]}
            />
          </Panel>

          <Panel>
            <h2 className="mb-3 text-base font-bold text-white">Collected Information</h2>
            <InfoGrid
              rows={[
                ["Name", current?.collected_name],
                ["Reason", current?.collected_reason],
                ["Preferred Time", current?.collected_preferred_datetime],
                ["Contact", current?.collected_contact_number],
                ["Active Tool", toolLabel(current?.active_tool)],
              ]}
            />
          </Panel>

          <Panel className="lg:col-span-2 xl:col-span-1">
            <div className="mb-2 flex items-center justify-between">
              <h2 className="text-base font-bold text-white">Participants</h2>
              <UsersRound size={18} className="text-slate-400" />
            </div>
            <div className="grid gap-2 text-sm text-slate-300 sm:grid-cols-3 xl:grid-cols-1">
              <div className="flex justify-between">
                <span>Caller</span>
                <StatusBadge
                  value={current && !currentClosed ? "connected" : "ended"}
                />
              </div>
              <div className="flex justify-between">
                <span>Asha</span>
                <StatusBadge value={current?.agent_state ?? "ended"} />
              </div>
              <div className="flex justify-between">
                <span>Watcher</span>
                <StatusBadge value={current?.takeover_active ? "speaking" : "monitoring"} />
              </div>
            </div>
          </Panel>

          <Panel className="lg:col-span-2 xl:col-span-1">
            <div className="mb-2 flex items-center justify-between">
              <h2 className="text-base font-bold text-white">Latency</h2>
              <Wrench size={18} className="text-slate-400" />
            </div>
            <div className="h-24">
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

          <Panel className="lg:col-span-2 xl:col-span-1">
            <h2 className="mb-3 text-base font-bold text-white">Activity Log</h2>
            <div className="max-h-40 space-y-2 overflow-y-auto pr-1">
              {eventFeed.slice().reverse().map((event, index) => (
                <div key={`${event.created_at}-${index}`} className="rounded border border-white/10 bg-black/[0.16] p-2 text-xs">
                  <div className="font-bold text-white">{event.type}</div>
                  <div className="mt-1 break-words text-slate-400">{eventSummary(event)}</div>
                </div>
              ))}
            </div>
          </Panel>

          {current?.summary ? (
            <div className="lg:col-span-2 xl:col-span-1">
              <PostCallSummary call={current} compact />
            </div>
          ) : null}
        </div>
      </section>
    </div>
  );
}
