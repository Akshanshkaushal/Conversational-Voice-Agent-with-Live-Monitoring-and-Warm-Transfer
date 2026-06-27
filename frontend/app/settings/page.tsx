import { KeyRound, Radio, ServerCog } from "lucide-react";
import { Panel } from "@/components/panel";

const settings = [
  ["Backend", "NEXT_PUBLIC_API_BASE_URL", process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000", ServerCog],
  ["WebSocket", "NEXT_PUBLIC_WS_BASE_URL", process.env.NEXT_PUBLIC_WS_BASE_URL ?? "ws://localhost:8000", Radio],
  ["Provider Mode", "LLM_PROVIDER", "Configured on backend .env", KeyRound],
];

export default function SettingsPage() {
  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-3xl font-bold text-white">Settings</h1>
        <p className="mt-2 text-sm text-slate-400">Runtime configuration for local demos and provider-backed deployments.</p>
      </header>
      <Panel>
        <div className="grid gap-4 md:grid-cols-3">
          {settings.map(([title, key, value, Icon]) => (
            <div key={key as string} className="rounded border border-white/10 bg-black/[0.16] p-4">
              <Icon className="mb-4 text-brand" size={24} />
              <div className="text-sm font-bold text-white">{title as string}</div>
              <div className="mt-2 text-xs uppercase tracking-wide text-slate-500">{key as string}</div>
              <div className="mt-2 break-words text-sm text-slate-300">{value as string}</div>
            </div>
          ))}
        </div>
      </Panel>
    </div>
  );
}
