import { create } from "zustand";
import type { CallSession, MonitorEvent } from "@/lib/types";

type CallStore = {
  activeCall: CallSession | null;
  events: MonitorEvent[];
  setActiveCall: (call: CallSession | null) => void;
  pushEvent: (event: MonitorEvent) => void;
  resetEvents: () => void;
};

export const useCallStore = create<CallStore>((set) => ({
  activeCall: null,
  events: [],
  setActiveCall: (call) => set({ activeCall: call }),
  pushEvent: (event) => set((state) => ({ events: [...state.events.slice(-80), event] })),
  resetEvents: () => set({ events: [] }),
}));
