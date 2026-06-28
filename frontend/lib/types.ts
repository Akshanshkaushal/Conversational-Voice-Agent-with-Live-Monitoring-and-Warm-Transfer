export type Transcript = {
  id: string;
  speaker: string;
  text: string;
  sequence: number;
  created_at: string;
};

export type CallSummary = {
  id: string;
  call_id: string;
  summary: string;
  customer_name: string | null;
  primary_intent: string;
  sentiment: string;
  appointment_id: string | null;
  transfer_occurred: boolean;
  duration_seconds: number;
  created_at: string;
};

export type CallSession = {
  id: string;
  room_name: string;
  caller_identity: string;
  status: string;
  agent_state: string;
  detected_intent: string;
  active_tool: string | null;
  collected_name: string | null;
  collected_contact_number: string | null;
  collected_reason: string | null;
  collected_preferred_datetime: string | null;
  takeover_active: boolean;
  transfer_state: string;
  transfer_summary: string | null;
  started_at: string;
  ended_at: string | null;
  transcripts: Transcript[];
  summary: CallSummary | null;
};

export type Appointment = {
  id: string;
  booking_code: string;
  call_id: string | null;
  customer_name: string;
  contact_number: string;
  reason: string;
  starts_at: string;
  ends_at: string;
  status: string;
  created_at: string;
  updated_at: string;
};

export type MonitorEvent = {
  type: string;
  call_id: string;
  payload: Record<string, unknown>;
  created_at: string;
};
