"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Activity, CalendarDays, History, PhoneCall, Settings, ShieldCheck } from "lucide-react";
import { cn } from "@/lib/utils";

const items = [
  { href: "/", label: "Monitor", icon: Activity },
  { href: "/connect", label: "Connect", icon: PhoneCall },
  { href: "/appointments", label: "Appointments", icon: CalendarDays },
  { href: "/calls", label: "Past Calls", icon: History },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  return (
    <div className="min-h-screen">
      <aside className="fixed inset-y-0 left-0 z-20 hidden w-64 border-r border-white/10 bg-ink/[0.88] px-4 py-5 backdrop-blur xl:block">
        <div className="mb-8 flex items-center gap-3">
          <div className="grid size-10 place-items-center rounded bg-brand text-ink">
            <ShieldCheck size={22} />
          </div>
          <div>
            <div className="text-sm font-bold uppercase tracking-wide text-white">Agent A</div>
            <div className="text-xs text-slate-400">Live operations</div>
          </div>
        </div>
        <nav className="space-y-1">
          {items.map((item) => {
            const active = pathname === item.href;
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "flex h-11 items-center gap-3 rounded px-3 text-sm font-medium text-slate-300 transition hover:bg-white/[0.08] hover:text-white",
                  active && "bg-white/10 text-white ring-1 ring-white/10",
                )}
              >
                <Icon size={18} />
                {item.label}
              </Link>
            );
          })}
        </nav>
      </aside>
      <main className="xl:pl-64">
        <div className="mx-auto max-w-7xl px-4 py-5 sm:px-6 lg:px-8">{children}</div>
      </main>
    </div>
  );
}
