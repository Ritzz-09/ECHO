import React, { useEffect, useState } from 'react';
import {
  AlertOctagon,
  CheckCircle2,
  Database,
  FileWarning,
  FolderPlus,
  GitBranch,
  Layers,
  Sparkles,
} from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { StatusBadge } from '../components/StatusBadge';
import { dashboardApi, demoApi } from '../services/api';
import type { DashboardSummary } from '../types/echo';

const CHART_COLORS = ['#22d3ee', '#10b981', '#f59e0b', '#a855f7', '#f43f5e', '#38bdf8'];

export const DashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const [data, setData] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [actionError, setActionError] = useState('');
  const [seeding, setSeeding] = useState(false);

  const loadDashboard = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await dashboardApi.summary();
      setData(res);
    } catch {
      setError('Failed to load dashboard telemetry from backend.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  const handleLoadDemo = async () => {
    setSeeding(true);
    setActionError('');
    try {
      const inc = await demoApi.load();
      sessionStorage.setItem('echo_active_incident', inc.id);
      navigate(`/incidents/${inc.id}?tab=overview`);
    } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setActionError(detail || 'Failed to load synthetic demonstration incident.');
    } finally {
      setSeeding(false);
    }
  };

  if (loading) {
    return (
      <div className="echo-panel rounded-xl p-10 text-center text-slate-300">
        Loading real-time dashboard metrics...
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="echo-panel rounded-xl p-6 text-rose-300">
        {error || 'Dashboard unavailable.'}
      </div>
    );
  }

  const statCards = [
    { label: 'Total Incidents', value: data.total_incidents, icon: Layers, accent: 'text-cyan-400' },
    { label: 'Total Evidence Files', value: data.total_evidence_files, icon: Database, accent: 'text-sky-400' },
    { label: 'Processed Evidence', value: data.processed_evidence, icon: CheckCircle2, accent: 'text-emerald-400' },
    { label: 'Relationships Awaiting Review', value: data.suggested_relationships_pending, icon: GitBranch, accent: 'text-amber-400' },
    {
      label: 'Unresolved Contradictions',
      value: data.unresolved_contradictions ?? 0,
      icon: AlertOctagon,
      accent: 'text-rose-400',
    },
    { label: 'Unresolved Evidence Gaps', value: data.unresolved_evidence_gaps, icon: FileWarning, accent: 'text-orange-400' },
  ];

  return (
    <div className="space-y-6">
      {/* Header & primary actions */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Forensic Reconstruction Dashboard</h1>
          <p className="text-sm text-slate-400">
            Live metrics computed directly from your encrypted PostgreSQL/SQLAlchemy evidence records.
          </p>
        </div>

        <div className="flex flex-wrap gap-3">
          <button
            onClick={handleLoadDemo}
            disabled={seeding}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-300 border border-emerald-500/40 text-sm font-medium transition-colors disabled:opacity-50"
          >
            <Sparkles className="w-4 h-4" />
            {seeding ? 'Seeding 6 Demo Artifacts...' : 'Load Demo Scenario'}
          </button>
          <button
            onClick={() => navigate('/incidents/new')}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-[#07111e] text-sm font-semibold transition-colors"
          >
            <FolderPlus className="w-4 h-4" />
            Create New Incident
          </button>
        </div>
      </div>

      {actionError && (
        <div className="p-4 rounded-xl bg-rose-950/70 border border-rose-500/40 text-rose-200 text-sm flex items-center justify-between gap-4">
          <span>{actionError}</span>
          <button
            type="button"
            onClick={() => setActionError('')}
            className="text-xs px-2.5 py-1 rounded bg-rose-500/20 hover:bg-rose-500/30 text-rose-100"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* 6 Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
        {statCards.map((c) => {
          const Icon = c.icon;
          return (
            <div key={c.label} className="echo-panel rounded-xl p-5 flex items-center justify-between">
              <div>
                <div className="text-xs uppercase tracking-wider text-slate-400">{c.label}</div>
                <div className="text-3xl font-bold text-white mt-1">{c.value}</div>
              </div>
              <div className="w-11 h-11 rounded-xl bg-slate-800/70 border border-slate-700/60 flex items-center justify-center">
                <Icon className={`w-5 h-5 ${c.accent}`} />
              </div>
            </div>
          );
        })}
      </div>

      {/* Visualizations */}
      {data.total_incidents > 0 ? (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="echo-panel rounded-xl p-5">
            <h2 className="text-sm font-semibold text-white mb-4">Evidence Category Distribution</h2>
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={data.category_distribution}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    outerRadius={75}
                    label
                  >
                    {data.category_distribution.map((_, idx) => (
                      <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="echo-panel rounded-xl p-5">
            <h2 className="text-sm font-semibold text-white mb-4">Incident &amp; Evidence Activity</h2>
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.activity_timeline}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e3a5f" />
                  <XAxis dataKey="date" stroke="#94a3b8" fontSize={11} />
                  <YAxis stroke="#94a3b8" fontSize={11} allowDecimals={false} />
                  <Tooltip />
                  <Bar dataKey="incidents" name="Incidents" fill="#22d3ee" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="evidence" name="Evidence Files" fill="#10b981" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="echo-panel rounded-xl p-5">
            <h2 className="text-sm font-semibold text-white mb-4">Evidence Processing Status</h2>
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.processing_status_distribution}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e3a5f" />
                  <XAxis dataKey="name" stroke="#94a3b8" fontSize={11} />
                  <YAxis stroke="#94a3b8" fontSize={11} allowDecimals={false} />
                  <Tooltip />
                  <Bar dataKey="value" name="Files" fill="#38bdf8" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="echo-panel rounded-xl p-5">
            <h2 className="text-sm font-semibold text-white mb-4">Relationship Review Status</h2>
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.relationship_status_distribution}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e3a5f" />
                  <XAxis dataKey="name" stroke="#94a3b8" fontSize={11} />
                  <YAxis stroke="#94a3b8" fontSize={11} allowDecimals={false} />
                  <Tooltip />
                  <Bar dataKey="value" name="Relationships" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      ) : (
        <div className="echo-panel rounded-xl p-8 text-center space-y-3">
          <h2 className="text-lg font-semibold text-white">No incidents recorded yet</h2>
          <p className="text-sm text-slate-400 max-w-xl mx-auto">
            Create a new incident to start preserving digital evidence, or click{' '}
            <strong className="text-emerald-300">Load Demo Scenario</strong> to inspect the
            6-artifact Online Banking Impersonation Fraud walkthrough.
          </p>
        </div>
      )}

      {/* Recent Incidents */}
      <div className="echo-panel rounded-xl p-5">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-base font-semibold text-white">Recent Incidents</h2>
          <button
            onClick={() => navigate('/incidents')}
            className="text-xs text-cyan-400 hover:text-cyan-300"
          >
            View all incidents →
          </button>
        </div>

        {data.recent_incidents.length === 0 ? (
          <p className="text-sm text-slate-400">No incidents available.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="text-xs uppercase text-slate-400 border-b border-slate-700/60">
                <tr>
                  <th className="py-2.5 pr-4">Incident Name</th>
                  <th className="py-2.5 pr-4">Category</th>
                  <th className="py-2.5 pr-4">Created</th>
                  <th className="py-2.5 pr-4">Evidence</th>
                  <th className="py-2.5 pr-4">Status</th>
                  <th className="py-2.5 pr-4">Last Updated</th>
                  <th className="py-2.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {data.recent_incidents.map((inc) => (
                  <tr key={inc.id} className="hover:bg-slate-800/30">
                    <td className="py-3 pr-4 font-medium text-white">
                      {inc.title}
                      {inc.is_demo && (
                        <span className="ml-2 text-[10px] px-1.5 py-0.5 rounded bg-emerald-950 text-emerald-300 border border-emerald-500/40">
                          DEMO ONLY
                        </span>
                      )}
                    </td>
                    <td className="py-3 pr-4 text-slate-300">{inc.category}</td>
                    <td className="py-3 pr-4 text-slate-400 text-xs">
                      {new Date(inc.created_at).toLocaleDateString()}
                    </td>
                    <td className="py-3 pr-4 text-slate-200">{inc.evidence_count}</td>
                    <td className="py-3 pr-4">
                      <StatusBadge status={inc.processing_status} />
                    </td>
                    <td className="py-3 pr-4 text-slate-400 text-xs">
                      {new Date(inc.updated_at).toLocaleString()}
                    </td>
                    <td className="py-3 text-right">
                      <button
                        onClick={() => navigate(`/incidents/${inc.id}?tab=overview`)}
                        className="px-3 py-1 rounded-md bg-cyan-500/15 hover:bg-cyan-500/25 text-cyan-300 text-xs font-medium border border-cyan-400/30"
                      >
                        Open Workspace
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
