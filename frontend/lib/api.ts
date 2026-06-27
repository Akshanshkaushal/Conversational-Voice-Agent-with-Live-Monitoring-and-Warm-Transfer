import type { Appointment, CallSession, MonitorEvent } from "./types";

function loopbackBase(protocol: "http" | "ws", port: number) {
  if (typeof window === "undefined") {
    return `${protocol}://localhost:${port}`;
  }
  return `${protocol}://${window.location.hostname}:${port}`;
}

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || loopbackBase("http", 8000);

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function parseError(response: Response) {
  const body = await response.text();
  let message = body || `Request failed: ${response.status}`;
  try {
    const parsed = JSON.parse(body) as { detail?: unknown };
    if (typeof parsed.detail === "string") {
      message = parsed.detail;
    }
  } catch {
    message = body || `Request failed: ${response.status}`;
  }
  return message;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  if (!response.ok) {
    throw new ApiError(await parseError(response), response.status);
  }
  return response.json() as Promise<T>;
}

async function postAudio(path: string, audio: Blob, filename: string) {
  const formData = new FormData();
  formData.append("file", audio, filename);
  const response = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    body: formData,
  });
  if (!response.ok) {
    throw new ApiError(await parseError(response), response.status);
  }
  return response.json() as Promise<CallSession>;
}

export const api = {
  createCall: (caller_identity = "browser-caller") =>
    request<CallSession>("/api/calls", {
      method: "POST",
      body: JSON.stringify({ caller_identity }),
    }),
  listCalls: () => request<CallSession[]>("/api/calls"),
  getCall: (id: string) => request<CallSession>(`/api/calls/${id}`),
  getEvents: (id: string) => request<MonitorEvent[]>(`/api/calls/${id}/events`),
  utterance: (id: string, text: string) =>
    request<CallSession>(`/api/calls/${id}/utterance`, {
      method: "POST",
      body: JSON.stringify({ text }),
    }),
  audioUtterance: (id: string, audio: Blob) =>
    postAudio(`/api/calls/${id}/audio-utterance`, audio, "caller.webm"),
  watcherAudioUtterance: (id: string, audio: Blob) =>
    postAudio(`/api/calls/${id}/watcher-audio-utterance`, audio, "watcher.webm"),
  tts: async (text: string) => {
    const response = await fetch(`${API_BASE}/api/calls/tts`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    });
    if (!response.ok) {
      throw new ApiError(await response.text(), response.status);
    }
    return response.blob();
  },
  watcherUtterance: (id: string, text: string, watcher_name = "Watcher") =>
    request<CallSession>(`/api/calls/${id}/watcher-utterance`, {
      method: "POST",
      body: JSON.stringify({ text, watcher_name }),
    }),
  takeOver: (id: string) => request<CallSession>(`/api/calls/${id}/takeover`, { method: "POST" }),
  returnControl: (id: string) =>
    request<CallSession>(`/api/calls/${id}/return-control`, { method: "POST" }),
  startTransfer: (id: string) =>
    request<CallSession>(`/api/calls/${id}/transfer`, {
      method: "POST",
      body: JSON.stringify({}),
    }),
  acceptTransfer: (id: string) =>
    request<CallSession>(`/api/calls/${id}/transfer/accept`, { method: "POST" }),
  declineTransfer: (id: string) =>
    request<CallSession>(`/api/calls/${id}/transfer/decline`, { method: "POST" }),
  endCall: (id: string) => request<CallSession>(`/api/calls/${id}/end`, { method: "POST" }),
  listAppointments: () => request<Appointment[]>("/api/appointments"),
};

export const wsBase = process.env.NEXT_PUBLIC_WS_BASE_URL || loopbackBase("ws", 8000);
