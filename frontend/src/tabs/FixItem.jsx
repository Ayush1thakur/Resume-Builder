import { Item, Pill, SEV, cap } from "../ui.jsx";

export default function FixItem({ f, i }) {
  return (
    <Item i={i} className="item">
      <div className="hd">
        <Pill kind={SEV[f.severity]}>{cap(f.severity)}</Pill>
        <strong>{f.title}</strong>
        <span className="code muted small">{f.rule_id}</span>
        <span className="spacer" />
        {parseFloat(f.overall_gain) > 0 ? <Pill kind="good">+{f.overall_gain} overall</Pill> : <Pill>{cap(f.score_affected)}</Pill>}
      </div>
      <div className="muted small">{f.message}{f.evidence_count > 1 ? ` (${f.evidence_count} places)` : ""}</div>
      {f.fix && <div className="fix">{f.fix}</div>}
    </Item>
  );
}
