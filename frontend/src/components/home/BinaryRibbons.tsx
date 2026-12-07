import { useEffect, useRef } from "react";

// Animated binary "ribbons" drawn behind the home page. Colour comes from the
// --binary-ink CSS token so it follows the light/dark theme.

const FONT_SIZE = 6;
const CHAR_SPACING = 8; // px between characters along the path
const BASE_SPEED = 0.2; // chars per frame × CHAR_SPACING

type Pt = [number, number];

function bezierPt(p0: Pt, p1: Pt, p2: Pt, p3: Pt, t: number): Pt {
  const u = 1 - t;
  return [
    u * u * u * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t * t * t * p3[0],
    u * u * u * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t * t * t * p3[1],
  ];
}

function denseSample(p0: Pt, p1: Pt, p2: Pt, p3: Pt, W: number, H: number, N = 2000): Pt[] {
  return Array.from({ length: N }, (_, i) => {
    const [nx, ny] = bezierPt(p0, p1, p2, p3, i / (N - 1));
    return [nx * W, ny * H] as Pt;
  });
}

function computeTangents(pts: Pt[]): Pt[] {
  return pts.map((_, i) => {
    const a = pts[Math.max(0, i - 1)];
    const b = pts[Math.min(pts.length - 1, i + 1)];
    const dx = b[0] - a[0], dy = b[1] - a[1];
    const len = Math.sqrt(dx * dx + dy * dy) || 1;
    return [dx / len, dy / len] as Pt;
  });
}

function offsetPerp(pts: Pt[], tans: Pt[], d: number): Pt[] {
  return pts.map(([x, y], i) => [x - tans[i][1] * d, y + tans[i][0] * d] as Pt);
}

function arcResample(pts: Pt[]): { x: number; y: number }[] {
  const out = [{ x: pts[0][0], y: pts[0][1] }];
  let acc = 0;
  for (let i = 1; i < pts.length; i++) {
    const dx = pts[i][0] - pts[i - 1][0];
    const dy = pts[i][1] - pts[i - 1][1];
    const seg = Math.sqrt(dx * dx + dy * dy);
    acc += seg;
    while (acc >= CHAR_SPACING) {
      const frac = 1 - (acc - CHAR_SPACING) / seg;
      out.push({ x: pts[i - 1][0] + dx * frac, y: pts[i - 1][1] + dy * frac });
      acc -= CHAR_SPACING;
    }
  }
  return out;
}

interface Strand {
  path: { x: number; y: number }[];
  offset: number;
  speed: number;
  chars: string[];
  alpha: number;
}

interface RibbonDef {
  p0: Pt; p1: Pt; p2: Pt; p3: Pt;
  count: number;
  spread: number;
  brightness: (t: number) => number;
}

const gaussian = (base: number, peak: number, falloff: number) => (t: number) => {
  const c = 2 * t - 1;
  return base + peak * Math.exp(-c * c * falloff);
};

const RIBBONS: RibbonDef[] = [
  // Main sweep: bright top surface of the primary arc.
  { p0: [1.18, 0.5], p1: [0.88, -0.12], p2: [0.18, 0.55], p3: [-0.18, 0.82], count: 18, spread: 110, brightness: gaussian(0.06, 0.72, 2.2) },
  // Dark valley just inside the fold.
  { p0: [1.16, 0.54], p1: [0.84, -0.04], p2: [0.21, 0.58], p3: [-0.14, 0.85], count: 8, spread: 28, brightness: gaussian(0.03, 0.12, 4) },
  // Secondary wave crossing under the main arc.
  { p0: [1.15, 0.66], p1: [0.38, 0.92], p2: [0.62, 0.08], p3: [-0.15, 0.55], count: 14, spread: 88, brightness: gaussian(0.05, 0.55, 2.5) },
  // Inner return fold.
  { p0: [-0.15, 0.58], p1: [0.5, 0.22], p2: [0.72, 0.78], p3: [1.15, 0.62], count: 10, spread: 55, brightness: gaussian(0.04, 0.44, 3) },
];

