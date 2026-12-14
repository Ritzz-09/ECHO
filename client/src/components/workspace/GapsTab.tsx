import React, { useEffect, useState } from 'react';
import { FileSearch, RefreshCw } from 'lucide-react';
import { gapsApi } from '../../services/api';
import type { GapAnalysisSummary, GapStatus } from '../../types/echo';
import { StatusBadge } from '../StatusBadge';

export const GapsTab: React.FC<{
  incidentId: string;
  onChanged: () => void;
}> = ({ incidentId, onChanged }) => {
  const [summary, setSummary] = useState<GapAnalysisSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [analyzing, setAnalyzing] = useState(false);

  const loadGaps = async () => {
    setLoading(true);
    try {
      setSummary(await gapsApi.get(incidentId));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadGaps();
  }, [incidentId]);

  const handleReanalyze = async () => {
    setAnalyzing(true);
    try {
      const res = await gapsApi.analyze(incidentId);
      setSummary(res);
      onChanged();
    } finally {
      setAnalyzing(false);
    }
  };

  const handleToggleNotApplicable = async (gapId: string, currentStatus: GapStatus) => {
    const nextStatus: GapStatus =
      currentStatus === 'NOT_APPLICABLE' ? 'NEEDS_REVIEW' : 'NOT_APPLICABLE';
    await gapsApi.updateStatus(incidentId, gapId, nextStatus);
    const updated = await gapsApi.analyze(incidentId);
    setSummary(updated);
    onChanged();
  };

  if (loading || !summary) {
    return (
      <div className="echo-panel rounded-xl p-8 text-center text-slate-400">
        Evaluating Evidence Gap Intelligence...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Completeness Header */}
      <div className="echo-panel rounded-xl p-6 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <FileSearch className="w-5 h-5 text-cyan-400" />
              <h2 className="text-lg font-bold text-white">Evidence Gap Intelligence</h2>
            </div>
            <p className="text-xs text-slate-400 mt-1">
              Profile: <span className="text-cyan-300 font-medium">{summary.profile_name}</span> •
              Missing evidence does not imply an event did not occur.
            </p>
          </div>
          <button
            onClick={handleReanalyze}
            disabled={analyzing}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-cyan-500/20 hover:bg-cyan-500/30 text-cyan-300 border border-cyan-400/40 text-xs font-semibold"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${analyzing ? 'animate-spin' : ''}`} />
            {analyzing ? 'Analyzing...' : 'Re-Run Gap Analysis'}
          </button>
        </div>

        <div className="space-y-2">
          <div className="flex items-center justify-between text-sm">
            <span className="text-slate-300 font-medium">Applicable Evidence Completeness</span>
            <span className="text-cyan-300 font-bold">{summary.completeness_score}%</span>
          </div>
          <div className="w-full h-3 rounded-full bg-slate-800 overflow-hidden">
            <div
              className="h-full bg-gradient-to-r from-cyan-500 to-emerald-400 transition-all"
              style={{ width: `${summary.completeness_score}%` }}
            />
          </div>
          <p className="text-[11px] text-slate-400 font-mono">{summary.completeness_formula}</p>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2 pt-2">
          {Object.entries(summary.counts).map(([k, v]) => (
            <div key={k} className="echo-panel-subtle rounded-lg p-2.5 text-center">
              <div className="text-lg font-bold text-white">{v}</div>
              <div className="text-[10px] text-slate-400">{k}</div>
            </div>
          ))}
        </div>
      </div>

      {/* Requirement Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {summary.gaps.map((g) => (
          <div key={g.id} className="echo-panel rounded-xl p-5 flex flex-col justify-between gap-3">
            <div className="space-y-2">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <span className="text-[11px] uppercase tracking-wider text-cyan-400">
                    {g.category}
                  </span>
                  <h3 className="text-sm font-semibold text-white">{g.title}</h3>
                </div>
                <StatusBadge status={g.status} />
              </div>
              <p className="text-xs text-slate-300">{g.rationale || g.description}</p>
              <div className="p-2.5 rounded-lg bg-[#07111e] border border-slate-800 text-xs text-slate-300">
                <strong className="text-cyan-300">Suggested Next Step:</strong> {g.recommendation}
              </div>
            </div>

            <div className="flex items-center justify-between pt-2 border-t border-slate-800 text-[11px] text-slate-400">
              <span>Supporting files: {g.supporting_evidence_ids.length}</span>
              <button
                onClick={() => handleToggleNotApplicable(g.id, g.status)}
                className="text-slate-300 hover:text-cyan-300 underline"
              >
                {g.status === 'NOT_APPLICABLE' ? 'Restore Requirement' : 'Mark Not Applicable'}
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
