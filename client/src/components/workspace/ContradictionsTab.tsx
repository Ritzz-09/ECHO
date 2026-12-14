import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  ExternalLink,
  RefreshCw,
  Scale,
  ShieldAlert,
} from 'lucide-react';
import { contradictionsApi } from '../../services/api';
import type { Contradiction, ContradictionSummary } from '../../types/echo';
import { StatusBadge } from '../StatusBadge';

const CATEGORIES = [
  'ALL',
  'TIMESTAMP_CONTRADICTION',
  'ENTITY_INCONSISTENCY',
  'TRANSACTION_INCONSISTENCY',
  'URL_DOMAIN_INCONSISTENCY',
  'DUPLICATE_EVIDENCE',
  'CHRONOLOGICAL_INCONSISTENCY',
];

export const ContradictionsTab: React.FC<{
  incidentId: string;
  onOpenEvidence: (evidenceId: string) => void;
  onChanged: () => void;
}> = ({ incidentId, onOpenEvidence, onChanged }) => {
  const [summary, setSummary] = useState<ContradictionSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [categoryFilter, setCategoryFilter] = useState('ALL');
  const [severityFilter, setSeverityFilter] = useState('ALL');
  const [statusFilter, setStatusFilter] = useState('ALL');

  const [resolvingItem, setResolvingItem] = useState<Contradiction | null>(null);
  const [resolutionType, setResolutionType] = useState<
    'RESOLVED' | 'EXPLAINED' | 'FALSE_POSITIVE' | 'REOPENED'
  >('EXPLAINED');
  const [explanation, setExplanation] = useState('');
  const [error, setError] = useState('');

  const loadData = async (refresh = false) => {
    if (refresh) setRefreshing(true);
    else setLoading(true);
    setError('');
    try {
      const res = await contradictionsApi.list(incidentId, {
        category: categoryFilter,
        severity: severityFilter,
        resolution_status: statusFilter,
        refresh,
      });
      setSummary(res);
    } catch {
      setError('Failed to load contradiction analysis.');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    loadData(false);
  }, [incidentId, categoryFilter, severityFilter, statusFilter]);

  const handleResolveSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!resolvingItem || !explanation.trim()) return;
    try {
      await contradictionsApi.resolve(incidentId, resolvingItem.id, {
        resolution_type: resolutionType,
        explanation: explanation.trim(),
      });
      setResolvingItem(null);
      setExplanation('');
      await loadData(false);
      onChanged();
    } catch {
      setError('Failed to save contradiction resolution.');
    }
  };

  return (
    <div className="space-y-6">
      {/* Header & Summary Cards */}
      <div className="echo-panel rounded-xl p-6 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h2 className="text-lg font-bold text-white flex items-center gap-2">
              <Scale className="w-5 h-5 text-rose-400" />
              Contradiction &amp; Inconsistency Centre
            </h2>
            <p className="text-xs text-slate-400 mt-1">
              Identifies disagreements across evidence records without deleting or silently overriding original values.
            </p>
          </div>
          <button
            onClick={() => loadData(true)}
            disabled={refreshing}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-cyan-500/20 hover:bg-cyan-500/30 text-cyan-300 border border-cyan-400/40 text-xs font-semibold"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? 'animate-spin' : ''}`} />
            {refreshing ? 'Scanning Artifacts...' : 'Re-Scan Contradictions'}
          </button>
        </div>

        {summary && (
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
            <div className="echo-panel-subtle rounded-lg p-3 text-center">
              <div className="text-xl font-bold text-white">{summary.total}</div>
              <div className="text-[11px] text-slate-400">Total Detected</div>
            </div>
            <div className="echo-panel-subtle rounded-lg p-3 text-center">
              <div className="text-xl font-bold text-rose-400">{summary.by_severity.HIGH || 0}</div>
              <div className="text-[11px] text-slate-400">High Severity</div>
            </div>
            <div className="echo-panel-subtle rounded-lg p-3 text-center">
              <div className="text-xl font-bold text-amber-400">{summary.by_severity.MEDIUM || 0}</div>
              <div className="text-[11px] text-slate-400">Medium Severity</div>
            </div>
            <div className="echo-panel-subtle rounded-lg p-3 text-center">
              <div className="text-xl font-bold text-emerald-400">{summary.by_severity.LOW || 0}</div>
              <div className="text-[11px] text-slate-400">Low Severity</div>
            </div>
            <div className="echo-panel-subtle rounded-lg p-3 text-center">
              <div className="text-xl font-bold text-orange-300">{summary.unresolved}</div>
              <div className="text-[11px] text-slate-400">Unresolved</div>
            </div>
            <div className="echo-panel-subtle rounded-lg p-3 text-center">
              <div className="text-xl font-bold text-cyan-300">{summary.resolved}</div>
              <div className="text-[11px] text-slate-400">Resolved / Explained</div>
            </div>
          </div>
        )}

        {/* Filters */}
        <div className="flex flex-wrap gap-3 pt-1">
          <select
            aria-label="Filter contradictions by category"
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="echo-input rounded-lg px-3 py-1.5 text-xs"
          >
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>
                {c === 'ALL' ? 'All Categories' : c}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter contradictions by severity"
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
            className="echo-input rounded-lg px-3 py-1.5 text-xs"
          >
            <option value="ALL">All Severities</option>
            <option value="HIGH">HIGH</option>
            <option value="MEDIUM">MEDIUM</option>
            <option value="LOW">LOW</option>
          </select>

          <select
            aria-label="Filter contradictions by resolution status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="echo-input rounded-lg px-3 py-1.5 text-xs"
          >
            <option value="ALL">All Statuses</option>
            <option value="UNRESOLVED">UNRESOLVED</option>
            <option value="RESOLVED">RESOLVED</option>
            <option value="EXPLAINED">EXPLAINED</option>
            <option value="FALSE_POSITIVE">FALSE_POSITIVE</option>
          </select>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-rose-950/70 border border-rose-500/40 text-rose-200 text-xs">
          {error}
        </div>
      )}

      {/* Contradiction Cards */}
      {loading ? (
        <div className="echo-panel rounded-xl p-8 text-center text-slate-400">
          Analyzing evidence contradictions...
        </div>
      ) : !summary || summary.contradictions.length === 0 ? (
        <div className="echo-panel rounded-xl p-8 text-center text-slate-300 text-sm">
          No contradictions match the active filters.
        </div>
      ) : (
        <div className="space-y-4">
          {summary.contradictions.map((c) => (
            <div key={c.id} className="echo-panel rounded-xl p-5 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusBadge status={c.severity} />
                    <span className="text-xs font-semibold text-cyan-300">{c.category}</span>
                    <StatusBadge status={c.resolution_status} />
                    <span className="text-[11px] text-slate-400">
                      Confidence: {Math.round(c.confidence * 100)}%
                    </span>
                  </div>
                  <p className="text-sm text-white leading-relaxed">{c.explanation}</p>
                </div>

                <div className="flex gap-2">
                  <button
                    onClick={() => {
                      setResolvingItem(c);
                      setResolutionType(c.resolution_status === 'UNRESOLVED' ? 'EXPLAINED' : 'REOPENED');
                      setExplanation('');
                    }}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-cyan-300 border border-cyan-500/30 text-xs font-medium"
                  >
                    {c.resolution_status === 'UNRESOLVED' ? (
                      <>
                        <CheckCircle2 className="w-3.5 h-3.5" /> Resolve / Explain
                      </>
                    ) : (
                      <>
                        <ShieldAlert className="w-3.5 h-3.5" /> Update / Reopen
                      </>
                    )}
                  </button>
                </div>
              </div>

              {/* Side-by-side conflicting values */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {c.conflicting_values.map((val, idx) => (
                  <div
                    key={idx}
                    className="echo-panel-subtle rounded-lg p-3 space-y-1.5 text-xs border-l-2 border-l-rose-400"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-white truncate">
                        {val.evidence_filename}
                      </span>
                      <button
                        onClick={() => onOpenEvidence(val.evidence_id)}
                        className="inline-flex items-center gap-1 text-cyan-300 hover:text-cyan-200 shrink-0"
                      >
                        Open Original <ExternalLink className="w-3 h-3" />
                      </button>
                    </div>
                    <div className="text-slate-400">
                      Field: <span className="text-slate-200">{val.field}</span> ({val.source_location || 'document'})
                    </div>
                    <div className="font-mono text-rose-300 break-all">
                      Raw: {val.raw_value ?? 'MISSING'} | Normalized: {val.normalized_value}
                    </div>
                  </div>
                ))}
              </div>

              {/* Resolution History (original values always preserved) */}
              {c.resolutions.length > 0 && (
                <div className="pt-2 border-t border-slate-800 space-y-1.5">
                  <div className="text-[11px] uppercase tracking-wider text-slate-400">
                    Resolution History (Audit Preserved)
                  </div>
                  {c.resolutions.map((r) => (
                    <div
                      key={r.id}
                      className="text-xs text-slate-300 bg-[#07111e] rounded p-2 border border-slate-800 flex flex-wrap justify-between gap-2"
                    >
                      <span>
                        <strong className="text-cyan-300">{r.resolution_type}:</strong> {r.explanation}
                      </span>
                      <span className="text-[11px] text-slate-500">
                        {new Date(r.created_at).toLocaleString()}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Resolution Modal */}
      {resolvingItem && (
        <div className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4">
          <form
            onSubmit={handleResolveSubmit}
            className="echo-panel rounded-xl max-w-lg w-full p-6 space-y-4"
          >
            <div className="flex items-center gap-2 text-white font-semibold">
              <AlertTriangle className="w-5 h-5 text-amber-400" />
              Record Contradiction Resolution
            </div>
            <p className="text-xs text-slate-300">
              Original extracted conflicting values will remain preserved. Your resolution is logged to the audit trail.
            </p>
            <div className="space-y-3 text-xs">
              <div>
                <label className="block text-slate-400 mb-1">Resolution Status</label>
                <select
                  value={resolutionType}
                  onChange={(e) =>
                    setResolutionType(
                      e.target.value as 'RESOLVED' | 'EXPLAINED' | 'FALSE_POSITIVE' | 'REOPENED'
                    )
                  }
                  className="echo-input w-full rounded-lg px-3 py-2"
                >
                  <option value="EXPLAINED">EXPLAINED (e.g., expected processing delay)</option>
                  <option value="RESOLVED">RESOLVED (verified with supporting artifact)</option>
                  <option value="FALSE_POSITIVE">FALSE_POSITIVE (not an actual conflict)</option>
                  <option value="REOPENED">REOPENED (return to UNRESOLVED)</option>
                </select>
              </div>
              <div>
                <label className="block text-slate-400 mb-1">User Explanation *</label>
                <textarea
                  required
                  minLength={3}
                  rows={3}
                  value={explanation}
                  onChange={(e) => setExplanation(e.target.value)}
                  placeholder="Document why this discrepancy occurred or how it was verified..."
                  className="echo-input w-full rounded-lg px-3 py-2"
                />
              </div>
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setResolvingItem(null)}
                className="px-4 py-2 rounded-lg bg-slate-800 text-slate-200 text-xs"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="px-4 py-2 rounded-lg bg-cyan-500 text-[#07111e] text-xs font-semibold"
              >
                Save Resolution
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