const randBit = () => (Math.random() < 0.5 ? "0" : "1");

function buildStrands(def: RibbonDef, W: number, H: number): Strand[] {
  const dense = denseSample(def.p0, def.p1, def.p2, def.p3, W, H);
  const tans = computeTangents(dense);
  return Array.from({ length: def.count }, (_, i) => {
    const t = def.count > 1 ? i / (def.count - 1) : 0.5;
    const path = arcResample(offsetPerp(dense, tans, (t - 0.5) * def.spread));
    const N = path.length;
    return {
      path,
      offset: Math.random() * N,
      speed: (BASE_SPEED / CHAR_SPACING) * (0.75 + Math.random() * 0.5),
      chars: Array.from({ length: N }, randBit),
      alpha: def.brightness(t),
    };
  });
}

function readInk(): string {
  return getComputedStyle(document.documentElement).getPropertyValue("--binary-ink").trim() || "61 91 102";
}

export function BinaryRibbons({ className }: { className?: string }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    const host = canvas?.parentElement;
    if (!canvas || !host) return;
    let ctx: CanvasRenderingContext2D | null = null;
    try { ctx = canvas.getContext("2d"); } catch { /* Canvas unsupported (e.g. test DOM). */ }
    if (!ctx) return;
    const c = ctx;

    let animId = 0;
    let strands: Strand[] = [];
    let W = 0, H = 0;
    let ink = readInk();
    const motion = window.matchMedia?.("(prefers-reduced-motion: reduce)");

    const draw = (advance: boolean) => {
      c.clearRect(0, 0, W, H);
      c.font = `${FONT_SIZE}px ui-monospace, monospace`;
      c.textAlign = "center";
      c.textBaseline = "middle";
      for (const strand of strands) {
        const N = strand.path.length;
        if (!N) continue;
        if (advance) {
          strand.offset = (strand.offset + strand.speed) % N;
          if (Math.random() < 0.025) strand.chars[Math.floor(Math.random() * N)] = randBit();
        }
        c.fillStyle = `rgb(${ink} / ${strand.alpha})`;
        const base = Math.floor(strand.offset);
        for (let i = 0; i < N; i++) {
          const { x, y } = strand.path[(base + i) % N];
          if (x < -FONT_SIZE || x > W + FONT_SIZE || y < -FONT_SIZE || y > H + FONT_SIZE) continue;
          c.fillText(strand.chars[i], x, y);
        }
      }
    };

    const resize = () => {
      const dpr = window.devicePixelRatio || 1;
      W = host.clientWidth;
      H = host.clientHeight;
      canvas.width = Math.round(W * dpr);
      canvas.height = Math.round(H * dpr);
      c.setTransform(dpr, 0, 0, dpr, 0, 0);
      strands = RIBBONS.flatMap(def => buildStrands(def, W, H));
      if (motion?.matches) draw(false);
    };

    const loop = () => { draw(true); animId = requestAnimationFrame(loop); };

    resize();
    const resizeObserver = typeof ResizeObserver !== "undefined" ? new ResizeObserver(resize) : null;
    resizeObserver?.observe(host);
    if (!resizeObserver) window.addEventListener("resize", resize);

    // Re-read the ink colour whenever the theme attribute flips.
    const themeObserver = new MutationObserver(() => { ink = readInk(); if (motion?.matches) draw(false); });
    themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });

    const syncMotion = () => {
      cancelAnimationFrame(animId);
      if (motion?.matches) draw(false);
      else loop();
    };
    motion?.addEventListener?.("change", syncMotion);
    syncMotion();

    return () => {
      cancelAnimationFrame(animId);
      motion?.removeEventListener?.("change", syncMotion);
      resizeObserver?.disconnect();
      window.removeEventListener("resize", resize);
      themeObserver.disconnect();
    };
  }, []);

  return <canvas ref={canvasRef} className={className} aria-hidden="true" />;
}

/** Fixed, full-viewport layer that sits behind all page content. */
export function BinaryBackdrop() {
  return <div className="binary-backdrop" aria-hidden="true"><BinaryRibbons /></div>;
}
