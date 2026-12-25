import { motion } from "motion/react";
import { CountUp, Ring, bandKey, cap } from "./ui.jsx";

const GRADE_TONE = { A: "strong", B: "competitive", C: "needs", D: "weak" };

function Gauge({ name, s, hint, i }) {
  return (
    <motion.div className="score" initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4, delay: 0.08 * i }} whileHover={{ y: -4 }}>
      {s ? (
        <Ring value={s.score} tone={bandKey(s.band)} size={96} stroke={9}>
          <span className="ring-num sm"><CountUp value={s.score} /></span>
        </Ring>
      ) : (
        <Ring value={0} tone="none" size={96} stroke={9}><span className="ring-num sm muted">–</span></Ring>
      )}
      <div>
        <div className="score-name">{name}</div>
        {s && <div className={"score-band t-" + bandKey(s.band)}>{cap(s.band)}</div>}
        <div className="muted small">{hint}</div>
      </div>
    </motion.div>
  );
}

export default function ScoreBoard({ r }) {
  const s = r.scores, c = r.coverage, o = s.overall;
  const capped = (o.ceilings_applied || []).map((x) => `Capped at ${x.ceiling} by ${x.rule_id}`).join("; ");
  return (
    <section className="scoreboard" aria-label="Scores">
      <motion.div className="score-main" initial={{ opacity: 0, scale: 0.96 }} animate={{ opacity: 1, scale: 1 }} transition={{ duration: 0.45 }}>
        <Ring value={o.score} tone="onaccent" size={148} stroke={12}>
          <span className="ring-num"><CountUp value={o.score} /></span>
          <span className="ring-cap">out of 100</span>
        </Ring>
        <div>
          <div className="score-name">Overall score</div>
          <div className="score-big">{cap(o.band)}</div>
          <div className="score-formula">{capped || o.formula}</div>
        </div>
      </motion.div>
      <div className="score-grid">
        <Gauge i={1} name="Parseability" s={s.parseability} hint="Can software read it?" />
        <Gauge i={2} name="Quality" s={s.quality} hint="Is it well written?" />
        <Gauge i={3} name="JD match" s={s.jd_match} hint={s.jd_match ? "Does it fit this job?" : "Needs a job description"} />
        <motion.div className="score" initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4, delay: 0.32 }} whileHover={{ y: -4 }}>
          <motion.div className={"grade t-" + (c ? GRADE_TONE[c.grade] || "weak" : "none")} initial={{ rotate: -12, scale: 0.6 }} animate={{ rotate: 0, scale: 1 }}
            transition={{ type: "spring", stiffness: 260, damping: 16, delay: 0.4 }}>{c ? c.grade : "–"}</motion.div>
          <div>
            <div className="score-name">Qualification grade</div>
            <div className="muted small">{c ? `${c.basic_met} of ${c.basic_total} required · ${c.preferred_met} of ${c.preferred_total} preferred` : "Needs a job description"}</div>
          </div>
        </motion.div>
      </div>
    </section>
  );
}
