import React, { useEffect, useState } from 'react';
import { FolderPlus, RefreshCw, Sparkles, Trash2 } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { StatusBadge } from '../components/StatusBadge';
import { demoApi, incidentsApi } from '../services/api';
import type { Incident } from '../types/echo';

export const IncidentsPage: React.FC = () => {
  const navigate = useNavigate();
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [confirmDelete, setConfirmDelete] = useState<Incident | null>(null);
  const [busyDemo, setBusyDemo] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      setIncidents(await incidentsApi.list());
    } catch {
      setError('Failed to fetch incidents.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleDelete = async () => {
    if (!confirmDelete) return;
    try {
      await incidentsApi.remove(confirmDelete.id);
      setConfirmDelete(null);
      await load();
    } catch {
      setError('Could not delete incident.');
    }
  };

  const handleResetDemo = async () => {
    setBusyDemo(true);
    try {
      const inc = await demoApi.reset();
      sessionStorage.setItem('echo_active_incident', inc.id);
      navigate(`/incidents/${inc.id}?tab=overview`);
    } catch {
      setError('Failed to seed or reset demonstration incident.');
    } finally {
      setBusyDemo(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">My Incidents</h1>
          <p className="text-sm text-slate-400">
            Private, user-owned cybercrime incident workspaces. Access is strictly restricted to your account.
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <button
            onClick={handleResetDemo}
            disabled={busyDemo}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-300 border border-emerald-500/40 text-sm font-medium"
          >
            {incidents.some((i) => i.is_demo) ? <RefreshCw className="w-4 h-4" /> : <Sparkles className="w-4 h-4" />}
            {busyDemo
              ? 'Preparing Demo...'
              : incidents.some((i) => i.is_demo)
              ? 'Reset Demo Scenario'
              : 'Load Demo Scenario'}
          </button>
          <button
            onClick={() => navigate('/incidents/new')}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-[#07111e] text-sm font-semibold"
          >
            <FolderPlus className="w-4 h-4" />
            Create New Incident
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-rose-950/70 border border-rose-500/40 text-rose-200 text-sm">
          {error}
        </div>
      )}

      {loading ? (
        <div className="echo-panel rounded-xl p-8 text-center text-slate-400">Loading incidents...</div>
      ) : incidents.length === 0 ? (
        <div className="echo-panel rounded-xl p-10 text-center space-y-3">
          <p className="text-slate-300">You have not created any incidents yet.</p>
          <button
            onClick={() => navigate('/incidents/new')}
            className="px-4 py-2 rounded-lg bg-cyan-500 text-[#07111e] text-sm font-semibold"
          >
            Create Your First Incident
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {incidents.map((inc) => (
            <div key={inc.id} className="echo-panel rounded-xl p-5 flex flex-col justify-between gap-4">
              <div>
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <h2 className="text-lg font-semibold text-white">
                      {inc.title}
                      {inc.is_demo && (
                        <span className="ml-2 text-[10px] px-1.5 py-0.5 rounded bg-emerald-950 text-emerald-300 border border-emerald-500/40">
                          DEMO ONLY
                        </span>
                      )}
                    </h2>
                    <div className="text-xs text-cyan-400 mt-0.5">{inc.category}</div>
                  </div>
                  <StatusBadge status={inc.processing_status} />
                </div>

                <p className="text-sm text-slate-300 mt-3 line-clamp-3">{inc.description}</p>
              </div>

              <div className="flex items-center justify-between pt-3 border-t border-slate-800 text-xs text-slate-400">
                <div className="space-x-3">
                  <span>{inc.evidence_count} artifacts</span>
                  <span>•</span>
                  <span>{inc.processed_count} processed</span>
                  {inc.incident_date && (
                    <>
                      <span>•</span>
                      <span>Date: {inc.incident_date}</span>
                    </>
                  )}
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => setConfirmDelete(inc)}
                    className="p-1.5 rounded-md text-slate-400 hover:text-rose-400 hover:bg-rose-950/40"
                    title="Delete incident"
                    aria-label={`Delete ${inc.title}`}
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                  <button
                    onClick={() => {
                      sessionStorage.setItem('echo_active_incident', inc.id);
                      navigate(`/incidents/${inc.id}?tab=overview`);
                    }}
                    className="px-3 py-1.5 rounded-md bg-cyan-500/15 hover:bg-cyan-500/25 text-cyan-300 font-medium border border-cyan-400/30"
                  >
                    Open Workspace
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {confirmDelete && (
        <div className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4">
          <div className="echo-panel rounded-xl max-w-md w-full p-6 space-y-4">
            <h3 className="text-lg font-semibold text-white">Delete Incident?</h3>
            <p className="text-sm text-slate-300">
              Permanently delete <strong>{confirmDelete.title}</strong> and all encrypted evidence
              files, extracted entities, graph links, and reports? This cannot be undone.
            </p>
            <div className="flex justify-end gap-3">
              <button
                onClick={() => setConfirmDelete(null)}
                className="px-4 py-2 rounded-lg bg-slate-800 text-slate-200 text-sm"
              >
                Cancel
              </button>
              <button
                onClick={handleDelete}
                className="px-4 py-2 rounded-lg bg-rose-600 hover:bg-rose-500 text-white text-sm font-semibold"
              >
                Confirm Delete
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
