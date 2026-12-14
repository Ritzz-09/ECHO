import React, { useState } from 'react';
import { Lock, Mail, Shield, Sparkles, UserCheck } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { demoApi } from '../services/api';

export const AuthPage: React.FC = () => {
  const { login, register, demoLogin, authNotice, clearAuthNotice } = useAuth();
  const navigate = useNavigate();

  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [demoLoading, setDemoLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    clearAuthNotice?.();
    setSubmitting(true);
    try {
      if (mode === 'login') {
        await login(email, password);
      } else {
        await register(email, password, fullName);
      }
      navigate('/dashboard');
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        'Authentication failed. Please check your credentials.';
      setError(msg);
    } finally {
      setSubmitting(false);
    }
  };

  const handleJuryDemo = async () => {
    if (!demoLogin) return;
    setError('');
    clearAuthNotice?.();
    setDemoLoading(true);
    try {
      await demoLogin();
      const inc = await demoApi.load();
      sessionStorage.setItem('echo_active_incident', inc.id);
      navigate(`/incidents/${inc.id}?tab=overview`);
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        'Failed to launch isolated jury demo session.';
      setError(msg);
    } finally {
      setDemoLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#07111e] flex items-center justify-center p-4">
      <div className="w-full max-w-4xl grid md:grid-cols-2 gap-6 items-stretch">
        {/* Left Identity Panel */}
        <div className="echo-panel rounded-2xl p-8 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-3 mb-6">
              <div className="w-11 h-11 rounded-xl bg-cyan-500/15 border border-cyan-400/40 flex items-center justify-center">
                <Shield className="w-6 h-6 text-cyan-400" />
              </div>
              <div>
                <h1 className="text-xl font-bold text-white tracking-wide">ECHO</h1>
                <p className="text-xs text-cyan-400 uppercase tracking-wider">
                  Evidence Continuity Platform
                </p>
              </div>
            </div>

            <h2 className="text-2xl font-semibold text-white leading-snug mb-3">
              From fragmented digital evidence to one connected incident history.
            </h2>
            <p className="text-sm text-slate-300 leading-relaxed mb-6">
              Organize screenshots, emails, payment receipts, and call logs in a victim-controlled
              encrypted vault with SHA-256 integrity verification, explainable relationship mapping,
              and evidence-gap intelligence.
            </p>
          </div>

          <div className="space-y-2.5 text-xs text-slate-300 border-t border-cyan-500/15 pt-5">
            <div className="flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-emerald-400" />
              Originals preserved with AES-256-GCM encryption &amp; SHA-256 fingerprints
            </div>
            <div className="flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-cyan-400" />
              Every extracted entity and link traces back to its source file
            </div>
            <div className="flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-amber-400" />
              AI suggestions require your explicit approval and never auto-share
            </div>
          </div>
        </div>

        {/* Right Form Panel */}
        <div className="echo-panel rounded-2xl p-8 flex flex-col justify-center">
          <div className="flex gap-2 mb-6 bg-[#07111e] p-1 rounded-xl border border-slate-700/60">
            <button
              type="button"
              onClick={() => {
                setMode('login');
                setError('');
              }}
              className={`flex-1 py-2 rounded-lg text-sm font-medium transition-colors ${
                mode === 'login'
                  ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-400/40'
                  : 'text-slate-400 hover:text-white'
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setMode('register');
                setError('');
              }}
              className={`flex-1 py-2 rounded-lg text-sm font-medium transition-colors ${
                mode === 'register'
                  ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-400/40'
                  : 'text-slate-400 hover:text-white'
              }`}
            >
              Create Account
            </button>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === 'register' && (
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">
                  Full Name
                </label>
                <div className="relative">
                  <UserCheck className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                  <input
                    type="text"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Your name or alias"
                    className="echo-input w-full rounded-lg pl-9 pr-3 py-2 text-sm"
                  />
                </div>
              </div>
            )}

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                Email Address
              </label>
              <div className="relative">
                <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="echo-input w-full rounded-lg pl-9 pr-3 py-2 text-sm"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                Password
              </label>
              <div className="relative">
                <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                <input
                  type="password"
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Minimum 8 chars, letter + number"
                  className="echo-input w-full rounded-lg pl-9 pr-3 py-2 text-sm"
                />
              </div>
              {mode === 'register' && (
                <p className="mt-1 text-[11px] text-slate-400">
                  Must be at least 8 characters and include both letters and numbers.
                </p>
              )}
            </div>

            {(error || authNotice) && (
              <div className="p-3 rounded-lg bg-rose-950/70 border border-rose-500/40 text-rose-200 text-xs">
                {error || authNotice}
              </div>
            )}

            <button
              type="submit"
              disabled={submitting || demoLoading}
              className="w-full py-2.5 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-[#07111e] font-semibold text-sm transition-colors disabled:opacity-50"
            >
              {submitting
                ? 'Authenticating...'
                : mode === 'login'
                ? 'Sign In to ECHO'
                : 'Create Private Vault Account'}
            </button>
          </form>

          <div className="mt-5 pt-5 border-t border-slate-700/60">
            <button
              type="button"
              onClick={handleJuryDemo}
              disabled={submitting || demoLoading}
              className="w-full py-2.5 px-4 rounded-lg bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-300 border border-emerald-500/40 font-medium text-sm transition-colors flex items-center justify-center gap-2 disabled:opacity-50"
            >
              <Sparkles className="w-4 h-4" />
              {demoLoading
                ? 'Launching Jury Sandbox & Seeding 6 Artifacts...'
                : '1-Click Jury Demo (Isolated Sandbox)'}
            </button>
            <p className="mt-2 text-[11px] text-slate-400 text-center">
              Creates a private, per-session synthetic demo account pre-loaded with 6 fraud artifacts.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};
