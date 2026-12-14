import React, { useEffect, useState } from 'react';
import { Bot, Edit3, Save, Sparkles } from 'lucide-react';
import { incidentsApi, summaryApi } from '../../services/api';
import type { Incident, IncidentSummary } from '../../types/echo';

const CATEGORIES = [
  'Online financial fraud',
  'Phishing',
  'Identity impersonation',
  'Cyberstalking',
  'Online harassment',
  'Account compromise',
  'Other',
];

export const OverviewTab: React.FC<{
  incident: Incident;
  onUpdated: (inc: Incident) => void;
}> = ({ incident, onUpdated }) => {
  const [editing, setEditing] = useState(false);
  const [title, setTitle] = useState(incident.title);
  const [category, setCategory] = useState(incident.category);
  const [description, setDescription] = useState(incident.description);
  const [incidentDate, setIncidentDate] = useState(incident.incident_date || '');
  const [notes, setNotes] = useState(incident.notes || '');
  const [saving, setSaving] = useState(false);
  const [saveMsg, setSaveMsg] = useState('');

  const [summary, setSummary] = useState<IncidentSummary | null>(null);
  const [loadingSummary, setLoadingSummary] = useState(true);

  useEffect(() => {
    setTitle(incident.title);
    setCategory(incident.category);
    setDescription(incident.description);
    setIncidentDate(incident.incident_date || '');
    setNotes(incident.notes || '');
    setLoadingSummary(true);
    summaryApi
      .get(incident.id)
      .then(setSummary)
      .finally(() => setLoadingSummary(false));
  }, [incident.id, incident.updated_at]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSaveMsg('');
    try {
      const updated = await incidentsApi.update(incident.id, {
        title,
        category,
        description,
        incident_date: incidentDate,
        notes,
      });
      onUpdated(updated);
      setEditing(false);
      setSaveMsg('Incident details updated.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Incident Details / Edit */}
      <div className="echo-panel rounded-xl p-6">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-base font-semibold text-white">Incident Record &amp; User Context</h2>
          <button
            onClick={() => setEditing((v) => !v)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs border border-slate-600/50"
          >
            <Edit3 className="w-3.5 h-3.5" />
            {editing ? 'Cancel Edit' : 'Edit Incident'}
          </button>
        </div>

        {saveMsg && (
          <div className="mb-4 p-2.5 rounded-lg bg-emerald-950/60 border border-emerald-500/40 text-emerald-200 text-xs">
            {saveMsg}
          </div>
        )}

        {editing ? (
          <form onSubmit={handleSave} className="space-y-4">
            <div className="grid sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs text-slate-400 mb-1">Title</label>
                <input
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  required
                  className="echo-input w-full rounded-lg px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs text-slate-400 mb-1">Category</label>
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
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Reported Incident Date</label>
              <input
                value={incidentDate}
                onChange={(e) => setIncidentDate(e.target.value)}
                className="echo-input w-full rounded-lg px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Description</label>
              <textarea
                rows={3}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                required
                className="echo-input w-full rounded-lg px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Notes</label>
              <textarea
                rows={2}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                className="echo-input w-full rounded-lg px-3 py-2 text-sm"
              />
            </div>
            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-cyan-500 text-[#07111e] text-xs font-semibold"
            >
              <Save className="w-3.5 h-3.5" />
              {saving ? 'Saving...' : 'Save Changes'}
            </button>
          </form>
        ) : (
          <div className="space-y-3 text-sm">
            <div className="grid sm:grid-cols-3 gap-3 text-xs">
              <div className="echo-panel-subtle rounded-lg p-3">
                <div className="text-slate-400">Incident ID</div>
                <div className="font-mono text-cyan-300 mt-0.5 break-all">{incident.id}</div>
              </div>
              <div className="echo-panel-subtle rounded-lg p-3">
                <div className="text-slate-400">Reported Date</div>
                <div className="text-white font-medium mt-0.5">
                  {incident.incident_date || 'Not specified'}
                </div>
              </div>
              <div className="echo-panel-subtle rounded-lg p-3">
                <div className="text-slate-400">Preserved Artifacts</div>
                <div className="text-white font-medium mt-0.5">
                  {incident.evidence_count} uploaded ({incident.processed_count} processed)
                </div>
              </div>
            </div>
            <div>
              <div className="text-xs text-slate-400 mb-1">User-Provided Description</div>
              <p className="text-slate-200 leading-relaxed">{incident.description}</p>
            </div>
            {incident.notes && (
              <div>
                <div className="text-xs text-slate-400 mb-1">User Notes</div>
                <p className="text-slate-300 text-xs">{incident.notes}</p>
              </div>
            )}
          </div>
        )}
      </div>

      {/* AI-Assisted Incident Summary */}
      <div className="echo-panel rounded-xl p-6 space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Bot className="w-5 h-5 text-cyan-400" />
            <h2 className="text-base font-semibold text-white">
              Structured Incident Summary
            </h2>
          </div>
          {summary && (
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-cyan-950/70 border border-cyan-500/40 text-cyan-300 text-xs">
              <Sparkles className="w-3.5 h-3.5" />
              AI-Assisted Label: {summary.mode_label}
            </span>
          )}
        </div>

        {loadingSummary || !summary ? (
          <p className="text-sm text-slate-400">Synthesizing structured summary...</p>
        ) : (
          <>
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div className="echo-panel-subtle rounded-lg p-4 space-y-2 border-l-2 border-l-emerald-400">
                <h3 className="text-xs font-bold uppercase tracking-wider text-emerald-300">
                  A. Extracted Information (From Evidence)
                </h3>
                {summary.extracted_information.length === 0 ? (
                  <p className="text-xs text-slate-400">No entities extracted yet.</p>
                ) : (
                  <ul className="space-y-2 text-xs text-slate-200">
                    {summary.extracted_information.map((item, idx) => (
                      <li key={idx} className="leading-relaxed">
                        • {item.statement}
                        {item.supporting_evidence_ids.length > 0 && (
                          <span className="ml-1.5 text-[10px] text-cyan-400 font-mono">
                            [Sources: {item.supporting_evidence_ids.length}]
                          </span>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="echo-panel-subtle rounded-lg p-4 space-y-2 border-l-2 border-l-cyan-400">
                <h3 className="text-xs font-bold uppercase tracking-wider text-cyan-300">
                  B. User-Provided Information
                </h3>
                <ul className="space-y-2 text-xs text-slate-200">
                  {summary.user_provided_information.map((item, idx) => (
                    <li key={idx} className="leading-relaxed">
                      • {item.statement}
                    </li>
                  ))}
                </ul>
              </div>

              <div className="echo-panel-subtle rounded-lg p-4 space-y-2 border-l-2 border-l-amber-400">
                <h3 className="text-xs font-bold uppercase tracking-wider text-amber-300">
                  C. System-Generated Interpretation
                </h3>
                <ul className="space-y-2 text-xs text-slate-200">
                  {summary.system_generated_interpretation.map((item, idx) => (
                    <li key={idx} className="leading-relaxed">
                      • {item.statement}
                    </li>
                  ))}
                </ul>
              </div>

              <div className="echo-panel-subtle rounded-lg p-4 space-y-2 border-l-2 border-l-rose-400">
                <h3 className="text-xs font-bold uppercase tracking-wider text-rose-300">
                  D. Unresolved Information &amp; Conflicts
                </h3>
                {summary.unresolved_information.length === 0 ? (
                  <p className="text-xs text-slate-400">No unresolved conflicts or missing items detected.</p>
                ) : (
                  <ul className="space-y-2 text-xs text-slate-200">
                    {summary.unresolved_information.map((item, idx) => (
                      <li key={idx} className="leading-relaxed">
                        • {item.statement}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>

            <div className="p-3 rounded-lg bg-slate-900/70 border border-slate-700/60 text-[11px] text-slate-400">
              {summary.disclaimer}
            </div>
          </>
        )}
      </div>
    </div>
  );
};
