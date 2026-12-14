import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  Bell,
  Bot,
  Clock,
  FileSearch,
  FileText,
  FolderOpen,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  Network,
  Scale,
  Settings,
  Shield,
  X,
} from 'lucide-react';
import { NavLink, Outlet, useLocation, useNavigate, useParams } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { dashboardApi, incidentsApi } from '../services/api';
import type { DashboardSummary, Incident } from '../types/echo';

export const AppLayout: React.FC = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const params = useParams<{ incidentId?: string }>();

  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [activeIncidentId, setActiveIncidentId] = useState<string>(
    () => sessionStorage.getItem('echo_active_incident') || ''
  );
  const [mobileOpen, setMobileOpen] = useState(false);

  const refreshContext = async () => {
    try {
      const [incList, dash] = await Promise.all([incidentsApi.list(), dashboardApi.summary()]);
      setIncidents(incList);
      setSummary(dash);
      if (params.incidentId) {
        setActiveIncidentId(params.incidentId);
        sessionStorage.setItem('echo_active_incident', params.incidentId);
      } else if (!activeIncidentId && incList.length > 0) {
        setActiveIncidentId(incList[0].id);
        sessionStorage.setItem('echo_active_incident', incList[0].id);
      } else if (activeIncidentId && !incList.some((i) => i.id === activeIncidentId)) {
        const nextId = incList[0]?.id || '';
        setActiveIncidentId(nextId);
        sessionStorage.setItem('echo_active_incident', nextId);
      }
    } catch {
      // Handled by page-level loaders
    }
  };

  useEffect(() => {
    refreshContext();
  }, [location.pathname, params.incidentId]);

  const activeIncident = incidents.find((i) => i.id === activeIncidentId) || incidents[0];

  const workspacePath = (tab: string) => {
    if (activeIncident) {
      return `/incidents/${activeIncident.id}?tab=${tab}`;
    }
    return '/incidents';
  };

  const navItems = [
    { label: 'Dashboard', to: '/dashboard', icon: LayoutDashboard, exact: true },
    { label: 'My Incidents', to: '/incidents', icon: FolderOpen, exact: true },
    { label: 'Evidence Vault', to: workspacePath('evidence'), icon: Shield, tabKey: 'evidence' },
    { label: 'Evidence Graph', to: workspacePath('graph'), icon: Network, tabKey: 'graph' },
    { label: 'Incident Timeline', to: workspacePath('timeline'), icon: Clock, tabKey: 'timeline' },
    { label: 'Contradiction Centre', to: workspacePath('contradictions'), icon: Scale, tabKey: 'contradictions' },
    { label: 'Investigation Assistant', to: workspacePath('assistant'), icon: Bot, tabKey: 'assistant' },
    { label: 'Evidence Gap Intelligence', to: workspacePath('gaps'), icon: FileSearch, tabKey: 'gaps' },
    { label: 'Reports', to: workspacePath('reports'), icon: FileText, tabKey: 'reports' },
    { label: 'Audit History', to: '/audit', icon: History, exact: true },
    { label: 'Settings', to: '/settings', icon: Settings, exact: true },
  ];

  const alertCount = summary
    ? summary.suggested_relationships_pending + summary.integrity_warnings + summary.unresolved_evidence_gaps
    : 0;

  const isNavActive = (item: (typeof navItems)[number]) => {
    if (item.tabKey) {
      const searchParams = new URLSearchParams(location.search);
      return location.pathname.startsWith('/incidents/') && searchParams.get('tab') === item.tabKey;
    }
    return location.pathname === item.to;
  };

  return (
    <div className="min-h-screen flex bg-[#07111e] text-slate-100">
      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 bg-[#0a1628] border-r border-cyan-500/20 flex flex-col transition-transform duration-200 lg:static lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="h-16 px-5 flex items-center justify-between border-b border-cyan-500/15">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-lg bg-cyan-500/15 border border-cyan-400/40 flex items-center justify-center">
              <Shield className="w-5 h-5 text-cyan-400" />
            </div>
            <div>
              <div className="text-base font-bold tracking-wider text-white">ECHO</div>
              <div className="text-[10px] uppercase tracking-widest text-cyan-400/80">
                Evidence Continuity
              </div>
            </div>
          </div>
          <button
            className="lg:hidden text-slate-400 hover:text-white"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = isNavActive(item);
            return (
              <NavLink
                key={item.label}
                to={item.to}
                onClick={() => setMobileOpen(false)}
                className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                  active
                    ? 'bg-cyan-500/15 text-cyan-300 border border-cyan-400/30'
                    : 'text-slate-300 hover:bg-slate-800/60 hover:text-white border border-transparent'
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="p-4 border-t border-cyan-500/15 text-xs text-slate-400 space-y-1.5">
          <div className="flex items-center gap-1.5 text-emerald-400 font-medium">
            <span className="w-2 h-2 rounded-full bg-emerald-400" />
            Victim-Controlled Vault
          </div>
          <p className="leading-relaxed text-[11px] text-slate-400">
            Files are encrypted at rest with AES-256-GCM. No data is auto-shared externally.
          </p>
        </div>
      </aside>

      {/* Main content */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Nav */}
        <header className="h-16 bg-[#0a1628]/95 border-b border-cyan-500/20 px-4 lg:px-6 flex items-center justify-between gap-4 sticky top-0 z-30 backdrop-blur">
          <div className="flex items-center gap-3 min-w-0">
            <button
              className="lg:hidden p-2 rounded-lg text-slate-300 hover:bg-slate-800"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation"
            >
              <Menu className="w-5 h-5" />
            </button>

            <div className="flex items-center gap-2 text-sm min-w-0">
              <span className="text-slate-400 hidden sm:inline">Active Incident:</span>
              {incidents.length > 0 ? (
                <select
                  aria-label="Select active incident"
                  value={activeIncident?.id || ''}
                  onChange={(e) => {
                    const id = e.target.value;
                    setActiveIncidentId(id);
                    sessionStorage.setItem('echo_active_incident', id);
                    navigate(`/incidents/${id}?tab=overview`);
                  }}
                  className="echo-input rounded-lg px-3 py-1.5 text-sm max-w-[240px] sm:max-w-[320px] truncate"
                >
                  {incidents.map((inc) => (
                    <option key={inc.id} value={inc.id}>
                      {inc.title} ({inc.evidence_count} files)
                    </option>
                  ))}
                </select>
              ) : (
                <span className="text-slate-400 italic text-xs">No active incident selected</span>
              )}
            </div>
          </div>

          <div className="flex items-center gap-4">
            <button
              onClick={() =>
                navigate(activeIncident ? `/incidents/${activeIncident.id}?tab=gaps` : '/dashboard')
              }
              title="Pending items: suggested relationships, integrity warnings, and unresolved gaps"
              className="relative p-2 rounded-lg text-slate-300 hover:bg-slate-800 hover:text-cyan-300 transition-colors"
            >
              <Bell className="w-5 h-5" />
              {alertCount > 0 && (
                <span className="absolute -top-0.5 -right-0.5 min-w-[18px] h-[18px] px-1 rounded-full bg-amber-500 text-[#07111e] text-[10px] font-bold flex items-center justify-center">
                  {alertCount}
                </span>
              )}
            </button>

            {summary && summary.integrity_warnings > 0 && (
              <span className="hidden md:inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-rose-950/70 border border-rose-500/40 text-rose-300 text-xs">
                <AlertTriangle className="w-3.5 h-3.5" />
                {summary.integrity_warnings} Integrity Alert
              </span>
            )}

            <div className="hidden sm:flex flex-col text-right">
              <span className="text-xs font-medium text-white">{user?.full_name || 'User'}</span>
              <span className="text-[11px] text-slate-400">{user?.email}</span>
            </div>

            <button
              onClick={() => {
                logout();
                navigate('/auth');
              }}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800/80 hover:bg-slate-700 text-slate-200 text-xs font-medium border border-slate-600/50 transition-colors"
            >
              <LogOut className="w-3.5 h-3.5" />
              Logout
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 overflow-x-hidden">
          <Outlet />
        </main>
      </div>
    </div>
  );
};
