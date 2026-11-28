"use client";

import { AnimatePresence, MotionConfig, motion } from "motion/react";
import { ArrowRight, Binary, CircleDot, Code2, MousePointer2 } from "lucide-react";
import type { FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type { HeapSnapshot, SessionSnapshot, Tab } from "@/types/session";

export function TabDetails({ tab, suspended, disabled, onSend }: {
  tab?: Tab; suspended: boolean; disabled: boolean; onSend: (command: string) => void;
}) {
  if (!tab) return <div className="panel-empty"><MousePointer2 size={19} />Select a tab in the graph or priority queue to inspect it.</div>;
  const status = suspended ? "Suspended" : tab.eligible ? "Eligible" : "Blocked";
  const rows = [
    ["Parent", tab.parent_id === null ? "No parent" : `T${tab.parent_id}`],
    ["Visits", tab.visits], ["Idle", `${tab.idle} min`], ["Bonus", tab.bonus], ["Base score", tab.base_score],
    ["Final score", tab.score_display], ["Active children", tab.active_children],
    ["Eligibility", tab.eligible ? "Eligible" : "Not eligible"],
  ];
  function boost(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const value = new FormData(event.currentTarget).get("points");
    if (typeof value === "string" && value.trim()) onSend(`BOOST ${tab?.id} ${value.trim()}`);
  }
  return <div className="details-body">
    <div className="detail-identity"><strong title={`T${tab.id}`}>T{tab.id}</strong><span className={`state-pill ${status.toLowerCase()}`}>{status}</span></div>
    <dl className="details-grid">{rows.map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}</dl>
    <div className="details-actions">
      {!suspended && <form key={tab.id} onSubmit={boost} className="details-form"><Input name="points" inputMode="decimal" required placeholder="± points" aria-label="Bonus points for selected tab" disabled={disabled} /><Button type="submit" variant="outline" disabled={disabled}>Boost</Button></form>}
      <Button variant="danger" disabled={disabled} onClick={() => onSend(`CLOSE ${tab.id}`)}>Close tab</Button>
    </div>
  </div>;
}

export function PriorityQueue({ heap, selectedId, onSelect }: { heap?: HeapSnapshot; selectedId: string | null; onSelect: (id: string) => void }) {
  const entries = heap?.entries ?? [];
  return <section className="panel" aria-labelledby="heap-title">
    <div className="panel-heading"><div className="panel-title"><Binary size={17} /><h2 id="heap-title">Priority queue</h2></div><span className="panel-tag">BINARY MIN-HEAP</span></div>
    <p className="panel-caption">Eligible tabs only · actual heap array order</p>
    {entries.length === 0 ? <div className="panel-empty"><CircleDot size={17} />No eligible tabs in the heap.</div> :
      <MotionConfig reducedMotion="user"><motion.ol layout className="heap-grid" aria-label="Heap array order">
        <AnimatePresence initial={false}>
          {entries.map((entry, index) => <motion.li layout key={entry.tab_id} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: .18 }}>
            <button type="button" aria-label={`Index ${index}, T${entry.tab_id}, score ${entry.score_display}${index === 0 ? ", minimum" : ""}`} aria-pressed={selectedId === entry.tab_id} className={`heap-cell${index === 0 ? " minimum" : ""}`} onClick={() => onSelect(entry.tab_id)}>
              <span className="heap-index">[{index}]{index === 0 && <span> MIN</span>}</span>
              <strong title={`T${entry.tab_id}`}>T{entry.tab_id}</strong><span className="heap-score" title={entry.score_display}>{entry.score_display}</span>
            </button>
          </motion.li>)}
        </AnimatePresence>
      </motion.ol></MotionConfig>}
  </section>;
}

export function FormulaInspector({ state }: { state?: SessionSnapshot }) {
  return <section className="panel" aria-labelledby="formula-title">
    <div className="panel-heading"><div className="panel-title"><Code2 size={17} /><h2 id="formula-title">Formula inspector</h2></div>{state?.formula_set && <span className="panel-tag good">ACCEPTED</span>}</div>
    {!state?.formula_set || !state.traversals ? <div className="panel-empty"><ArrowRight size={17} />Set a formula to see its expression tree traversals.</div> :
      <div className="formula-body"><code>{state.formula}</code><dl>
        {Object.entries(state.traversals).map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}
      </dl></div>}
  </section>;
}
