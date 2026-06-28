import { motion } from "framer-motion";
import type { Transcript } from "@/lib/types";
import { cn } from "@/lib/utils";

export function TranscriptStream({
  transcripts,
  className,
}: {
  transcripts: Transcript[];
  className?: string;
}) {
  return (
    <div className={cn("h-[min(46vh,360px)] overflow-y-auto pr-2", className)}>
      {transcripts.length === 0 ? (
        <div className="grid h-full place-items-center rounded border border-dashed border-white/15 text-sm text-slate-400">
          Transcript appears as the call begins.
        </div>
      ) : (
        <div className="space-y-3">
          {transcripts.map((line) => {
            const caller = line.speaker === "caller";
            const agent = line.speaker === "agent";
            return (
              <motion.div
                key={line.id}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                className={cn("flex", caller ? "justify-start" : "justify-end")}
              >
                <div
                  className={cn(
                    "max-w-[88%] break-words rounded p-2.5 text-sm leading-5 ring-1",
                    caller && "bg-sky-500/10 text-sky-50 ring-sky-400/20",
                    agent && "bg-emerald-500/10 text-emerald-50 ring-emerald-400/20",
                    !caller && !agent && "bg-amber-500/10 text-amber-50 ring-amber-400/20",
                  )}
                >
                  <div className="mb-1 text-[11px] font-bold uppercase tracking-wide opacity-70">
                    {line.speaker}
                  </div>
                  {line.text}
                </div>
              </motion.div>
            );
          })}
        </div>
      )}
    </div>
  );
}
