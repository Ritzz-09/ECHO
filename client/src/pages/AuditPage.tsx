import React, { useEffect, useState } from 'react';
import { History } from 'lucide-react';
import { auditApi } from '../services/api';
import type { AuditLog } from '../types/echo';

export const AuditPage: React.FC = () => {
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    auditApi
      .mine()
      .then(setLogs)
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-white flex items-center gap-2">
          <History className="w-6 h-6 text-cyan-400" />
          Global Audit History
        </h1>
        <p className="text-sm text-slate-400 mt-1">
          Append-only hash-linked application audit sequence across your account. (This is an application-level SHA-256 record chain, not a blockchain.)
        </p>
      </div>

      <div className="echo-panel rounded-xl p-5 overflow-x-auto">
        {loading ? (
          <p className="text-sm text-slate-400">Loading audit history...</p>
        ) : logs.length === 0 ? (
          <p className="text-sm text-slate-400">No audit records found.</p>
        ) : (
          <table className="w-full text-xs text-left">
            <thead className="uppercase text-slate-400 border-b border-slate-700/60">
              <tr>
                <th className="py-2 pr-4">Timestamp</th>
                <th className="py-2 pr-4">Action</th>
                <th className="py-2 pr-4">Resource</th>
                <th className="py-2 pr-4">Previous Hash</th>
                <th className="py-2">Record Hash</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {logs.map((l) => (
                <tr key={l.id} className="hover:bg-slate-800/30">
                  <td className="py-2.5 pr-4 text-slate-300 whitespace-nowrap">
                    {new Date(l.timestamp).toLocaleString()}
                  </td>
                  <td className="py-2.5 pr-4 font-semibold text-cyan-300">{l.action}</td>
                  <td className="py-2.5 pr-4 text-slate-300">
                    {l.resource_type} ({l.resource_id.slice(0, 8)})
                  </td>
                  <td className="py-2.5 pr-4 font-mono text-slate-400">
                    {l.previous_record_hash.slice(0, 16)}...
                  </td>
                  <td className="py-2.5 font-mono text-emerald-300">
                    {l.record_hash.slice(0, 16)}...
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
};
