import React, { useEffect, useState } from 'react';
import {
  Bot,
  Clock,
  FileSearch,
  FileText,
  History,
  LayoutList,
  Network,
  RefreshCw,
  Scale,
  Shield,
} from 'lucide-react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { StatusBadge } from '../components/StatusBadge';
import { AssistantTab } from '../components/workspace/AssistantTab';
import { AuditTab } from '../components/workspace/AuditTab';
import { ContradictionsTab } from '../components/workspace/ContradictionsTab';
import { EvidenceTab } from '../components/workspace/EvidenceTab';
import { GapsTab } from '../components/workspace/GapsTab';
import { GraphTab } from '../components/workspace/GraphTab';
import { OverviewTab } from '../components/workspace/OverviewTab';
import { ReportsTab } from '../components/workspace/ReportsTab';
import { TimelineTab } from '../components/workspace/TimelineTab';
import { incidentsApi, intelligenceApi } from '../services/api';
import type { Incident } from '../types/echo';

const TABS = [
  { key: 'overview', label: 'Overview', icon: LayoutList },
  { key: 'evidence', label: 'Evidence', icon: Shield },
  { key: 'graph', label: 'Relationship Graph', icon: Network },
  { key: 'timeline', label: 'Timeline', icon: Clock },
  { key: 'contradictions', label: 'Contradiction Centre', icon: Scale },
  { key: 'assistant', label: 'Investigation Assistant', icon: Bot },
  { key: 'gaps', label: 'Gap Analysis', icon: FileSearch },
  { key: 'reports', label: 'Reports', icon: FileText },
  { key: 'audit', label: 'Audit History', icon: History },
] as const;

type TabKey = (typeof TABS)[number]['key'];

export const IncidentWorkspacePage: React.FC = () => {
  const { incidentId } = useParams<{ incidentId: string }>();
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();

  const [incident, setIncident] = useState<Incident | null>(null);
  const [loading, setLoading] = useState(true);
  const [analyzing, setAnalyzing] = useState(false);
  const [analysisNotice, setAnalysisNotice] = useState('');
  const [error, setError] = useState('');
  const [highlightEvidenceId, setHighlightEvidenceId] = useState<string | null>(null);
  const [selectedEvidenceId, setSelectedEvidenceId] = useState<string | null>(null);

  const rawTab = searchParams.get('tab') || 'overview';
  const activeTab: TabKey = TABS.some((t) => t.key === rawTab)
    ? (rawTab as TabKey)
    : 'overview';

  const loadIncident = async () => {
    if (!incidentId) return;
    try {
      const data = await incidentsApi.get(incidentId);
      setIncident(data);
      sessionStorage.setItem('echo_active_incident', data.id);
    } catch {
      setError('Incident not found or you are not authorized to access it.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    setLoading(true);
    loadIncident();
  }, [incidentId]);

  const switchTab = (tab: TabKey) => {
    setSearchParams({ tab });
  };

  const openEvidenceInVault = (evId: string) => {
    setSelectedEvidenceId(evId);
    switchTab('evidence');
  };

  const handleRunIntelligence = async () => {
    if (!incident) return;
    setAnalyzing(true);
    setAnalysisNotice('');
    try {
      const res = await intelligenceApi.analyze(incident.id);
      setAnalysisNotice(
        `Intelligence sync complete: ${res.relationships_count} relationships, ${res.contradictions_count} contradictions, ${res.completeness_score}% completeness.`
      );
      await loadIncident();
    } catch {
      setError('Failed to execute unified intelligence analysis.');
    } finally {
      setAnalyzing(false);
    }
  };

  if (loading) {
    return (
      <div className="echo-panel rounded-xl p-10 text-center text-slate-300">
        Loading incident workspace...
      </div>
    );
  }

  if (error || !incident) {
    return (
      <div className="echo-panel rounded-xl p-6 space-y-3">
        <div className="text-rose-300 text-sm">{error || 'Incident unavailable.'}</div>
        <button
          onClick={() => navigate('/incidents')}
          className="px-4 py-2 rounded-lg bg-slate-800 text-slate-200 text-xs"
        >
          Back to My Incidents
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {/* Incident Header */}
      <div className="echo-panel rounded-xl p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-xl font-bold text-white">{incident.title}</h1>
            {incident.is_demo && (
              <span className="text-[10px] px-2 py-0.5 rounded bg-emerald-950 text-emerald-300 border border-emerald-500/40 font-semibold">
                DEMO ONLY
              </span>
            )}
            <StatusBadge status={incident.processing_status} />
          </div>
          <div className="text-xs text-slate-400 mt-1 space-x-3">
            <span className="text-cyan-400">{incident.category}</span>
            <span>•</span>
            <span className="font-mono">ID: {incident.id}</span>
            <span>•</span>
            <span>{incident.evidence_count} evidence files</span>
          </div>
        </div>

        <button
          onClick={handleRunIntelligence}
          disabled={analyzing}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-cyan-500/15 hover:bg-cyan-500/25 text-cyan-300 border border-cyan-400/40 text-xs font-semibold shrink-0 disabled:opacity-50"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${analyzing ? 'animate-spin' : ''}`} />
          {analyzing ? 'Analyzing Engines...' : 'Run Full Intelligence Analysis'}
        </button>
      </div>

      {analysisNotice && (
        <div className="p-3 rounded-lg bg-emerald-950/60 border border-emerald-500/40 text-emerald-200 text-xs">
          {analysisNotice}
        </div>
      )}

      {/* Workspace Tabs */}
      <div className="flex flex-wrap gap-1.5 border-b border-cyan-500/20 pb-2">
        {TABS.map((t) => {
          const Icon = t.icon;
          const active = activeTab === t.key;
          return (
            <button
              key={t.key}
              onClick={() => switchTab(t.key)}
              className={`inline-flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-medium transition-colors ${
                active
                  ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-400/40'
                  : 'text-slate-300 hover:bg-slate-800/70 hover:text-white border border-transparent'
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              {t.label}
            </button>
          );
        })}
      </div>

      {/* Tab Content */}
      {activeTab === 'overview' && (
        <OverviewTab incident={incident} onUpdated={(u) => setIncident(u)} />
      )}
      {activeTab === 'evidence' && (
        <EvidenceTab
          incidentId={incident.id}
          initialSelectedEvidenceId={selectedEvidenceId}
          onChanged={loadIncident}
        />
      )}
      {activeTab === 'graph' && (
        <GraphTab
          incidentId={incident.id}
          highlightEvidenceId={highlightEvidenceId}
          onOpenEvidence={openEvidenceInVault}
          onChanged={loadIncident}
        />
      )}
      {activeTab === 'timeline' && (
        <TimelineTab
          incidentId={incident.id}
          onSelectEvidenceForGraph={(evId) => {
            setHighlightEvidenceId(evId);
            switchTab('graph');
          }}
          onOpenContradictions={() => switchTab('contradictions')}
        />
      )}
      {activeTab === 'contradictions' && (
        <ContradictionsTab
          incidentId={incident.id}
          onOpenEvidence={openEvidenceInVault}
          onChanged={loadIncident}
        />
      )}
      {activeTab === 'assistant' && (
        <AssistantTab incidentId={incident.id} onOpenEvidence={openEvidenceInVault} />
      )}
      {activeTab === 'gaps' && (
        <GapsTab incidentId={incident.id} onChanged={loadIncident} />
      )}
      {activeTab === 'reports' && <ReportsTab incidentId={incident.id} />}
      {activeTab === 'audit' && <AuditTab incidentId={incident.id} />}
    </div>
  );
};
