import React, { useEffect, useState } from 'react';
import { Download, FileCode, FileText, ShieldAlert } from 'lucide-react';
import { reportsApi } from '../../services/api';
import type { ReportExport } from '../../types/echo';
import { downloadBlobAsFile } from '../StatusBadge';

export const ReportsTab: React.FC<{ incidentId: string }> = ({ incidentId }) => {
  const [reports, setReports] = useState<ReportExport[]>([]);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState<'PDF' | 'JSON' | null>(null);
  const [error, setError] = useState('');

  const loadReports = async () => {
    setLoading(true);
    try {
      setReports(await reportsApi.list(incidentId));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadReports();
  }, [incidentId]);

  const handleGenerate = async (type: 'PDF' | 'JSON') => {
    setGenerating(type);
    setError('');
    try {
      const created = await reportsApi.generate(incidentId, type);
      await loadReports();
      const blob = await reportsApi.downloadBlob(created.id);
      downloadBlobAsFile(blob, created.filename);
    } catch {
      setError(`Failed to generate ${type} report.`);
    } finally {
      setGenerating(null);
    }
  };

  const handleDownload = async (r: ReportExport) => {
    try {
      const blob = await reportsApi.downloadBlob(r.id);
      downloadBlobAsFile(blob, r.filename);
    } catch {
      setError('Failed to download report file.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="echo-panel rounded-xl p-6 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h2 className="text-lg font-bold text-white">Incident Reconstruction Reports</h2>
            <p className="text-xs text-slate-400 mt-1">
              Reports are generated only on your explicit request and include full source provenance,
              SHA-256 records, timeline conflicts, and gap analysis.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <button
              onClick={() => handleGenerate('PDF')}
              disabled={generating !== null}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-[#07111e] text-xs font-semibold disabled:opacity-50"
            >
              <FileText className="w-4 h-4" />
              {generating === 'PDF' ? 'Generating PDF...' : 'Generate & Download PDF'}
            </button>
            <button
              onClick={() => handleGenerate('JSON')}
              disabled={generating !== null}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-emerald-500/20 hover:bg-emerald-500/30 text-emerald-300 border border-emerald-500/40 text-xs font-semibold disabled:opacity-50"
            >
              <FileCode className="w-4 h-4" />
              {generating === 'JSON' ? 'Generating JSON...' : 'Generate & Download JSON'}
            </button>
          </div>
        </div>

        <div className="p-3 rounded-lg bg-amber-950/35 border border-amber-500/35 text-xs text-amber-200 flex items-start gap-2">
          <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
          <div>
            <strong>Technical &amp; Legal Notice:</strong> Generated reports are organizational and
            forensic-aid summaries only. ECHO does not certify legal admissibility in court and
            never sends reports to authorities automatically.
          </div>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-rose-950/70 border border-rose-500/40 text-rose-200 text-xs">
          {error}
        </div>
      )}

      <div className="echo-panel rounded-xl p-5">
        <h3 className="text-sm font-semibold text-white mb-4">
          Exported Report History ({reports.length})
        </h3>
        {loading ? (
          <p className="text-sm text-slate-400">Loading exported reports...</p>
        ) : reports.length === 0 ? (
          <p className="text-sm text-slate-400">No reports generated for this incident yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="uppercase text-slate-400 border-b border-slate-700/60">
                <tr>
                  <th className="py-2 pr-4">Filename</th>
                  <th className="py-2 pr-4">Type</th>
                  <th className="py-2 pr-4">SHA-256 Digest</th>
                  <th className="py-2 pr-4">Generated At</th>
                  <th className="py-2 text-right">Download</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {reports.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-800/30">
                    <td className="py-2.5 pr-4 font-medium text-white">{r.filename}</td>
                    <td className="py-2.5 pr-4 text-cyan-300 font-semibold">{r.report_type}</td>
                    <td className="py-2.5 pr-4 font-mono text-slate-300">
                      {r.sha256_hash.slice(0, 20)}...
                    </td>
                    <td className="py-2.5 pr-4 text-slate-400">
                      {new Date(r.generated_at).toLocaleString()}
                    </td>
                    <td className="py-2.5 text-right">
                      <button
                        onClick={() => handleDownload(r)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-cyan-300"
                      >
                        <Download className="w-3.5 h-3.5" />
                        Download
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
