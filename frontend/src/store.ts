import type {
  AgentName, IterationRecord, SessionState, TimelineMessage, WsEvent,
} from "./types";

export type Action =
  | { kind: "start"; text: string }
  | { kind: "event"; ev: WsEvent }
  | { kind: "stopped" }
  | { kind: "ws_error"; message: string }
  | { kind: "reset" };

export function initialState(originalText = ""): SessionState {
  return {
    seq: 0,
    status: "idle",
    originalText,
    bestText: originalText,
    currentIteration: 0,
    iterations: [],
    timeline: [],
    scoreHistory: [],
    signals: [],
  };
}

function msg(
  s: SessionState, agent: AgentName, iteration: number, kind: string,
  text: string, data?: any,
): TimelineMessage {
  return { id: s.seq, agent, iteration, kind, text, data };
}

// upsert the iteration record for iteration n
function withIteration(
  s: SessionState, n: number, patch: Partial<IterationRecord>,
): IterationRecord[] {
  const iters = [...s.iterations];
  const idx = iters.findIndex((it) => it.n === n);
  if (idx === -1) {
    iters.push({
      n, fromText: s.bestText, text: "", reasoning: "", streaming: false, ...patch,
    });
  } else {
    iters[idx] = { ...iters[idx], ...patch };
  }
  return iters;
}

export function reducer(state: SessionState, action: Action): SessionState {
  switch (action.kind) {
    case "reset":
      return initialState(state.originalText);
    case "start":
      return { ...initialState(action.text), status: "running" };
    case "stopped":
      return { ...state, status: state.status === "running" ? "idle" : state.status };
    case "ws_error":
      return { ...state, status: "error", errorMessage: action.message };
    case "event":
      return applyEvent(state, action.ev);
    default:
      return state;
  }
}

function applyEvent(s0: SessionState, ev: WsEvent): SessionState {
  const it = ev.iteration ?? s0.currentIteration;
  let s = { ...s0, seq: s0.seq + 1 };

  switch (ev.type) {
    case "node_start": {
      const t = [...s.timeline, msg(s, (ev.agent as AgentName) || "system", it, "status", ev.message || "")];
      return { ...s, timeline: t, currentIteration: it };
    }

    case "baseline": {
      const stat = ev.stat!;
      const t = [...s.timeline, msg(s, "ingest", 0, "baseline",
        `Baseline AI-likeness measured: ${(ev.ai_score! * 100).toFixed(0)}%`, ev)];
      return {
        ...s, timeline: t,
        originalScore: ev.ai_score, bestScore: ev.ai_score,
        bestText: ev.text || s.originalText,
        signals: stat?.signals || [],
        forensic: ev.forensic,
        scoreHistory: [{ iteration: 0, ai: ev.ai_score!, best: ev.ai_score!, meaning: 1, accepted: true }],
      };
    }

    case "plan": {
      const iters = withIteration(s, it, { plan: ev.plan, fromText: s.bestText, streaming: false });
      const signals = (ev.plan?.issues || []).map((i) => i.signal).join(", ");
      const t = [...s.timeline, msg(s, "planner", it, "plan",
        `Plan for pass ${it}: fix ${signals || "top issues"}`, ev.plan)];
      return { ...s, iterations: iters, timeline: t, currentIteration: it };
    }

    case "reasoning_token": {
      const cur = s.iterations.find((x) => x.n === it);
      const iters = withIteration(s, it, { reasoning: (cur?.reasoning || "") + (ev.text || "") });
      return { ...s, iterations: iters };
    }

    case "token_reset": {
      const iters = withIteration(s, it, { text: "", streaming: true });
      return { ...s, iterations: iters };
    }

    case "token": {
      const cur = s.iterations.find((x) => x.n === it);
      const iters = withIteration(s, it, { text: (cur?.text || "") + (ev.text || ""), streaming: true });
      return { ...s, iterations: iters, currentIteration: it };
    }

    case "humanized": {
      const iters = withIteration(s, it, { text: ev.text || "", streaming: false });
      return { ...s, iterations: iters };
    }

    case "stat_scores": {
      const iters = withIteration(s, it, { stat: ev.report });
      return { ...s, iterations: iters, signals: ev.report?.signals || s.signals };
    }

    case "forensic_evidence": {
      const iters = withIteration(s, it, { forensic: ev.report });
      const n = ev.report?.evidence?.length || 0;
      const t = [...s.timeline, msg(s, "forensic", it, "forensic",
        `Prosecutor: ${(((ev.report?.ai_likelihood ?? 0) * 100)).toFixed(0)}% AI — ${n} clue(s)`, ev.report)];
      return { ...s, iterations: iters, forensic: ev.report, timeline: t };
    }

    case "meaning_verdict": {
      const iters = withIteration(s, it, { meaning: ev.report });
      const sim = ev.report?.semantic_similarity;
      const missing = ev.report?.fact_missing || {};
      const missingCount = Object.values(missing).reduce((a: number, v: any) => a + (v?.length || 0), 0);
      const t = [...s.timeline, msg(s, "meaning", it, "meaning",
        `Meaning check: similarity ${sim != null ? (sim * 100).toFixed(0) + "%" : "?"}` +
        (missingCount ? `, ${missingCount} fact(s) at risk` : ", facts intact"), ev.report)];
      return { ...s, iterations: iters, timeline: t };
    }

    case "style_verdict": {
      const iters = withIteration(s, it, {});
      return { ...s, iterations: iters };
    }

    case "aggregate": {
      const iters = withIteration(s, it, {
        aiScore: ev.ai_score, meaningScore: ev.meaning_score, bestScore: ev.best_score,
      });
      return { ...s, iterations: iters, meaningScore: ev.meaning_score };
    }

    case "accept":
    case "rollback": {
      const accepted = ev.type === "accept";
      const cur = s.iterations.find((x) => x.n === it);
      const iters = withIteration(s, it, { accepted, reason: ev.reason });
      const newBestText = accepted ? (cur?.text || s.bestText) : s.bestText;
      const newBestScore = accepted ? (ev.ai_score ?? s.bestScore) : (ev.best_score ?? s.bestScore);
      const t = [...s.timeline, msg(s, "system", it, ev.type,
        (accepted ? "✓ Accepted — " : "↺ Rolled back — ") + (ev.reason || ""), ev)];
      const history = [...s.scoreHistory, {
        iteration: it, ai: ev.ai_score ?? 0, best: newBestScore ?? 0,
        meaning: ev.meaning_score ?? 1, accepted,
      }];
      return {
        ...s, iterations: iters, timeline: t, scoreHistory: history,
        bestText: newBestText, bestScore: newBestScore,
      };
    }

    case "final": {
      const t = [...s.timeline, msg(s, "system", it, "final",
        `Done — ${(ev.original_score! * 100).toFixed(0)}% → ${(ev.best_score! * 100).toFixed(0)}% over ${ev.iterations} pass(es) (${ev.stop_reason})`, ev)];
      return {
        ...s, timeline: t, status: "done",
        bestText: ev.best_text || s.bestText, bestScore: ev.best_score,
        final: {
          best_text: ev.best_text!, best_score: ev.best_score!,
          original_score: ev.original_score!, iterations: ev.iterations!,
          stop_reason: ev.stop_reason!,
        },
      };
    }

    case "error": {
      const t = [...s.timeline, msg(s, "system", it, "error", ev.message || "Error")];
      return { ...s, timeline: t, status: "error", errorMessage: ev.message };
    }

    case "run_complete": {
      if (s.status === "running") return { ...s, status: "done" };
      return s;
    }

    default:
      return s0;
  }
}
