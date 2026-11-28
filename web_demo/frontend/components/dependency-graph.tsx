"use client";

import { Graph, layout as layoutGraph, type GraphLabel, type NodeConfig } from "@dagrejs/dagre";
import {
  Background, Handle, MarkerType, Position, ReactFlow, ReactFlowProvider,
  useNodesInitialized, useReactFlow,
  type Edge, type Node, type NodeProps, type XYPosition,
} from "@xyflow/react";
import { GitFork, Maximize, Minus, Plus } from "lucide-react";
import { useEffect, useMemo, useRef } from "react";
import type { Tab } from "@/types/session";
import "@xyflow/react/dist/style.css";
import "./dependency-graph.css";

type Status = "Eligible" | "Blocked" | "Suspended";
type GraphTab = { tab: Tab; status: Status };
type TabNode = Node<{ status: Status; score: string }, "tab">;
type DependencyGraphProps = {
  active: readonly Tab[];
  suspended: readonly Tab[];
  selectedId: string | null;
  onSelect: (tabId: string) => void;
};

const WIDTH = 134;
const HEIGHT = 62;
const FIT_OPTIONS = { padding: 0.2, maxZoom: 1 };

function TabGraphNode({ id, data, selected }: NodeProps<TabNode>) {
  return (
    <div className="tab-graph-node" data-status={data.status} data-selected={selected}>
      <Handle type="target" position={Position.Top} isConnectable={false} />
      <div className="tab-graph-node-heading">
        <b title={`T${id}`}>T{id}</b>
        <span title={`Score ${data.score}`}>{data.score}</span>
      </div>
      <small><i aria-hidden="true" />{data.status}</small>
      <Handle type="source" position={Position.Bottom} isConnectable={false} />
    </div>
  );
}

const nodeTypes = { tab: TabGraphNode };

function positionsFor(topology: string): Map<string, XYPosition> {
  const nodes = topology.split(";").map((pair) => {
    const separator = pair.indexOf(":");
    return { id: pair.slice(0, separator), parent: pair.slice(separator + 1) };
  });
  const graph = new Graph<GraphLabel, NodeConfig & Partial<XYPosition>, Record<string, never>>();
  graph.setGraph({ rankdir: "TB", nodesep: 28, ranksep: 54 });
  graph.setDefaultEdgeLabel(() => ({}));
  for (const { id } of nodes) graph.setNode(id, { width: WIDTH, height: HEIGHT });
  for (const { id, parent } of nodes) {
    if (parent && graph.hasNode(parent)) graph.setEdge(parent, id);
  }
  layoutGraph(graph);
  return new Map(nodes.map(({ id }) => {
    const { x = 0, y = 0 } = graph.node(id) ?? {};
    return [id, { x: x - WIDTH / 2, y: y - HEIGHT / 2 }];
  }));
}

function GraphViewport({ topology }: { topology: string }) {
  const { fitView, zoomIn, zoomOut, viewportInitialized } = useReactFlow<TabNode, Edge>();
  const nodesInitialized = useNodesInitialized();
  const lastFit = useRef<string | null>(null);

  useEffect(() => {
    if (viewportInitialized && nodesInitialized && lastFit.current !== topology) {
      lastFit.current = topology;
      void fitView(FIT_OPTIONS);
    }
  }, [fitView, nodesInitialized, topology, viewportInitialized]);

  return (
    <div className="tab-graph-controls" role="group" aria-label="Graph viewport controls">
      <button type="button" className="button button-outline" aria-label="Zoom in" onClick={() => void zoomIn()}>
        <Plus size={16} aria-hidden="true" />
      </button>
      <button type="button" className="button button-outline" aria-label="Zoom out" onClick={() => void zoomOut()}>
        <Minus size={16} aria-hidden="true" />
      </button>
      <button type="button" className="button button-outline" aria-label="Fit graph to view" onClick={() => void fitView(FIT_OPTIONS)}>
        <Maximize size={15} aria-hidden="true" />
      </button>
    </div>
  );
}

