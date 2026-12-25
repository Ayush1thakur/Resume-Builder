import { useEffect, useRef, useState } from "react";
import { motion } from "motion/react";

export const cap = (s) => String(s ?? "").replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
const BAND = { strong: "strong", competitive: "competitive", "needs work": "needs", weak: "weak" };
export const bandKey = (b) => BAND[b] || "weak";
export const toneFor = (pct) => (pct >= 80 ? "strong" : pct >= 65 ? "competitive" : pct >= 50 ? "needs" : "weak");
export const SEV = { critical: "bad", high: "bad", medium: "warn", low: "", info: "" };
export const STATUS = { pass: "good", warn: "warn", fail: "bad", info: "", na: "", unknown: "warn", skipped: "" };
export const STATUS_LABEL = { pass: "Pass", warn: "Warning", fail: "Fail", info: "Info", na: "Not applicable", unknown: "Could not tell", skipped: "Skipped" };
export const pct = (v) => Math.round(parseFloat(v) * 100) + "%";
export const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

export const reducedMotion = () =>
  typeof window !== "undefined" && !!window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

export function Pill({ kind = "", children }) {
  return <span className={"pill " + kind}>{children}</span>;
}

const ICONS = {
  upload: "M12 16V4m0 0l-4 4m4-4l4 4M4 16v3a1 1 0 001 1h14a1 1 0 001-1v-3",
  file: "M14 3H7a2 2 0 00-2 2v14a2 2 0 002 2h10a2 2 0 002-2V8l-5-5zm0 0v5h5M9 13h6M9 17h4",
  check: "M5 12.5l4.5 4.5L19 7.5",
  sun: "M12 4V2m0 20v-2m8-8h2M2 12h2m13.66-5.66l1.41-1.41M4.93 19.07l1.41-1.41m11.32 0l1.41 1.41M4.93 4.93l1.41 1.41M12 16a4 4 0 100-8 4 4 0 000 8z",
  moon: "M20 14.5A8 8 0 019.5 4a8 8 0 1010.5 10.5z",
  download: "M12 4v12m0 0l-4-4m4 4l4-4M4 19h16",
  spark: "M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3zm7 11l.8 2.2L22 17l-2.2.8L19 20l-.8-2.2L16 17l2.2-.8L19 14z",
  search: "M11 18a7 7 0 100-14 7 7 0 000 14zm9 3l-4-4",
  alert: "M12 9v4m0 4h.01M10.3 3.9L2.6 17.5A2 2 0 004.3 20.5h15.4a2 2 0 001.7-3L13.7 3.9a2 2 0 00-3.4 0z",
  arrow: "M5 12h14m0 0l-5-5m5 5l-5 5",
  back: "M19 12H5m0 0l5-5m-5 5l5 5",
  x: "M6 6l12 12M18 6L6 18",
};

export function Icon({ name, size = 18 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={ICONS[name]} />
    </svg>
  );
}

/** Animated number that eases from its previous value to the new one. */
export function CountUp({ value, decimals = 1, duration = 1000 }) {
  const target = parseFloat(value) || 0;
  const [n, setN] = useState(() => (reducedMotion() ? target : 0));
  const from = useRef(reducedMotion() ? target : 0);
  useEffect(() => {
    if (reducedMotion()) { from.current = target; setN(target); return undefined; }
    const a = from.current, start = performance.now();
    let raf;
    const tick = (t) => {
      const p = Math.min(1, (t - start) / duration), e = 1 - Math.pow(1 - p, 3);
      const v = a + (target - a) * e;
      from.current = v;
      setN(v);
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target, duration]);
  return <>{n.toFixed(decimals)}</>;
}

/** Circular gauge, 0-100. */
export function Ring({ value, tone, size = 120, stroke = 10, children }) {
  const r = (size - stroke) / 2, c = 2 * Math.PI * r;
  const v = Math.max(0, Math.min(100, parseFloat(value) || 0));
  return (
    <div className={"ring t-" + tone} style={{ width: size, height: size }}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden="true">
        <circle className="ring-track" cx={size / 2} cy={size / 2} r={r} strokeWidth={stroke} fill="none" />
        <motion.circle className="ring-val" cx={size / 2} cy={size / 2} r={r} strokeWidth={stroke} fill="none" strokeLinecap="round"
          strokeDasharray={c} transform={`rotate(-90 ${size / 2} ${size / 2})`}
          initial={{ strokeDashoffset: c }} animate={{ strokeDashoffset: c * (1 - v / 100) }} transition={{ duration: 1.1, ease: [0.22, 1, 0.36, 1] }} />
      </svg>
      <div className="ring-in">{children}</div>
    </div>
  );
}

/** Horizontal bar that grows to its value. */
export function Bar({ label, value, right }) {
  const v = Math.max(0, Math.min(100, value));
  return (
    <div className="bar-row">
      <div className="bar-top"><span>{label}</span><span className="muted small">{right}</span></div>
      <div className="bar"><motion.i className={"t-" + toneFor(v)} initial={{ width: 0 }} animate={{ width: v + "%" }} transition={{ duration: 0.9, ease: [0.22, 1, 0.36, 1] }} /></div>
    </div>
  );
}

/** List item that fades up; only the first dozen are staggered so long lists appear promptly. */
export function Item({ i = 0, className = "", children, ...rest }) {
  return (
    <motion.div className={className} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, delay: Math.min(i, 12) * 0.035, ease: "easeOut" }} {...rest}>
      {children}
    </motion.div>
  );
}

export function Empty({ children }) {
  return <div className="empty">{children}</div>;
}

export function NeedJD({ what }) {
  return <Empty>Paste a job description above and analyse again to see {what}.</Empty>;
}

export function Dash({ v }) {
  return v === null || v === undefined || v === "" ? <span className="muted">–</span> : <>{v}</>;
}
