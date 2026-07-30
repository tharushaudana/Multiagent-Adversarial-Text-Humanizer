import { useEffect, useMemo, useRef, useState } from "react";
import { wordDiff } from "../lib/diff";
import type { SessionState } from "../types";
import "./TextDiffView.css";

export default function TextDiffView({ state }: { state: SessionState }) {
  const { iterations, originalText, currentIteration } = state;
  const [selected, setSelected] = useState<number>(0);
  const [base, setBase] = useState<"prev" | "orig">("prev");
  const bodyRef = useRef<HTMLDivElement>(null);

  // follow the active iteration while running
  useEffect(() => {
    if (state.status === "running") setSelected(currentIteration);
  }, [currentIteration, state.status]);

  const iter = iterations.find((x) => x.n === selected);
  const streaming = !!iter?.streaming;

  // auto-scroll while streaming
  useEffect(() => {
    if (streaming && bodyRef.current) bodyRef.current.scrollTop = bodyRef.current.scrollHeight;
  }, [iter?.text, streaming]);

  const view = useMemo(() => {
    if (selected === 0 || !iter) return { mode: "plain" as const, text: originalText };
    if (streaming) return { mode: "live" as const, text: iter.text };
    const from = base === "orig" ? originalText : iter.fromText;
    return { mode: "diff" as const, parts: wordDiff(from, iter.text) };
  }, [selected, iter, streaming, base, originalText]);

  const chips = [0, ...iterations.map((i) => i.n)];

  return (
    <div className="tdv">
      <div className="tdv-head">
        <div className="tdv-chips">
          {chips.map((n) => {
            const rec = iterations.find((i) => i.n === n);
            const cls = n === selected ? "chip active" : "chip";
            const mark =
              n === 0 ? "" : rec?.accepted === true ? " ✓" : rec?.accepted === false ? " ↺" : "";
            return (
              <button key={n} className={cls} onClick={() => setSelected(n)}>
                {n === 0 ? "Original" : `Pass ${n}${mark}`}
              </button>
            );
          })}
        </div>
        {selected > 0 && !streaming && (
          <div className="tdv-basetoggle">
            <span>diff vs</span>
            <button className={base === "prev" ? "mini active" : "mini"} onClick={() => setBase("prev")}>previous</button>
            <button className={base === "orig" ? "mini active" : "mini"} onClick={() => setBase("orig")}>original</button>
          </div>
        )}
      </div>

      <div className="tdv-body scrolltext" ref={bodyRef}>
        {view.mode === "plain" && <p className="prose">{view.text || "Paste text and press Humanize."}</p>}
        {view.mode === "live" && (
          <p className="prose">
            {view.text}
            <span className="caret" />
          </p>
        )}
        {view.mode === "diff" && (
          <p className="prose">
            {view.parts!.map((p, i) => (
              <span
                key={i}
                className={p.added ? "ins" : p.removed ? "del" : ""}
              >
                {p.value}
              </span>
            ))}
          </p>
        )}
      </div>

      {iter && selected > 0 && (
        <div className="tdv-foot">
          {iter.reasoning && <ReasoningDrawer text={iter.reasoning} live={streaming} />}
          {iter.accepted != null && (
            <span className={"verdict " + (iter.accepted ? "ok" : "no")}>
              {iter.accepted ? "✓ Accepted" : "↺ Rolled back"} · {iter.reason}
            </span>
          )}
        </div>
      )}
    </div>
  );
}

function ReasoningDrawer({ text, live }: { text: string; live: boolean }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="reasoning">
      <button className="mini" onClick={() => setOpen((o) => !o)}>
        {open ? "▾" : "▸"} humanizer reasoning {live && <span className="dot" />}
      </button>
      {open && <div className="reasoning-body scrolltext">{text}</div>}
    </div>
  );
}
