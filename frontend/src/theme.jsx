import { useEffect, useState } from "react";
import { motion } from "motion/react";
import { Icon } from "./ui.jsx";

export const THEMES = [
  { id: "indigo", label: "Indigo" },
  { id: "ocean", label: "Ocean" },
  { id: "emerald", label: "Emerald" },
  { id: "sunset", label: "Sunset" },
  { id: "orchid", label: "Orchid" },
];

const read = (k) => { try { return localStorage.getItem(k); } catch { return null; } };
const write = (k, v) => { try { localStorage.setItem(k, v); } catch { /* private mode */ } };
const systemDark = () => typeof window !== "undefined" && !!window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;

function apply(theme, mode) {
  document.documentElement.dataset.theme = theme;
  document.documentElement.dataset.mode = mode;
}

export function initTheme() {
  const theme = THEMES.some((t) => t.id === read("ats-theme")) ? read("ats-theme") : "indigo";
  const mode = ["light", "dark"].includes(read("ats-mode")) ? read("ats-mode") : systemDark() ? "dark" : "light";
  apply(theme, mode);
  return { theme, mode };
}

export function ThemePicker() {
  const [{ theme, mode }, set] = useState(initTheme);
  useEffect(() => { apply(theme, mode); write("ats-theme", theme); write("ats-mode", mode); }, [theme, mode]);
  return (
    <div className="theme-picker">
      <div className="swatches" role="radiogroup" aria-label="Colour theme">
        {THEMES.map((t) => (
          <button key={t.id} type="button" role="radio" aria-checked={theme === t.id} title={t.label} aria-label={t.label + " theme"}
            className={"swatch sw-" + t.id} onClick={() => set((s) => ({ ...s, theme: t.id }))}>
            {theme === t.id && <motion.span layoutId="swatch-ring" className="swatch-ring" transition={{ type: "spring", stiffness: 500, damping: 32 }} />}
          </button>
        ))}
      </div>
      <button type="button" className="icon-btn" aria-label={mode === "dark" ? "Switch to light mode" : "Switch to dark mode"}
        onClick={() => set((s) => ({ ...s, mode: s.mode === "dark" ? "light" : "dark" }))}>
        <motion.span key={mode} initial={{ rotate: -90, opacity: 0, scale: 0.6 }} animate={{ rotate: 0, opacity: 1, scale: 1 }} transition={{ duration: 0.3 }} style={{ display: "inline-flex" }}>
          <Icon name={mode === "dark" ? "sun" : "moon"} />
        </motion.span>
      </button>
    </div>
  );
}
