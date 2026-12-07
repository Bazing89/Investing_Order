import { useEffect, useMemo, useRef, useState } from "react";
import type { EmbeddingGroupBy, EmbeddingPoint } from "../../api/embeddings";
import { useEmbeddingMap } from "../../hooks/useEmbeddingMap";
import "../../styles/embeddings.css";

// Plotly.js has no named templates (those are Python-only), so these are plotly_dark's values.
const DARK = {
  background: "#111111",
  font: "#f2f5fa",
  grid: "#283442",
  colorway: ["#636efa", "#EF553B", "#00cc96", "#ab63fa", "#FFA15A", "#19d3f3", "#FF6692", "#B6E880", "#FF97FF", "#FECB52"],
};

const escapeHtml = (text: string) => text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

// Hover labels don't wrap on their own: break the preview into ~60 character lines.
export function wrapPreview(text: string, width = 60) {
  const lines: string[] = [];
  let line = "";
  for (const word of text.replace(/\s+/g, " ").trim().split(" ")) {
    if (line && line.length + word.length + 1 > width) { lines.push(line); line = ""; }
    line = line ? `${line} ${word}` : word;
  }
  if (line) lines.push(line);
  return lines.map(escapeHtml).join("<br>");
}

// A different colour for every employee or persona: plotly_dark's ten first, then hues spread by the golden
// angle so an 11th persona doesn't repeat the 1st (Plotly's colorway would cycle).
export function personaColor(index: number) {
  if (index < DARK.colorway.length) return DARK.colorway[index];
  const hue = Math.round((index * 137.508) % 360);
  const lightness = 55 + ((index - DARK.colorway.length) % 3) * 10;
  return `hsl(${hue}, 75%, ${lightness}%)`;
}

// One trace per employee or persona, so each has its own colour and the legend can toggle it.
export function buildTraces(points: EmbeddingPoint[]) {
  const groups = new Map<string, EmbeddingPoint[]>();
  for (const point of points) groups.set(point.category, [...(groups.get(point.category) ?? []), point]);
  return [...groups.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([name, group], index) => ({
    type: "scatter3d",
    mode: "markers",
    name,
    x: group.map(p => p.x),
    y: group.map(p => p.y),
    z: group.map(p => p.z),
    customdata: group.map(p => wrapPreview(p.text_preview)),
    hovertemplate: "<b>%{fullData.name}</b><br>%{customdata}<extra></extra>",
    marker: { size: 3, opacity: 0.85, color: personaColor(index) },
  }));
}

const axis = { title: { text: "" }, showticklabels: false, gridcolor: DARK.grid, zerolinecolor: DARK.grid, showbackground: false };
const LAYOUT = {
  paper_bgcolor: DARK.background,
  plot_bgcolor: DARK.background,
  font: { color: DARK.font },
  colorway: DARK.colorway,
  margin: { l: 0, r: 0, t: 0, b: 0 },
  legend: { x: 0.01, y: 0.99, bgcolor: "rgba(17,17,17,0.6)" },
  hoverlabel: { align: "left" },
  scene: { dragmode: "orbit", xaxis: axis, yaxis: axis, zaxis: axis, bgcolor: DARK.background },
};
const CONFIG = { responsive: true, displaylogo: false };

const GROUPS: { value: EmbeddingGroupBy; label: string; noun: [string, string] }[] = [
  { value: "employee", label: "Employee knowledge", noun: ["employee", "employees"] },
  { value: "persona", label: "Persona knowledge", noun: ["persona", "personas"] },
];

// What the backend is doing at each progress stage (see EmbeddingMap/projection.py).
const STAGES: Record<string, string> = {
  starting: "Starting…",
  waiting: "Waiting for another map to finish…",
  loading: "Loading chunk embeddings…",
  reducing: "Reducing dimensions (PCA)…",
  neighbours: "Finding neighbours… the first run after a restart can take up to a minute.",
  layout: "Laying out points in 3D (UMAP)…",
  grouping: "Grouping chunks by persona…",
  done: "Drawing…",
};

