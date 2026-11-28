"use client";

import { ArrowUpRight, Terminal } from "lucide-react";
import { useEffect, useId, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type { HistoryEntry } from "@/hooks/use-session";
import type { SessionSnapshot } from "@/types/session";
import "./commands.css";

type CommandProps = { disabled: boolean; onSend: (command: string) => void };

export function CommandConsole({ history, disabled, onSend }: CommandProps & { history: HistoryEntry[] }) {
  const [command, setCommand] = useState("");
  const historyIndex = useRef<number | null>(null);
  const draft = useRef("");
  const log = useRef<HTMLDivElement>(null);
  const commandId = useId();
  const titleId = useId();
  const helpId = useId();

  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [history]);

  function recall(event: KeyboardEvent<HTMLInputElement>) {
    if (disabled || event.nativeEvent.isComposing || !history.length) return;
    if (event.key !== "ArrowUp" && event.key !== "ArrowDown") return;
    if (event.key === "ArrowDown" && historyIndex.current === null) return;
    event.preventDefault();
    const end = history.length;
    const current = historyIndex.current ?? end;
    if (current === end) draft.current = command;
    const next = Math.max(0, Math.min(end, current + (event.key === "ArrowUp" ? -1 : 1)));
    historyIndex.current = next === end ? null : next;
    setCommand(next === end ? draft.current : (history[next]?.command ?? ""));
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (disabled || !command.trim()) return;
    onSend(command.trim());
    setCommand("");
    historyIndex.current = null;
  }

  return <section className="command-panel" aria-labelledby={titleId}>
    <header className="command-heading">
      <Terminal size={17} aria-hidden="true" />
      <h2 id={titleId}>Command console</h2>
    </header>
    <div className="command-transcript" role="log" aria-labelledby={titleId} ref={log} tabIndex={0}>
      {!history.length && <p className="command-empty">Commands and responses will appear here.</p>}
      {history.map(({ key, command, output, transportError }) => <div className="command-entry" key={key}>
        <p className="command-echo"><span aria-hidden="true">&gt; </span>{command}</p>
        {output.map((line, index) => <p key={index} className={transportError || line.startsWith("Error:") ? "command-error" : undefined}>{line}</p>)}
      </div>)}
    </div>
    <form className="command-console-form" onSubmit={submit}>
      <label htmlFor={commandId} className="sr-only">Command</label>
      <Input id={commandId} value={command} readOnly={disabled} aria-describedby={helpId}
        onChange={(event) => { setCommand(event.target.value); historyIndex.current = null; }} onKeyDown={recall}
        placeholder="FORMULA visits * 3 - idle" autoComplete="off" autoCapitalize="off" spellCheck={false} />
      <Button type="submit" disabled={disabled || !command.trim()}>Run <ArrowUpRight size={14} aria-hidden="true" /></Button>
    </form>
    <p className="command-help" id={helpId}><kbd>Enter</kbd> to run <span aria-hidden="true">·</span> <kbd>↑</kbd> <kbd>↓</kbd> to recall</p>
  </section>;
}

type Field = { label: string; name: string; mode?: "numeric" | "decimal"; initial?: string; placeholder?: string };
type Action = {
  verb: string;
  label: string;
  fields: Field[];
  build: (values: FormData) => string;
};

const field = (values: FormData, name: string) => String(values.get(name) ?? "").trim();
const tabId: Field = { name: "id", label: "Tab ID", mode: "numeric", placeholder: "1" };
const actions: Action[] = [
  { verb: "FORMULA", label: "Set formula", fields: [{ name: "expression", label: "Expression", placeholder: "visits * 3 - idle" }],
    build: (values) => field(values, "expression") },
  { verb: "OPEN", label: "Open tab", fields: [tabId,
    { name: "parent", label: "Parent ID", mode: "numeric", initial: "0" },
    { name: "visits", label: "Visits", mode: "decimal", initial: "1" },
    { name: "idle", label: "Idle minutes", mode: "decimal", initial: "0" }],
    build: (values) => `${field(values, "id")} parent=${field(values, "parent")} visits=${field(values, "visits")} idle=${field(values, "idle")}` },
  { verb: "BOOST", label: "Boost score", fields: [tabId, { name: "points", label: "Points", mode: "decimal", placeholder: "-5" }],
    build: (values) => `${field(values, "id")} ${field(values, "points")}` },
  { verb: "IDLE", label: "Advance idle time", fields: [{ name: "minutes", label: "Minutes", mode: "decimal", placeholder: "10" }],
    build: (values) => field(values, "minutes") },
  { verb: "SUSPEND", label: "Suspend tabs", fields: [{ name: "count", label: "Tab count", mode: "numeric", initial: "1" }],
    build: (values) => field(values, "count") },
  { verb: "CLOSE", label: "Close tab", fields: [tabId], build: (values) => field(values, "id") },
];

function ActionForm({ action, disabled, onSend }: CommandProps & { action: Action }) {
  const id = useId();
  const titleId = `${id}-title`;
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (disabled) return;
    onSend(`${action.verb} ${action.build(new FormData(event.currentTarget))}`);
  }
  return <form className="command-action" onSubmit={submit} aria-labelledby={titleId}>
    <h3 id={titleId}>{action.label}</h3>
    <div className="command-fields">
      {action.fields.map(({ name, label, mode, initial, placeholder }) => <div key={name}>
        <label htmlFor={`${id}-${name}`}>{label}</label>
        <Input id={`${id}-${name}`} name={name} defaultValue={initial} placeholder={placeholder} inputMode={mode}
          disabled={disabled} required autoComplete="off" autoCapitalize="off" spellCheck={false} />
      </div>)}
    </div>
    <Button className="command-action-button" type="submit" variant="outline" disabled={disabled}>{action.verb}</Button>
  </form>;
}

export function CommandControls({ state, disabled, onSend }: CommandProps & { state: SessionSnapshot | null }) {
  const titleId = useId();
  const inactive = disabled || !state || state.ended;
  return <section className="command-panel" aria-labelledby={titleId}>
    <header className="command-heading"><h2 id={titleId}>Command controls</h2></header>
    <div className="command-actions">
      {actions.map((action) => <ActionForm key={action.verb} action={action} onSend={onSend}
        disabled={inactive || (action.verb === "FORMULA" && Boolean(state?.formula_set)) ||
          (action.verb === "OPEN" && !state?.formula_set)} />)}
    </div>
    <div className="command-shortcuts">
      <Button variant="outline" disabled={inactive} onClick={() => onSend("LIST")}>List tabs</Button>
      <Button variant="danger" disabled={inactive} onClick={() => onSend("END")}>End session</Button>
    </div>
  </section>;
}
