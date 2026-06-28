"use client";

import { useQuery } from "@tanstack/react-query";
import { CalendarDays } from "lucide-react";
import { api } from "@/lib/api";
import { Panel } from "@/components/panel";
import { StatusBadge } from "@/components/status-badge";

export default function AppointmentsPage() {
  const { data = [] } = useQuery({ queryKey: ["appointments"], queryFn: api.listAppointments });

  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-3xl font-bold text-white">Appointments</h1>
        <p className="mt-2 text-sm text-slate-400">Confirmed, cancelled, and rescheduled bookings created by Asha.</p>
      </header>
      <Panel>
        {data.length === 0 ? (
          <div className="grid h-72 place-items-center text-center text-slate-400">
            <div>
              <CalendarDays className="mx-auto mb-4 text-slate-500" size={36} />
              <div className="font-semibold text-white">No appointments yet</div>
              <div className="mt-1 text-sm">Run a booking conversation to populate this list.</div>
            </div>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] text-left text-sm">
              <thead className="text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="pb-3">Code</th>
                  <th className="pb-3">Customer</th>
                  <th className="pb-3">Reason</th>
                  <th className="pb-3">Starts</th>
                  <th className="pb-3">Contact</th>
                  <th className="pb-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/10">
                {data.map((appointment) => (
                  <tr key={appointment.id}>
                    <td className="py-3 font-semibold text-brand">{appointment.booking_code}</td>
                    <td className="py-3 font-semibold text-white">{appointment.customer_name}</td>
                    <td className="py-3 text-slate-300">{appointment.reason}</td>
                    <td className="py-3 text-slate-300">{new Date(appointment.starts_at).toLocaleString()}</td>
                    <td className="py-3 text-slate-300">{appointment.contact_number}</td>
                    <td className="py-3"><StatusBadge value={appointment.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
}