function TabGraphCanvas({ tabs, selectedId, onSelect }: {
  tabs: GraphTab[];
  selectedId: string | null;
  onSelect: DependencyGraphProps["onSelect"];
}) {
  // IDs contain only decimal digits. Sorting independently of status ensures
  // suspending a tab or changing its score does not recompute the layout.
  const topology = tabs.map(({ tab }) => `${tab.id}:${tab.parent_id ?? ""}`).sort().join(";");
  const positions = useMemo(() => positionsFor(topology), [topology]);
  const nodes: TabNode[] = tabs.map(({ tab, status }) => ({
    id: tab.id,
    type: "tab",
    data: { status, score: tab.score_display },
    position: positions.get(tab.id) ?? { x: 0, y: 0 },
    width: WIDTH,
    height: HEIGHT,
    selected: selectedId === tab.id,
    ariaLabel: `T${tab.id}, ${status}, score ${tab.score_display}`,
  }));
  const edges: Edge[] = [];
  for (const { tab, status } of tabs) {
    if (tab.parent_id === null || !positions.has(tab.parent_id)) continue;
    const blocks = status !== "Suspended";
    const color = blocks ? "var(--dim)" : "var(--suspended)";
    edges.push({
      id: `T${tab.parent_id}-T${tab.id}`,
      source: tab.parent_id,
      target: tab.id,
      type: "smoothstep",
      markerEnd: { type: MarkerType.ArrowClosed, width: 15, height: 15, color },
      style: { stroke: color, strokeWidth: 1.5, strokeDasharray: blocks ? undefined : "3 4" },
      ariaLabel: `T${tab.parent_id} is the parent of T${tab.id} (${blocks ? "blocks suspension" : "does not block suspension"})`,
    });
  }

  return (
    <div className="tab-graph-canvas">
      <ReactFlow<TabNode, Edge>
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        onNodeClick={(_, node) => onSelect(node.id)}
        nodesDraggable={false}
        nodesConnectable={false}
        nodesFocusable={false}
        edgesFocusable={false}
        elementsSelectable={false}
        deleteKeyCode={null}
        zoomOnScroll={false}
        zoomOnDoubleClick={false}
        minZoom={0.12}
        maxZoom={2}
        className="dark"
      >
        <Background gap={20} size={1} color="var(--border)" />
        <GraphViewport topology={topology} />
      </ReactFlow>
    </div>
  );
}

export function DependencyGraph({ active, suspended, selectedId, onSelect }: DependencyGraphProps) {
  const tabs: GraphTab[] = [
    ...active.map((tab): GraphTab => ({ tab, status: tab.eligible ? "Eligible" : "Blocked" })),
    ...suspended.map((tab): GraphTab => ({ tab, status: "Suspended" })),
  ];
  const selected = tabs.some(({ tab }) => tab.id === selectedId) ? selectedId : null;

  return (
    <div className="tab-dependency-graph" role="group" aria-label="Tab dependency graph">
      {tabs.length ? (
        <ReactFlowProvider>
          <TabGraphCanvas tabs={tabs} selectedId={selected} onSelect={onSelect} />
        </ReactFlowProvider>
      ) : (
        <div className="tab-graph-canvas tab-graph-empty">
          <GitFork size={23} aria-hidden="true" />
          <strong>No tabs to connect</strong>
          <p>Open a tab with an active parent to see a connection here.</p>
        </div>
      )}
      <div className="tab-graph-footer">
        <div className="tab-graph-legend" aria-label="Dependency legend">
          <span><i aria-hidden="true" /> Parent → active child</span>
          <span><i aria-hidden="true" /> Parent → suspended child</span>
        </div>
        <label className="tab-graph-picker">
          <span>Inspect graph tab</span>
          <select className="field" disabled={!tabs.length} value={selected ?? ""} onChange={(event) => onSelect(event.target.value)}>
            <option value="" disabled>Choose a tab</option>
            {tabs.map(({ tab, status }) => (
              <option key={tab.id} value={tab.id}>
                {`T${tab.id} · ${status} · Score ${tab.score_display} · ${tab.parent_id === null ? "No parent" : `Parent T${tab.parent_id}`}`}
              </option>
            ))}
          </select>
        </label>
      </div>
    </div>
  );
}