export function EmbeddingMap() {
  const { data, isLoading, progress, error, generate } = useEmbeddingMap();
  const [groupBy, setGroupBy] = useState<EmbeddingGroupBy>("employee");
  const chart = useRef<HTMLDivElement>(null);
  const [plotError, setPlotError] = useState<string | null>(null);
  const traces = useMemo(() => buildTraces(data?.points ?? []), [data]);
  const shown = GROUPS.find(group => group.value === (data?.group_by ?? groupBy)) ?? GROUPS[0];
  // By persona a chunk can appear once per persona, so count chunks, not points.
  const chunks = useMemo(() => new Set(data?.points.map(p => p.id)).size, [data]);

  useEffect(() => {
    const root = chart.current;
    if (!root || !data?.points.length) return;
    let cancelled = false;
    setPlotError(null);
    // Load Plotly only after generating a map.
    let purge: ((root: HTMLElement) => void) | undefined;
    // plotly is CommonJS, so depending on the bundler its functions sit on default or the module
    import("plotly.js-gl3d-dist-min").then(async module => {
      const Plotly = module.default ?? module;
      if (cancelled) return;
      purge = Plotly.purge;
      await Plotly.react(root, traces, LAYOUT, CONFIG);
      if (!cancelled) root.dataset.drawn = "true";
    }).catch(err => { if (!cancelled) setPlotError(err instanceof Error ? err.message : String(err)); });
    return () => { cancelled = true; delete root.dataset.drawn; purge?.(root); };
  }, [data, traces]);

  const empty = !isLoading && !error && data && data.points.length === 0;
  const percent = Math.round((progress?.progress ?? 0) * 100);
  return <section className="embedding-map-section" aria-labelledby="embedding-map-heading">
    <header className="embedding-map-heading">
      <div>
        <h2 id="embedding-map-heading">3D Embedding Map</h2>
        <p>Explore the searchable knowledge you can access, coloured by {shown.noun[0]}. Drag to orbit, scroll to zoom, click a name in the legend to hide it.</p>
        {data && data.points.length > 0 && <div className="embedding-map-context"><span className="embedding-map-badge">{chunks.toLocaleString()} chunks · {traces.length} {shown.noun[traces.length === 1 ? 0 : 1]}</span></div>}
      </div>
      <form className="embedding-map-controls" onSubmit={event => { event.preventDefault(); void generate(groupBy); }}>
        <select aria-label="Colour by" value={groupBy} onChange={event => setGroupBy(event.target.value as EmbeddingGroupBy)} disabled={isLoading}>
          {GROUPS.map(group => <option key={group.value} value={group.value}>{group.label}</option>)}
        </select>
        <button type="submit" disabled={isLoading}>{isLoading ? "Generating…" : "Generate"}</button>
      </form>
    </header>
    {isLoading && <div className="embedding-map-progress">
      <div className="embedding-map-progress-track" role="progressbar" aria-label="Embedding map progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={percent}>
        <div className="embedding-map-progress-fill" style={{ width: `${percent}%` }} />
      </div>
      <p>{STAGES[progress?.stage ?? "starting"] ?? "Working…"} <span>{percent}%</span></p>
    </div>}
    {data?.truncated && <p className="embedding-map-note">Showing the first {chunks.toLocaleString()} chunks only.</p>}
    {error && <p role="alert">Could not load the embedding map: {error} <button type="button" onClick={() => void generate(groupBy)}>Retry</button></p>}
    {plotError && <p role="alert">Could not draw the embedding map: {plotError}</p>}
    {empty && <p>{data.group_by === "persona" ? "No persona uses an indexed document yet." : "No indexed documents yet. Upload some and they will appear here."}</p>}
    <div className="embedding-map-canvas" aria-busy={isLoading}>
      {!data && !isLoading && <p className="embedding-map-loading">Choose employee or persona knowledge, then press Generate.</p>}
      <div ref={chart} className="embedding-map-plot" role="img" aria-label="3D scatter plot of document chunk embeddings" hidden={!data?.points.length} />
    </div>
  </section>;
}
