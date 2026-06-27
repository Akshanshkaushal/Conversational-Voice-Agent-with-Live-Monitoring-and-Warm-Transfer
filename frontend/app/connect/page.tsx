"use client";

import { useMutation } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { Headphones, PhoneCall, Radio } from "lucide-react";
import { api } from "@/lib/api";
import { Panel } from "@/components/panel";
import { useCallStore } from "@/store/call-store";

export default function ConnectPage() {
  const router = useRouter();
  const { setActiveCall } = useCallStore();
  const create = useMutation({
    mutationFn: () => api.createCall(`browser-${Date.now()}`),
    onSuccess: (call) => {
      setActiveCall(call);
      router.push("/");
    },
  });

  return (
    <div className="grid min-h-[calc(100vh-48px)] place-items-center">
      <div className="w-full max-w-3xl space-y-5">
        <div>
          <h1 className="text-3xl font-bold text-white">Connect Call</h1>
          <p className="mt-2 text-sm leading-6 text-slate-400">
            Create a LiveKit-ready room and start Agent A. The browser text driver is available for deterministic demos.
          </p>
        </div>
        <Panel>
          <div className="grid gap-4 md:grid-cols-3">
            {[
              ["LiveKit room", "Secure room identity and token endpoint.", Radio],
              ["Agent A", "Greeting, memory, tools, and intent detection.", Headphones],
              ["Monitoring", "Transcript and state stream instantly.", PhoneCall],
            ].map(([title, body, Icon]) => (
              <div key={title as string} className="rounded border border-white/10 bg-black/[0.16] p-4">
                <Icon className="mb-4 text-brand" size={24} />
                <h2 className="font-bold text-white">{title as string}</h2>
                <p className="mt-2 text-sm leading-6 text-slate-400">{body as string}</p>
              </div>
            ))}
          </div>
          <button
            onClick={() => create.mutate()}
            className="focus-ring mt-6 inline-flex h-11 items-center gap-2 rounded bg-brand px-5 text-sm font-bold text-ink transition hover:bg-emerald-300"
          >
            <PhoneCall size={18} />
            Start Agent Call
          </button>
        </Panel>
      </div>
    </div>
  );
}
