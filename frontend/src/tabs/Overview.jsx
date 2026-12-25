import { motion } from "motion/react";
import { Bar, Dash, Icon, Pill, cap, pct } from "../ui.jsx";
import FixItem from "./FixItem.jsx";

function Breakdown({ title, block }) {
  return (
    <div className="sub-card">
      <h3>{title}</h3>
      {block.categories.map((c) => (
        <Bar key={c.name} label={cap(c.name)} value={parseFloat(c.sub_score)} right={`−${c.points_lost} of ${c.max_points}`} />
      ))}
      {(block.ceilings_applied || []).map((c) => (
        <div key={c.rule_id} className="alert warn small">Score capped at {c.ceiling} by rule {c.rule_id}. Fix that rule to lift the cap.</div>
      ))}
    </div>
  );
}

function Checklist({ items }) {
  return (
    <ul className="checklist">
      {items.map((b, i) => (
        <li key={i}><Pill kind={b.met ? "good" : "bad"}>{b.met ? "met" : "not met"}</Pill> {b.label}<span className="muted small"> · {b.evidence}</span></li>
      ))}
    </ul>
  );
}

export default function Overview({ r, go }) {
  const s = r.scores, c = r.coverage, j = r.jd_summary;
  const kos = (r.knockouts || []).filter((k) => k.status === "fail" || k.status === "warn");
  const top = (r.fix_list || []).slice(0, 5);
  return (
    <>
      {kos.length > 0 && (
        <motion.div className="alert bad block" initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }}>
          <div><Icon name="alert" /> <strong>Possible knockouts.</strong> These are the things an application form can reject on, whatever the score.</div>
          <ul>{kos.map((k) => <li key={k.rule_id}>{k.title}: {k.message}</li>)}</ul>
        </motion.div>
      )}
      {top.length > 0 && (
        <>
          <h2>Start here</h2>
          {top.map((f, i) => <FixItem key={f.rule_id + i} f={f} i={i} />)}
          <div className="row actions">
            <button type="button" className="btn" onClick={() => go("fixes")}>See all {r.fix_list.length} fixes</button>
            <button type="button" className="btn primary" onClick={() => go("update")}><Icon name="spark" /> Update the resume</button>
          </div>
        </>
      )}
      <div className="grid3">
        <Breakdown title="Parseability" block={s.parseability} />
        <Breakdown title="Quality" block={s.quality} />
        {s.jd_match && (
          <div className="sub-card">
            <h3>JD match</h3>
            {s.jd_match.components.filter((x) => x.applicable).map((x) => (
              <Bar key={x.name} label={x.label} value={parseFloat(x.sub_score) * 100} right={`adds ${x.contribution}`} />
            ))}
            {s.jd_match.stuffing_multiplier !== "1.00" && <div className="alert warn small">Reduced by keyword-stuffing multiplier ×{s.jd_match.stuffing_multiplier}</div>}
          </div>
        )}
      </div>
      {j && (
        <>
          <h3>Job description as read</h3>
          <div className="scroll">
            <table>
              <thead><tr><th /><th>Job asks for</th><th>Resume shows</th><th className="num">Match</th></tr></thead>
              <tbody>
                {(j.rows || []).map((x) => (
                  <tr key={x.name}><td>{x.name}</td><td><Dash v={x.jd} /></td><td><Dash v={x.resume} /></td>
                    <td className="num">{x.score === null || x.score === undefined ? "–" : pct(x.score)}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
          {(j.warnings || []).map((w) => <div key={w} className="alert warn small">{w}</div>)}
        </>
      )}
      {c && (
        <>
          <h3>Qualification grade {c.grade}</h3>
          <p>{c.grade_reason}{c.inferred_split && <span className="muted"> The JD did not separate required from preferred, so the split was inferred.</span>}</p>
          <div className="grid2">
            <div><strong>Required</strong><Checklist items={c.basic} /></div>
            <div><strong>Preferred</strong>{c.preferred.length ? <Checklist items={c.preferred} /> : <p className="muted">None listed.</p>}</div>
          </div>
        </>
      )}
    </>
  );
}
