"use client";

import { GitBranch, Layers3, Plus, RefreshCw, SlidersHorizontal } from "lucide-react";
import { useState, useSyncExternalStore } from "react";
import { CommandConsole, CommandControls } from "@/components/commands";
import { DependencyGraph } from "@/components/dependency-graph";
import { FormulaInspector, PriorityQueue, TabDetails } from "@/components/inspectors";
import { Button } from "@/components/ui/button";
import { Sheet } from "@/components/ui/sheet";
import { useSession } from "@/hooks/use-session";

const mobile = "(max-width: 760px)";
function listenToViewport(change: () => void) {
  const media = window.matchMedia(mobile);
  media.addEventListener("change", change);
  return () => media.removeEventListener("change", change);
}

export function Workspace() {
  const session = useSession();
  const isMobile = useSyncExternalStore(listenToViewport, () => window.matchMedia(mobile).matches, () => false);
  const [selection, setSelection] = useState<{ sessionId: string; id: string } | null>(null);
  const state = session.current?.state;
  const selectedId = selection && selection.sessionId === session.current?.id ? selection.id : null;
  const activeTab = state?.active_tabs.find((tab) => tab.id === selectedId);
  const suspendedTab = state?.suspended_tabs.find((tab) => tab.id === selectedId);
  const tab = activeTab ?? suspendedTab;
  const disabled = !state || state.ended || session.busy || session.expired || session.requiresSync;
  const status = session.busy ? "Working" : session.expired ? "Expired" : session.requiresSync ? "Refresh required" : state?.ended ? "Ended" : state ? "Connected" : "No session";
  const select = (id: string) => { if (session.current) setSelection({ sessionId: session.current.id, id }); };
  const details = <TabDetails tab={tab} suspended={Boolean(suspendedTab)} disabled={disabled} onSend={session.send} />;

  return <>
    <header className="topbar"><div className="topbar-inner">
      <div className="brand"><span className="brand-icon"><Layers3 size={19} aria-hidden /></span><span>TabFlow <strong>Suspend</strong></span></div>
      <div className="toolbar"><span role="status" className={`connection${status === "Connected" ? " live" : ""}`}><i />{status}</span>
        <Button onClick={session.start} disabled={session.busy}><Plus size={16} /> New session</Button></div>
    </div></header>
    <main className="workspace">
      <div className="intro"><div><p className="eyebrow">DATA STRUCTURES / INTERACTIVE LAB</p><h1>Suspension workspace</h1><p className="subtitle">See how tab dependencies and scores determine what gets suspended next.</p></div>
        <div className="metrics" aria-label="Tab counts">{[["Active", state?.active_tabs.length], ["Eligible", state?.heap.entries.length], ["Suspended", state?.suspended_tabs.length]].map(([label, count]) => <div key={label}><strong>{count ?? 0}</strong><span>{label}</span></div>)}</div>
      </div>
      {(session.error || session.requiresSync) && <div role="alert" className="session-error"><span>{session.requiresSync ? "Refresh the session state before sending another command." : session.error}</span>{session.requiresSync && !session.expired && <Button onClick={session.refresh} variant="outline" disabled={session.busy}><RefreshCw size={14} /> Refresh state</Button>}</div>}
      <div className="workspace-grid">
        <div className="workspace-column">
          <section className="panel graph-panel" aria-labelledby="graph-title"><div className="panel-heading"><div className="panel-title"><GitBranch size={17} /><h2 id="graph-title">Dependency graph</h2></div><span className="panel-tag">PARENT → CHILD</span></div>
            <DependencyGraph active={state?.active_tabs ?? []} suspended={state?.suspended_tabs ?? []} selectedId={tab?.id ?? null} onSelect={select} />
            {!state && <div className="graph-onboarding"><span>Start a session, set a formula, and open your first tab.</span> <Button variant="outline" onClick={session.start} disabled={session.busy}>Start session</Button></div>}
          </section>
          <PriorityQueue heap={state?.heap} selectedId={tab?.id ?? null} onSelect={select} />
          <CommandConsole history={session.history} disabled={disabled} onSend={session.send} />
        </div>
        <aside className="workspace-column">
          <CommandControls state={state ?? null} disabled={disabled} onSend={session.send} />
          {!isMobile && <section className="panel" aria-labelledby="details-title"><div className="panel-heading"><div className="panel-title"><SlidersHorizontal size={17} /><h2 id="details-title">Tab details</h2></div></div>{details}</section>}
          <FormulaInspector state={state} />
        </aside>
      </div>
      {isMobile && tab && <Sheet onClose={() => setSelection(null)}>{details}</Sheet>}
    </main>
  </>;
}
