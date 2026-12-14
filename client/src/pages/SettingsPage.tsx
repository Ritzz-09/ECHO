import React, { useEffect, useState } from 'react';
import { Lock, Server, ShieldCheck } from 'lucide-react';
import { apiClient } from '../services/api';
import { useAuth } from '../context/AuthContext';

export const SettingsPage: React.FC = () => {
  const { user } = useAuth();
  const [health, setHealth] = useState<{
    status: string;
    database: string;
    llm_configured: boolean;
  } | null>(null);

  useEffect(() => {
    apiClient
      .get('/health')
      .then((r) => setHealth(r.data))
      .catch(() => setHealth(null));
  }, []);

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Security &amp; Platform Settings</h1>
        <p className="text-sm text-slate-400">
          Review your account security posture, encryption guarantees, and optional AI configuration.
        </p>
      </div>

      <div className="echo-panel rounded-xl p-6 space-y-4">
        <div className="flex items-center gap-2 text-white font-semibold">
          <ShieldCheck className="w-5 h-5 text-cyan-400" />
          Account &amp; Ownership Control
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
          <div className="echo-panel-subtle rounded-lg p-3">
            <div className="text-xs text-slate-400">Account Name</div>
            <div className="text-white font-medium mt-0.5">{user?.full_name}</div>
          </div>
          <div className="echo-panel-subtle rounded-lg p-3">
            <div className="text-xs text-slate-400">Email</div>
            <div className="text-white font-medium mt-0.5">{user?.email}</div>
          </div>
        </div>
      </div>

      <div className="echo-panel rounded-xl p-6 space-y-3">
        <div className="flex items-center gap-2 text-white font-semibold">
          <Lock className="w-5 h-5 text-emerald-400" />
          Privacy &amp; Forensic Safeguards
        </div>
        <ul className="text-sm text-slate-300 space-y-2 list-disc list-inside">
          <li>Uploaded originals are encrypted at rest with AES-256-GCM outside public directories.</li>
          <li>SHA-256 fingerprints are computed on exact original bytes before encryption.</li>
          <li>Extracted suspicious URLs are never automatically visited, fetched, or executed.</li>
          <li>Evidence and reports are never automatically transmitted to third parties or authorities.</li>
        </ul>
      </div>

      <div className="echo-panel rounded-xl p-6 space-y-3">
        <div className="flex items-center gap-2 text-white font-semibold">
          <Server className="w-5 h-5 text-cyan-400" />
          Backend Health &amp; Optional LLM Status
        </div>
        {health ? (
          <div className="text-sm text-slate-300 space-y-1">
            <div>Backend Status: <span className="text-emerald-400 font-medium">{health.status}</span></div>
            <div>Database: <span className="text-cyan-300 font-medium">{health.database}</span></div>
            <div>
              External LLM Integration:{' '}
              <span className="font-medium text-amber-300">
                {health.llm_configured
                  ? 'Configured via environment variable'
                  : 'Not configured (running deterministic rule-based summaries)'}
              </span>
            </div>
          </div>
        ) : (
          <p className="text-sm text-slate-400">Checking backend health...</p>
        )}
      </div>
    </div>
  );
};
