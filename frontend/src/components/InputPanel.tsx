import { useEffect, useState } from "react";
import type { StartConfig } from "../hooks/useHumanizeSocket";

const API = (import.meta.env.VITE_API_URL as string) || "http://127.0.0.1:8000";

const SAMPLE =
  "Moreover, it is important to note that artificial intelligence plays a crucial " +
  "role in today's world. Furthermore, this transformative technology continues to " +
  "delve into new realms. Additionally, it is essential to leverage these robust and " +
  "seamless solutions. Consequently, organizations must navigate the complexities of " +
  "this ever-evolving landscape.";

interface ConfigData {
  models: { id: string; label: string }[];
  registers: string[];
  defaults: Record<string, any>;
}

export default function InputPanel({
  onStart, onStop, running,
}: {
  onStart: (cfg: StartConfig) => void;
  onStop: () => void;
  running: boolean;
}) {
  const [cfg, setCfg] = useState<ConfigData | null>(null);
  const [text, setText] = useState(SAMPLE);
  const [maxIter, setMaxIter] = useState(5);
  const [threshold, setThreshold] = useState(0.25);
  const [meaning, setMeaning] = useState(0.85);
  const [register, setRegister] = useState("natural, clear");
  const [model, setModel] = useState("auto");

  useEffect(() => {
    fetch(`${API}/config`)
      .then((r) => r.json())
      .then((d: ConfigData) => {
        setCfg(d);
        if (d.defaults?.register) setRegister(d.defaults.register);
      })
      .catch(() => {});
  }, []);

  const start = () =>
    onStart({
      text,
      max_iterations: maxIter,
      target_threshold: threshold,
      meaning_threshold: meaning,
      register,
      model_override: model === "auto" ? null : model,
    });

  const words = text.trim() ? text.trim().split(/\s+/).length : 0;

  return (
    <>
      <div className="card">
        <h2>Input text</h2>
        <textarea
          rows={9}
          value={text}
          onChange={(e) => setText(e.target.value)}
          disabled={running}
          placeholder="Paste AI-generated text to humanize…"
        />
        <div className="hint">{words} words</div>
      </div>

      <div className="card">
        <h2>Controls</h2>
        <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          <div>
            <div className="row spread">
              <label>Max iterations</label>
              <span className="slider-val">{maxIter}</span>
            </div>
            <input type="range" min={1} max={10} value={maxIter}
              disabled={running}
              onChange={(e) => setMaxIter(+e.target.value)} />
          </div>

          <div>
            <div className="row spread">
              <label>Target AI-likeness</label>
              <span className="slider-val">{(threshold * 100).toFixed(0)}%</span>
            </div>
            <input type="range" min={5} max={60} value={threshold * 100}
              disabled={running}
              onChange={(e) => setThreshold(+e.target.value / 100)} />
            <div className="hint">Stop once the text scores at or below this.</div>
          </div>

          <div>
            <div className="row spread">
              <label>Min meaning preserved</label>
              <span className="slider-val">{(meaning * 100).toFixed(0)}%</span>
            </div>
            <input type="range" min={60} max={99} value={meaning * 100}
              disabled={running}
              onChange={(e) => setMeaning(+e.target.value / 100)} />
            <div className="hint">Edits below this are rejected & rolled back.</div>
          </div>

          <div>
            <label>Target register</label>
            <select value={register} disabled={running}
              onChange={(e) => setRegister(e.target.value)}>
              {(cfg?.registers || [register]).map((r) => (
                <option key={r} value={r}>{r}</option>
              ))}
            </select>
          </div>

          <div>
            <label>Model</label>
            <select value={model} disabled={running}
              onChange={(e) => setModel(e.target.value)}>
              {(cfg?.models || [{ id: "auto", label: "Auto" }]).map((m) => (
                <option key={m.id} value={m.id}>{m.label}</option>
              ))}
            </select>
          </div>

          <div className="row">
            {!running ? (
              <button className="primary" style={{ flex: 1 }}
                onClick={start} disabled={!text.trim()}>
                ▶ Humanize
              </button>
            ) : (
              <button className="danger" style={{ flex: 1 }} onClick={onStop}>
                ■ Stop
              </button>
            )}
          </div>
        </div>
      </div>
    </>
  );
}
