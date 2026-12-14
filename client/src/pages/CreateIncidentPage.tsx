import React, { useState } from 'react';
import { ArrowLeft, FolderPlus } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { incidentsApi } from '../services/api';

const CATEGORIES = [
  'Online financial fraud',
  'Phishing',
  'Identity impersonation',
  'Cyberstalking',
  'Online harassment',
  'Account compromise',
  'Other',
];

export const CreateIncidentPage: React.FC = () => {
  const navigate = useNavigate();
  const [title, setTitle] = useState('');
  const [category, setCategory] = useState(CATEGORIES[0]);
  const [description, setDescription] = useState('');
  const [incidentDate, setIncidentDate] = useState('');
  const [notes, setNotes] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const created = await incidentsApi.create({
        title,
        category,
        description,
        incident_date: incidentDate || undefined,
        notes: notes || undefined,
      });
      sessionStorage.setItem('echo_active_incident', created.id);
      navigate(`/incidents/${created.id}?tab=evidence`);
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        'Could not create incident.';
      setError(msg);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-2xl mx-auto space-y-6">
      <button
        onClick={() => navigate(-1)}
        className="inline-flex items-center gap-1.5 text-sm text-slate-400 hover:text-cyan-300"
      >
        <ArrowLeft className="w-4 h-4" />
        Back
      </button>

      <div className="echo-panel rounded-xl p-6 space-y-5">
        <div>
          <h1 className="text-xl font-bold text-white">Create New Incident Workspace</h1>
          <p className="text-sm text-slate-400 mt-1">
            Each incident receives a unique ID and isolated encrypted evidence vault.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Incident Title *</label>
            <input
              type="text"
              required
              minLength={3}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Online Banking Impersonation Fraud"
              className="echo-input w-full rounded-lg px-3 py-2 text-sm"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">Category *</label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="echo-input w-full rounded-lg px-3 py-2 text-sm"
              >
                {CATEGORIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">
                Incident Date or Approximate Date
              </label>
              <input
                type="text"
                value={incidentDate}
                onChange={(e) => setIncidentDate(e.target.value)}
                placeholder="e.g., 2026-11-18 or Mid-November 2026"
                className="echo-input w-full rounded-lg px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">
              Incident Description *
            </label>
            <textarea
              required
              minLength={5}
              rows={4}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Describe what happened in your own words (kept separate from extracted evidence)..."
              className="echo-input w-full rounded-lg px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">
              Optional Notes
            </label>
            <textarea
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Additional context, bank helpline ticket numbers, or reminders..."
              className="echo-input w-full rounded-lg px-3 py-2 text-sm"
            />
          </div>

          {error && (
            <div className="p-3 rounded-lg bg-rose-950/70 border border-rose-500/40 text-rose-200 text-xs">
              {error}
            </div>
          )}

          <div className="flex justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={() => navigate('/incidents')}
              className="px-4 py-2 rounded-lg bg-slate-800 text-slate-200 text-sm"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-2 px-5 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-[#07111e] text-sm font-semibold disabled:opacity-50"
            >
              <FolderPlus className="w-4 h-4" />
              {submitting ? 'Creating...' : 'Create Incident & Upload Evidence'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
