"use client";

import { Button } from "@/components/ui/button";

export default function WorkspaceError({ reset }: { reset: () => void }) {
  return <main className="workspace"><h1>Workspace could not load</h1><p className="panel-caption">Try opening it again.</p><Button onClick={reset}>Try again</Button></main>;
}
