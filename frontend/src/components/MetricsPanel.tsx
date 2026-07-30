import {
  CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import type { SessionState, SignalScore } from "../types";
import "./MetricsPanel.css";

const SIGNAL_LABEL: Record<string, string> = {
  burstiness: "Sentence rhythm",
  opener_repetition: "Repeated openers",
  lexical_richness: "Vocab diversity",
  slop_lexicon: "LLM cliches",
  punctuation: "Punctuation tells",
  discourse_transitions: "Formal connectors",
  contractions: "Contractions",
  ngram_repetition: "Phrase repetition",
};

function scoreColor(v: number): string {
  if (v <= 0.33) return "var(--good)";
  if (v <= 0.6) return "var(--warning)";
  return "var(--critical)";
}

export default function MetricsPanel({ state }: { state: SessionState }) {
  const best = state.bestScore;
  const orig = state.originalScore;
  const delta = best != null && orig != null ? orig - best : null;

  const signals = [...state.signals].sort((a, b) => b.score * b.weight - a.score * a.weight);
  const chartData = state.scoreHistory.map((p) => ({
    pass: p.iteration,
    best: Math.round(p.best * 100),
    attempt: Math.round(p.ai * 100),
  }));

  return (
    <>
      {/* Hero AI-likeness meter */}
      <div className="card">
        <h2>AI-likeness</h2>
        <div className="hero">
          <span className="hero-num" style={{ color: scoreColor(best ?? 1) }}>
            {best != null ? `${Math.round(best * 100)}%` : "—"}
          </span>
          {delta != null && delta > 0.001 && (
            <span className="hero-delta">▼ {Math.round(delta * 100)} pts from original</span>
          )}
        </div>
        <Meter value={best ?? 0} />
        {orig != null && (
          <div className="meter-legend">
            <span>original {Math.round(orig * 100)}%</span>
            <span className="target">lower is more human</span>
          </div>
        )}
      </div>

      {/* Score trajectory */}
      {chartData.length > 1 && (
        <div className="card">
          <h2>Score across passes</h2>
          <div className="legend">
            <span><i className="sw best" /> best kept</span>
            <span><i className="sw att" /> attempt</span>
          </div>
          <ResponsiveContainer width="100%" height={150}>
            <LineChart data={chartData} margin={{ top: 6, right: 10, bottom: 0, left: -18 }}>
              <CartesianGrid stroke="var(--grid)" vertical={false} />
              <XAxis dataKey="pass" stroke="var(--muted)" fontSize={11}
                tickLine={false} axisLine={{ stroke: "var(--grid)" }} />
              <YAxis domain={[0, 100]} stroke="var(--muted)" fontSize={11}
                tickLine={false} axisLine={false} width={34} unit="%" />
              <Tooltip
                contentStyle={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: 8, fontSize: 12 }}
                labelStyle={{ color: "var(--text-2)" }}
                formatter={(v: number, n: string) => [`${v}%`, n === "best" ? "best kept" : "attempt"]}
                labelFormatter={(l) => `Pass ${l}`}
              />
              <Line type="monotone" dataKey="attempt" stroke="var(--muted)"
                strokeWidth={2} strokeDasharray="4 3" dot={{ r: 3 }} isAnimationActive={false} />
              <Line type="monotone" dataKey="best" stroke="var(--blue)"
                strokeWidth={2.5} dot={{ r: 3.5 }} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Meaning */}
      {state.meaningScore != null && (
        <div className="card">
          <h2>Meaning preserved</h2>
          <div className="row spread">
            <span className="mini-num" style={{ color: "var(--aqua)" }}>
              {Math.round(state.meaningScore * 100)}%
            </span>
          </div>
          <Meter value={1 - state.meaningScore} color="var(--aqua)" invert />
        </div>
      )}

      {/* Statistical signal breakdown */}
      {signals.length > 0 && (
        <div className="card">
          <h2>Detector signals</h2>
          <div className="bars">
            {signals.map((s) => (
              <SignalBar key={s.name} s={s} />
            ))}
          </div>
          <div className="hint" style={{ marginTop: 8 }}>
            Longer bar = stronger AI tell. These are computed, not guessed.
          </div>
        </div>
      )}

      {/* Prosecutor headline */}
      {state.forensic && (
        <div className="card">
          <h2>Prosecutor verdict</h2>
          <div className="row spread">
            <span className="mini-num" style={{ color: scoreColor(state.forensic.ai_likelihood) }}>
              {Math.round(state.forensic.ai_likelihood * 100)}% AI
            </span>
            <span className="hint">{state.forensic.evidence?.length || 0} clues</span>
          </div>
        </div>
      )}
    </>
  );
}

function Meter({ value, color, invert }: { value: number; color?: string; invert?: boolean }) {
  const pct = Math.max(0, Math.min(100, value * 100));
  const c = color || scoreColor(value);
  return (
    <div className="meter">
      <div className="meter-fill" style={{ width: `${invert ? 100 - pct : pct}%`, background: c }} />
    </div>
  );
}

function SignalBar({ s }: { s: SignalScore }) {
  return (
    <div className="sigbar" title={s.evidence}>
      <div className="sigbar-top">
        <span className="sigbar-name">{SIGNAL_LABEL[s.name] || s.name}</span>
        <span className="sigbar-val">{Math.round(s.score * 100)}</span>
      </div>
      <div className="sigbar-track">
        <div className="sigbar-fill" style={{ width: `${s.score * 100}%` }} />
      </div>
    </div>
  );
}
