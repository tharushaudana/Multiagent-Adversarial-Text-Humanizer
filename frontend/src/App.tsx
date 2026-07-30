import AgentTimeline from "./components/AgentTimeline";
import InputPanel from "./components/InputPanel";
import MetricsPanel from "./components/MetricsPanel";
import TextDiffView from "./components/TextDiffView";
import { useHumanizeSocket } from "./hooks/useHumanizeSocket";

export default function App() {
  const { state, start, stop } = useHumanizeSocket();
  const running = state.status === "running";

  const statusText =
    running ? "running" : state.status === "done" ? "complete"
      : state.status === "error" ? "error" : "idle";

  return (
    <div className="app">
      <header>
        <div>
          <h1>Adversarial Text Humanizer</h1>
          <div className="sub">Humanizer vs. a panel of AI-detectors — refined until it reads human and still means the same.</div>
        </div>
        <div className="row" style={{ gap: 14 }}>
          {state.bestScore != null && (
            <span className="sub">
              AI-likeness <b style={{ color: "var(--text)" }}>{Math.round((state.bestScore) * 100)}%</b>
            </span>
          )}
          <span className={"status-pill " + statusText}>{statusText}</span>
        </div>
      </header>

      {/* LEFT: controls */}
      <div className="col">
        <InputPanel onStart={start} onStop={stop} running={running} />
        {state.status === "error" && (
          <div className="card" style={{ borderColor: "var(--critical)" }}>
            <h2 style={{ color: "var(--critical)" }}>Error</h2>
            <div style={{ fontSize: 13, color: "var(--text-2)" }}>{state.errorMessage}</div>
          </div>
        )}
        {state.final && (
          <div className="card" style={{ borderColor: "var(--good)" }}>
            <h2 style={{ color: "var(--good)" }}>Result</h2>
            <div style={{ fontSize: 13, color: "var(--text-2)", lineHeight: 1.6 }}>
              {Math.round(state.final.original_score * 100)}% → <b style={{ color: "var(--text)" }}>{Math.round(state.final.best_score * 100)}%</b> AI-likeness
              <br />over {state.final.iterations} pass(es)
              <br /><span style={{ color: "var(--muted)" }}>stopped: {state.final.stop_reason}</span>
            </div>
            <button style={{ marginTop: 12, width: "100%" }}
              onClick={() => navigator.clipboard?.writeText(state.bestText)}>
              Copy humanized text
            </button>
          </div>
        )}
      </div>

      {/* CENTER: evolving text + live agent conversation */}
      <div className="col center" style={{ display: "flex", flexDirection: "column" }}>
        <div style={{ flex: "1.5 1 0", minHeight: 0 }}>
          <TextDiffView state={state} />
        </div>
        <div style={{ flex: "1 1 0", minHeight: 0, borderTop: "1px solid var(--border)", padding: 16, display: "flex" }}>
          <AgentTimeline state={state} />
        </div>
      </div>

      {/* RIGHT: live metrics */}
      <div className="col">
        <MetricsPanel state={state} />
      </div>
    </div>
  );
}
