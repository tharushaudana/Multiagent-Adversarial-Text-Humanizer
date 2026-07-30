import { useEffect, useRef } from "react";
import type { AgentName, SessionState, TimelineMessage } from "../types";
import "./AgentTimeline.css";

const AGENT_LABEL: Record<AgentName, string> = {
  ingest: "Analyzer",
  planner: "Planner",
  humanizer: "Humanizer",
  statistical: "Stats",
  forensic: "Prosecutor",
  meaning: "Meaning",
  style: "Style",
  system: "Referee",
};

const AGENT_ICON: Record<AgentName, string> = {
  ingest: "🔍", planner: "🧭", humanizer: "✍️", statistical: "📊",
  forensic: "⚖️", meaning: "🧩", style: "🎭", system: "🏁",
};

export default function AgentTimeline({ state }: { state: SessionState }) {
  const endRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [state.timeline.length]);

  return (
    <div className="timeline card" style={{ flex: 1, display: "flex", flexDirection: "column", minHeight: 0 }}>
      <h2>Agent activity</h2>
      <div className="timeline-body scrolltext">
        {state.timeline.length === 0 && (
          <div className="tl-empty">The agents' back-and-forth will appear here, live.</div>
        )}
        {state.timeline.map((m) => (
          <MessageRow key={m.id} m={m} />
        ))}
        <div ref={endRef} />
      </div>
    </div>
  );
}

function MessageRow({ m }: { m: TimelineMessage }) {
  const agent = m.agent as AgentName;
  return (
    <div className={"tl-row " + m.kind} style={{ ["--agent" as any]: `var(--agent-${agent})` }}>
      <div className="tl-avatar" title={AGENT_LABEL[agent]}>{AGENT_ICON[agent]}</div>
      <div className="tl-content">
        <div className="tl-meta">
          <span className="tl-name">{AGENT_LABEL[agent]}</span>
          {m.iteration > 0 && <span className="tl-iter">pass {m.iteration}</span>}
        </div>
        <div className="tl-text">{m.text}</div>
        {m.kind === "plan" && m.data?.issues && (
          <ul className="tl-issues">
            {m.data.issues.slice(0, 4).map((i: any, k: number) => (
              <li key={k}><b>{i.signal}</b> — {i.instruction}</li>
            ))}
          </ul>
        )}
        {m.kind === "forensic" && m.data?.evidence && (
          <ul className="tl-evidence">
            {m.data.evidence.slice(0, 3).map((e: any, k: number) => (
              <li key={k}>
                <span className="sev" data-sev={e.severity}>{e.severity}</span>
                {e.evidence}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
