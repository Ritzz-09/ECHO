import React, { useEffect, useState } from 'react';
import { History } from 'lucide-react';
import { auditApi } from '../../services/api';
import type { AuditLog } from '../../types/echo';

export const AuditTab: React.FC<{ incidentId: string }> = ({ incidentId }) => {
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    auditApi
      .forIncident(incidentId)
      .then(setLogs)
      .finally(() => setLoading(false));
  }, [incidentId]);

  return (
    <div className="echo-panel rounded-xl p-5 space-y-4">
      <div>
        <h2 className="text-base font-semibold text-white flex items-center gap-2">
          <History className="w-4 h-4 text-cyan-400" />
          Incident Audit Trail ({logs.length})
        </h2>
        <p className="text-xs text-slate-400 mt-1">
          Hash-linked application event sequence recording uploads, processing, integrity checks, relationship reviews, and exports.
        </p>
      </div>

      {loading ? (
        <p className="text-sm text-slate-400">Loading audit logs...</p>
      ) : logs.length === 0 ? (
        <p className="text-sm text-slate-400">No audit records yet.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="uppercase text-slate-400 border-b border-slate-700/60">
              <tr>
                <th className="py-2 pr-3">Time</th>
                <th className="py-2 pr-3">Action</th>
                <th className="py-2 pr-3">Resource</th>
                <th className="py-2 pr-3">Previous Hash</th>
                <th className="py-2">Record Hash</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {logs.map((l) => (
                <tr key={l.id} className="hover:bg-slate-800/30">
                  <td className="py-2.5 pr-3 text-slate-300 whitespace-nowrap">
                    {new Date(l.timestamp).toLocaleString()}
                  </td>
                  <td className="py-2.5 pr-3 font-semibold text-cyan-300">{l.action}</td>
                  <td className="py-2.5 pr-3 text-slate-300">
                    {l.resource_type} ({l.resource_id.slice(0, 8)})
                  </td>
                  <td className="py-2.5 pr-3 font-mono text-slate-400">
                    {l.previous_record_hash.slice(0, 14)}...
                  </td>
                  <td className="py-2.5 font-mono text-emerald-300">
                    {l.record_hash.slice(0, 14)}...
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
