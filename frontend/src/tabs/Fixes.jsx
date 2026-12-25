import { Empty } from "../ui.jsx";
import FixItem from "./FixItem.jsx";

export default function Fixes({ r }) {
  const list = r.fix_list || [];
  if (!list.length) return <Empty>Nothing to fix. Every check passed.</Empty>;
  const groups = new Map();
  for (const f of list) { if (!groups.has(f.group)) groups.set(f.group, []); groups.get(f.group).push(f); }
  let n = 0;
  return (
    <>
      <p className="muted">Ordered by how much each fix would raise the overall score. The gain is recomputed with that one rule passing.</p>
      {[...groups].map(([g, items]) => (
        <section key={g || "other"}>
          <h3>{g || "Other"}</h3>
          {items.map((f) => <FixItem key={f.rule_id + f.rank} f={f} i={n++} />)}
        </section>
      ))}
    </>
  );
}
