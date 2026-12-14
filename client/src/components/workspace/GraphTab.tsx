import React, { useEffect, useMemo, useRef, useState } from 'react';
import cytoscape from 'cytoscape';
import {
  Check,
  ExternalLink,
  GitBranch,
  Maximize2,
  Plus,
  RefreshCw,
  RotateCcw,
  Search,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import { graphApi } from '../../services/api';
import type { EvidenceRelationship, GraphData, GraphNode } from '../../types/echo';
import { StatusBadge } from '../StatusBadge';

export const GraphTab: React.FC<{
  incidentId: string;
  highlightEvidenceId?: string | null;
  onOpenEvidence?: (evidenceId: string) => void;
  onChanged: () => void;
}> = ({ incidentId, highlightEvidenceId, onOpenEvidence, onChanged }) => {
  const cyContainerRef = useRef<HTMLDivElement>(null);
  const cyInstanceRef = useRef<cytoscape.Core | null>(null);

  const [graph, setGraph] = useState<GraphData | null>(null);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [entityTypeFilter, setEntityTypeFilter] = useState<string>('ALL');
  const [evidenceFormatFilter, setEvidenceFormatFilter] = useState<string>('ALL');
  const [expandedNodeId, setExpandedNodeId] = useState<string | null>(null);
  const [visibleNodeTypes, setVisibleNodeTypes] = useState<Record<string, boolean>>({
    EVIDENCE: true,
    ENTITY: true,
    EVENT: true,
  });

  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
  const [selectedEdge, setSelectedEdge] = useState<EvidenceRelationship | null>(null);
  const [showManualModal, setShowManualModal] = useState(false);

  // Manual link form state
  const [srcId, setSrcId] = useState('');
  const [tgtId, setTgtId] = useState('');
  const [relType, setRelType] = useState('USER_LINKED');
  const [explanation, setExplanation] = useState('');
  const [error, setError] = useState('');

  const loadGraph = async (rebuild = false) => {
    setLoading(true);
    setError('');
    try {
      const data = await graphApi.get(incidentId, rebuild);
      setGraph(data);
    } catch {
      setError('Failed to load Evidence Continuity Graph.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadGraph(false);
  }, [incidentId]);

  const entitySubTypes = useMemo(() => {
    if (!graph) return [];
    const set = new Set<string>();
    graph.nodes
      .filter((n) => n.node_type === 'ENTITY')
      .forEach((n) => set.add(n.sub_type));
    return Array.from(set).sort();
  }, [graph]);

  const evidenceFormats = useMemo(() => {
    if (!graph) return [];
    const set = new Set<string>();
    graph.nodes
      .filter((n) => n.node_type === 'EVIDENCE' && n.sub_type)
      .forEach((n) => set.add(n.sub_type));
    return Array.from(set).sort();
  }, [graph]);

  const filteredData = useMemo(() => {
    if (!graph) return { nodes: [], edges: [] };
    const q = searchQuery.trim().toLowerCase();

    const expandedNeighborIds = new Set<string>();
    if (expandedNodeId) {
      expandedNeighborIds.add(expandedNodeId);
      graph.edges.forEach((e) => {
        if (e.review_status === 'REJECTED') return;
        if (e.source_node_id === expandedNodeId) expandedNeighborIds.add(e.target_node_id);
        if (e.target_node_id === expandedNodeId) expandedNeighborIds.add(e.source_node_id);
      });
    }

    const visibleNodes = graph.nodes.filter((n) => {
      if (expandedNodeId && !expandedNeighborIds.has(n.id)) return false;
      if (!visibleNodeTypes[n.node_type]) return false;
      if (n.node_type === 'EVIDENCE' && evidenceFormatFilter !== 'ALL' && n.sub_type !== evidenceFormatFilter) {
        return false;
      }
      if (n.node_type === 'ENTITY' && entityTypeFilter !== 'ALL' && n.sub_type !== entityTypeFilter) {
        return false;
      }
      if (q && !n.label.toLowerCase().includes(q) && !n.sub_type.toLowerCase().includes(q)) {
        return false;
      }
      return true;
    });
    const nodeIdSet = new Set(visibleNodes.map((n) => n.id));

    const visibleEdges = graph.edges.filter((e) => {
      if (statusFilter !== 'REJECTED' && e.review_status === 'REJECTED') return false;
      if (statusFilter !== 'ALL' && e.review_status !== statusFilter) return false;
      return nodeIdSet.has(e.source_node_id) && nodeIdSet.has(e.target_node_id);
    });

    return { nodes: visibleNodes, edges: visibleEdges };
  }, [graph, searchQuery, statusFilter, entityTypeFilter, evidenceFormatFilter, visibleNodeTypes, expandedNodeId]);

  useEffect(() => {
    if (!cyContainerRef.current || !graph) return;
    if (cyInstanceRef.current) {
      cyInstanceRef.current.destroy();
    }

    const elements: cytoscape.ElementDefinition[] = [
      ...filteredData.nodes.map((n) => ({
        data: {
          id: n.id,
          label: n.label.length > 26 ? `${n.label.slice(0, 24)}…` : n.label,
          nodeType: n.node_type,
          subType: n.sub_type,
          highlighted: highlightEvidenceId === n.id ? 'yes' : 'no',
          hasContradiction: n.data?.has_contradiction ? 'yes' : 'no',
        },
      })),
      ...filteredData.edges.map((e) => ({
        data: {
          id: e.id,
          source: e.source_node_id,
          target: e.target_node_id,
          label: e.relationship_type,
          reviewStatus: e.review_status,
        },
      })),
    ];

    const cy = cytoscape({
      container: cyContainerRef.current,
      elements,
      style: [
        {
          selector: 'node[nodeType="EVIDENCE"]',
          style: {
            shape: 'round-rectangle',
            'background-color': '#0e7490',
            'border-color': '#22d3ee',
            'border-width': 2,
            color: '#f8fafc',
            label: 'data(label)',
            'font-size': '10px',
            'text-valign': 'bottom',
            'text-margin-y': 5,
            width: 34,
            height: 28,
          },
        },
        {
          selector: 'node[nodeType="ENTITY"]',
          style: {
            shape: 'diamond',
            'background-color': '#1e293b',
            'border-color': '#38bdf8',
            'border-width': 2,
            color: '#cbd5e1',
            label: 'data(label)',
            'font-size': '9px',
            'text-valign': 'bottom',
            'text-margin-y': 4,
            width: 24,
            height: 24,
          },
        },
        {
          selector: 'node[nodeType="EVENT"]',
          style: {
            shape: 'ellipse',
            'background-color': '#064e3b',
            'border-color': '#10b981',
            'border-width': 2,
            color: '#d1fae5',
            label: 'data(label)',
            'font-size': '9px',
            'text-valign': 'bottom',
            'text-margin-y': 4,
            width: 26,
            height: 26,
          },
        },
        {
          selector: 'node[hasContradiction="yes"]',
          style: {
            'border-color': '#f43f5e',
            'border-width': 3.5,
          },
        },
        {
          selector: 'node[highlighted="yes"]',
          style: {
            'border-color': '#f59e0b',
            'border-width': 4,
          },
        },
        {
          selector: 'edge',
          style: {
            width: 2,
            'line-color': '#64748b',
            'target-arrow-color': '#64748b',
            'target-arrow-shape': 'triangle',
            'curve-style': 'bezier',
            label: 'data(label)',
            'font-size': '8px',
            color: '#94a3b8',
            'text-rotation': 'autorotate',
          },
        },
        {
          selector: 'edge[reviewStatus="VERIFIED"]',
          style: {
            'line-color': '#10b981',
            'target-arrow-color': '#10b981',
            'line-style': 'solid',
            width: 3,
          },
        },
        {
          selector: 'edge[reviewStatus="USER_LINKED"]',
          style: {
            'line-color': '#22d3ee',
            'target-arrow-color': '#22d3ee',
            'line-style': 'solid',
            width: 3,
          },
        },
        {
          selector: 'edge[reviewStatus="AI_SUGGESTED"]',
          style: {
            'line-color': '#f59e0b',
            'target-arrow-color': '#f59e0b',
            'line-style': 'dashed',
          },
        },
        {
          selector: 'edge[reviewStatus="UNCERTAIN"]',
          style: {
            'line-color': '#fb923c',
            'target-arrow-color': '#fb923c',
            'line-style': 'dotted',
          },
        },
        {
          selector: 'edge[reviewStatus="CONFLICTING"]',
          style: {
            'line-color': '#f43f5e',
            'target-arrow-color': '#f43f5e',
            'line-style': 'solid',
            width: 3,
          },
        },
        {
          selector: 'edge[reviewStatus="REJECTED"]',
          style: {
            'line-color': '#475569',
            'target-arrow-color': '#475569',
            'line-style': 'dotted',
            opacity: 0.45,
          },
        },
      ],
      layout: {
        name: 'cose',
        animate: false,
        nodeRepulsion: () => 5500,
        idealEdgeLength: () => 110,
      },
    });

    cy.on('tap', 'node', (evt) => {
      const id = evt.target.id();
      const found = graph.nodes.find((n) => n.id === id) || null;
      setSelectedNode(found);
      setSelectedEdge(null);
    });

    cy.on('tap', 'edge', (evt) => {
      const id = evt.target.id();
      const found = graph.edges.find((e) => e.id === id) || null;
      setSelectedEdge(found);
      setSelectedNode(null);
    });

    cyInstanceRef.current = cy;
    return () => {
      cy.destroy();
    };
  }, [filteredData, graph, highlightEvidenceId]);

  const handleReview = async (
    relId: string,
    decision: 'APPROVE' | 'REJECT' | 'UNCERTAIN' | 'CONFLICTING' | 'UNDO'
  ) => {
    try {
      const updated = await graphApi.review(relId, decision, incidentId);
      if (selectedEdge?.id === relId) {
        setSelectedEdge(decision === 'REJECT' && statusFilter !== 'REJECTED' ? null : updated);
      }
      await loadGraph(false);
      onChanged();
    } catch {
      setError('Failed to update relationship review status.');
    }
  };

  const handleCreateManual = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!graph || !srcId || !tgtId || !explanation.trim()) return;
    const srcNode = graph.nodes.find((n) => n.id === srcId);
    const tgtNode = graph.nodes.find((n) => n.id === tgtId);
    if (!srcNode || !tgtNode) return;

    const supIds: string[] = [];
    if (srcNode.node_type === 'EVIDENCE') supIds.push(srcNode.id);
    if (tgtNode.node_type === 'EVIDENCE') supIds.push(tgtNode.id);

    try {
      await graphApi.createRelationship(incidentId, {
        source_node_type: srcNode.node_type,
        source_node_id: srcNode.id,
        target_node_type: tgtNode.node_type,
        target_node_id: tgtNode.id,
        relationship_type: relType,
        explanation,
        supporting_evidence_ids: supIds,
      });
      setShowManualModal(false);
      setExplanation('');
      await loadGraph(false);
      onChanged();
    } catch {
      setError('Could not create manual relationship.');
    }
  };

  const pendingCrossEdges = useMemo(() => {
    if (!graph) return [];
    return graph.edges.filter(
      (e) =>
        (e.review_status === 'AI_SUGGESTED' || e.review_status === 'UNCERTAIN') &&
        e.source_node_type === 'EVIDENCE' &&
        e.target_node_type === 'EVIDENCE'
    );
  }, [graph]);

  const connectedEdgesForSelectedNode = useMemo(() => {
    if (!graph || !selectedNode) return [];
    return graph.edges.filter(
      (e) =>
        e.review_status !== 'REJECTED' &&
        (e.source_node_id === selectedNode.id || e.target_node_id === selectedNode.id)
    );
  }, [graph, selectedNode]);

  return (
    <div className="space-y-5">
      {/* Toolbar */}
      <div className="echo-panel rounded-xl p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-2.5" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search nodes..."
              className="echo-input rounded-lg pl-8 pr-3 py-1.5 text-xs w-44"
            />
          </div>

          <select
            aria-label="Filter by relationship status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="echo-input rounded-lg px-2.5 py-1.5 text-xs"
          >
            <option value="ALL">All Edge Statuses</option>
            <option value="VERIFIED">VERIFIED</option>
            <option value="USER_LINKED">USER_LINKED</option>
            <option value="AI_SUGGESTED">AI_SUGGESTED</option>
            <option value="UNCERTAIN">UNCERTAIN</option>
            <option value="CONFLICTING">CONFLICTING</option>
            <option value="REJECTED">REJECTED</option>
          </select>

          <select
            aria-label="Filter by evidence type"
            value={evidenceFormatFilter}
            onChange={(e) => setEvidenceFormatFilter(e.target.value)}
            className="echo-input rounded-lg px-2.5 py-1.5 text-xs"
          >
            <option value="ALL">All Evidence Types</option>
            {evidenceFormats.map((fmt) => (
              <option key={fmt} value={fmt}>
                {fmt}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by entity type"
            value={entityTypeFilter}
            onChange={(e) => setEntityTypeFilter(e.target.value)}
            className="echo-input rounded-lg px-2.5 py-1.5 text-xs"
          >
            <option value="ALL">All Entity Types</option>
            {entitySubTypes.map((st) => (
              <option key={st} value={st}>
                {st}
              </option>
            ))}
          </select>

          {(['EVIDENCE', 'ENTITY', 'EVENT'] as const).map((cat) => (
            <label
              key={cat}
              className="inline-flex items-center gap-1.5 text-xs text-slate-300 px-2 py-1 rounded bg-slate-800/70 cursor-pointer"
            >
              <input
                type="checkbox"
                checked={visibleNodeTypes[cat]}
                onChange={(e) =>
                  setVisibleNodeTypes((prev) => ({ ...prev, [cat]: e.target.checked }))
                }
              />
              {cat}
            </label>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => cyInstanceRef.current?.zoom((cyInstanceRef.current?.zoom() || 1) * 1.2)}
            className="p-1.5 rounded bg-slate-800 text-slate-200 hover:text-cyan-300"
            title="Zoom in"
          >
            <ZoomIn className="w-4 h-4" />
          </button>
          <button
            onClick={() => cyInstanceRef.current?.zoom((cyInstanceRef.current?.zoom() || 1) * 0.8)}
            className="p-1.5 rounded bg-slate-800 text-slate-200 hover:text-cyan-300"
            title="Zoom out"
          >
            <ZoomOut className="w-4 h-4" />
          </button>
          <button
            onClick={() => cyInstanceRef.current?.fit()}
            className="p-1.5 rounded bg-slate-800 text-slate-200 hover:text-cyan-300"
            title="Fit graph"
          >
            <Maximize2 className="w-4 h-4" />
          </button>
          <button
            onClick={() => loadGraph(true)}
            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-slate-200"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Rebuild Graph
          </button>
          <button
            onClick={() => {
              if (graph && graph.nodes.length >= 2) {
                setSrcId(graph.nodes[0].id);
                setTgtId(graph.nodes[1].id);
              }
              setShowManualModal(true);
            }}
            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-cyan-500 text-[#07111e] text-xs font-semibold"
          >
            <Plus className="w-3.5 h-3.5" />
            Link Nodes Manually
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-rose-950/70 border border-rose-500/40 text-rose-200 text-xs">
          {error}
        </div>
      )}

      {/* Main Canvas + Inspector */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 echo-panel rounded-xl p-4 flex flex-col">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3 text-xs text-slate-400">
            <div className="flex flex-wrap gap-3">
              <span className="text-cyan-300">■ Evidence</span>
              <span className="text-sky-300">◆ Entity</span>
              <span className="text-emerald-300">● Event</span>
              <span className="text-emerald-400">― VERIFIED</span>
              <span className="text-amber-400">--- AI_SUGGESTED</span>
              <span className="text-rose-400">··· UNCERTAIN</span>
            </div>
            {graph && (
              <span>
                {filteredData.nodes.length} nodes / {filteredData.edges.length} edges
              </span>
            )}
          </div>

          {loading ? (
            <div className="h-[460px] flex items-center justify-center text-slate-400 text-sm">
              Constructing NetworkX Evidence Continuity Graph...
            </div>
          ) : filteredData.nodes.length === 0 ? (
            <div className="h-[460px] flex items-center justify-center text-slate-400 text-sm">
              Upload and process evidence files to generate the Evidence Continuity Graph.
            </div>
          ) : (
            <div
              ref={cyContainerRef}
              data-testid="cytoscape-graph"
              className="h-[460px] w-full rounded-lg bg-[#07111e] border border-slate-800"
            />
          )}
        </div>

        {/* Right Inspector & Review Queue */}
        <div className="space-y-4">
          {/* Selected Node or Edge */}
          <div className="echo-panel rounded-xl p-4 space-y-3">
            <h3 className="text-sm font-semibold text-white">Graph Node / Relationship Inspector</h3>
            {selectedEdge ? (
              <div className="space-y-2.5 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-cyan-300">
                    {selectedEdge.relationship_type}
                  </span>
                  <StatusBadge status={selectedEdge.review_status} />
                </div>
                <p className="text-slate-200 leading-relaxed">{selectedEdge.explanation}</p>
                <div className="text-slate-400">
                  Confidence: {Math.round(selectedEdge.confidence * 100)}% • Method:{' '}
                  {selectedEdge.matching_method || selectedEdge.generation_method}
                </div>
                {selectedEdge.related_entity && (
                  <div className="text-slate-400 font-mono text-[11px]">
                    Related Entity: {selectedEdge.related_entity}
                  </div>
                )}
                <div className="flex flex-wrap gap-2 pt-1">
                  <button
                    onClick={() => handleReview(selectedEdge.id, 'APPROVE')}
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded bg-emerald-500/20 text-emerald-300 border border-emerald-500/40"
                  >
                    <Check className="w-3.5 h-3.5" /> Approve
                  </button>
                  <button
                    onClick={() => handleReview(selectedEdge.id, 'REJECT')}
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded bg-rose-500/20 text-rose-300 border border-rose-500/40"
                  >
                    <X className="w-3.5 h-3.5" /> Reject
                  </button>
                  {(selectedEdge.previous_review_status || selectedEdge.reviewed_at) && (
                    <button
                      onClick={() => handleReview(selectedEdge.id, 'UNDO')}
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded bg-slate-800 text-slate-200 border border-slate-600/50"
                    >
                      <RotateCcw className="w-3.5 h-3.5" /> Undo
                    </button>
                  )}
                </div>
              </div>
            ) : selectedNode ? (
              <div className="space-y-2.5 text-xs">
                <div className="flex items-center justify-between">
                  <span className="text-cyan-300 font-semibold">{selectedNode.node_type}</span>
                  <span className="text-slate-400">{selectedNode.sub_type}</span>
                </div>
                <div className="text-sm font-semibold text-white break-all">
                  {selectedNode.label}
                </div>
                {Boolean(selectedNode.data?.has_contradiction) && (
                  <div className="p-2 rounded bg-rose-950/60 border border-rose-500/40 text-rose-200 text-[11px]">
                    Contains unresolved contradiction ({String(selectedNode.data?.contradiction_count || 1)} flagged).
                  </div>
                )}
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() =>
                      setExpandedNodeId((prev) => (prev === selectedNode.id ? null : selectedNode.id))
                    }
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-cyan-300 border border-cyan-500/30"
                  >
                    <GitBranch className="w-3 h-3" />
                    {expandedNodeId === selectedNode.id ? 'Show Full Graph' : 'Focus Related'}
                  </button>
                  {selectedNode.node_type === 'EVIDENCE' && onOpenEvidence && (
                    <button
                      type="button"
                      onClick={() => onOpenEvidence(selectedNode.id)}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-cyan-500/15 hover:bg-cyan-500/25 text-cyan-300 border border-cyan-400/30"
                    >
                      Open Source <ExternalLink className="w-3 h-3" />
                    </button>
                  )}
                </div>
                <div className="text-slate-400">
                  Connected relationships ({connectedEdgesForSelectedNode.length}):
                </div>
                <div className="max-h-44 overflow-y-auto space-y-1.5">
                  {connectedEdgesForSelectedNode.map((e) => (
                    <div
                      key={e.id}
                      onClick={() => {
                        setSelectedEdge(e);
                        setSelectedNode(null);
                      }}
                      className="echo-panel-subtle rounded p-2 cursor-pointer hover:border-cyan-400/40"
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-cyan-300 font-medium">{e.relationship_type}</span>
                        <StatusBadge status={e.review_status} />
                      </div>
                      <p className="text-[11px] text-slate-300 mt-1">{e.explanation}</p>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <p className="text-xs text-slate-400">
                Click any node or edge in the graph to inspect provenance, explanations, and review actions.
              </p>
            )}
          </div>

          {/* Suggested Cross-Evidence Relationships Queue */}
          <div className="echo-panel rounded-xl p-4 space-y-3">
            <h3 className="text-sm font-semibold text-white">
              Cross-Evidence Suggestions ({pendingCrossEdges.length})
            </h3>
            <p className="text-[11px] text-slate-400">
              AI-suggested connections never become verified facts automatically. Approve or reject each below.
            </p>
            {pendingCrossEdges.length === 0 ? (
              <p className="text-xs text-emerald-300">
                All cross-evidence suggestions have been reviewed.
              </p>
            ) : (
              <div className="max-h-72 overflow-y-auto space-y-2 pr-1">
                {pendingCrossEdges.map((rel) => (
                  <div key={rel.id} className="echo-panel-subtle rounded-lg p-3 space-y-2 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-amber-300">{rel.relationship_type}</span>
                      <StatusBadge status={rel.review_status} />
                    </div>
                    <p className="text-slate-200 leading-relaxed">{rel.explanation}</p>
                    <div className="text-[11px] text-slate-400">
                      Confidence: {Math.round(rel.confidence * 100)}%
                    </div>
                    <div className="flex gap-2">
                      <button
                        onClick={() => handleReview(rel.id, 'APPROVE')}
                        className="px-2.5 py-1 rounded bg-emerald-500/20 hover:bg-emerald-500/30 text-emerald-300 border border-emerald-500/40 font-medium"
                      >
                        Approve
                      </button>
                      <button
                        onClick={() => handleReview(rel.id, 'REJECT')}
                        className="px-2.5 py-1 rounded bg-rose-500/20 hover:bg-rose-500/30 text-rose-300 border border-rose-500/40 font-medium"
                      >
                        Reject
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Manual Relationship Modal */}
      {showManualModal && graph && (
        <div className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4">
          <form
            onSubmit={handleCreateManual}
            className="echo-panel rounded-xl max-w-lg w-full p-6 space-y-4"
          >
            <h3 className="text-base font-semibold text-white">Create Manual Relationship</h3>
            <div className="space-y-3 text-xs">
              <div>
                <label className="block text-slate-400 mb-1">Source Node</label>
                <select
                  value={srcId}
                  onChange={(e) => setSrcId(e.target.value)}
                  className="echo-input w-full rounded-lg px-3 py-2"
                >
                  {graph.nodes.map((n) => (
                    <option key={n.id} value={n.id}>
                      [{n.node_type}] {n.label}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Target Node</label>
                <select
                  value={tgtId}
                  onChange={(e) => setTgtId(e.target.value)}
                  className="echo-input w-full rounded-lg px-3 py-2"
                >
                  {graph.nodes.map((n) => (
                    <option key={n.id} value={n.id}>
                      [{n.node_type}] {n.label}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Relationship Type</label>
                <select
                  value={relType}
                  onChange={(e) => setRelType(e.target.value)}
                  className="echo-input w-full rounded-lg px-3 py-2"
                >
                  <option value="USER_LINKED">USER_LINKED</option>
                  <option value="SAME_ENTITY">SAME_ENTITY</option>
                  <option value="SAME_TRANSACTION">SAME_TRANSACTION</option>
                  <option value="PRECEDES">PRECEDES</option>
                  <option value="REFERENCES">REFERENCES</option>
                </select>
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Explanation *</label>
                <textarea
                  required
                  minLength={5}
                  rows={3}
                  value={explanation}
                  onChange={(e) => setExplanation(e.target.value)}
                  placeholder="Explain why these two items are connected..."
                  className="echo-input w-full rounded-lg px-3 py-2"
                />
              </div>
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowManualModal(false)}
                className="px-4 py-2 rounded-lg bg-slate-800 text-slate-200 text-xs"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="px-4 py-2 rounded-lg bg-cyan-500 text-[#07111e] text-xs font-semibold"
              >
                Save Relationship
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
