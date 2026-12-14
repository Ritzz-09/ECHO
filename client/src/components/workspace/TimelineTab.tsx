import React, { useEffect, useMemo, useState } from 'react';
import { AlertTriangle, Clock, ExternalLink, HelpCircle } from 'lucide-react';
import { timelineApi } from '../../services/api';
import type { IncidentEvent } from '../../types/echo';
import { StatusBadge } from '../StatusBadge';

const FILTERS = ['ALL', 'EXACT', 'APPROXIMATE', 'DATE_ONLY', 'MISSING', 'CONFLICTING'] as const;

export const TimelineTab: React.FC<{
  incidentId: string;
  onSelectEvidenceForGraph: (evidenceId: string) => void;
  onOpenContradictions?: () => void;
}> = ({ incidentId, onSelectEvidenceForGraph, onOpenContradictions }) => {
  const [events, setEvents] = useState<IncidentEvent[]>([]);
  const [precisionFilter, setPrecisionFilter] = useState<string>('ALL');
  const [loading, setLoading] = useState(true);
  const [selectedEvent, setSelectedEvent] = useState<IncidentEvent | null>(null);

  useEffect(() => {
    setLoading(true);
    timelineApi
      .get(incidentId, precisionFilter)
      .then((res) => setEvents(res))
      .finally(() => setLoading(false));
  }, [incidentId, precisionFilter]);

  const conflictingGroups = useMemo(() => {
    const groups: Record<string, IncidentEvent[]> = {};
    events
      .filter((e) => e.timestamp_status === 'CONFLICTING')
      .forEach((e) => {
        const key = e.conflict_group_id || 'CONFLICT';
        groups[key] = groups[key] || [];
        groups[key].push(e);
      });
    return Object.entries(groups);
  }, [events]);

  return (
    <div className="space-y-5">
      {/* Filters */}
      <div className="echo-panel rounded-xl p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-sm font-semibold text-white">
          <Clock className="w-4 h-4 text-cyan-400" />
          Reconstructed Incident Timeline
        </div>
        <div className="flex flex-wrap gap-1.5">
          {FILTERS.map((f) => (
            <button
              key={f}
              onClick={() => setPrecisionFilter(f)}
              className={`px-3 py-1 rounded-lg text-xs font-medium transition-colors ${
                precisionFilter === f
                  ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-400/40'
                  : 'bg-slate-800/70 text-slate-300 hover:text-white border border-transparent'
              }`}
            >
              {f}
            </button>
          ))}
        </div>
      </div>

      {/* Explicit Timestamp Conflict Callout */}
      {conflictingGroups.length > 0 && (
        <div className="p-4 rounded-xl bg-rose-950/40 border border-rose-500/40 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-rose-200 font-semibold text-sm">
              <AlertTriangle className="w-4 h-4 text-rose-400" />
              Timestamp Conflict Detected — Both Values Preserved Explicitly
            </div>
            {onOpenContradictions && (
              <button
                type="button"
                onClick={onOpenContradictions}
                className="px-2.5 py-1 rounded bg-rose-500/20 hover:bg-rose-500/30 text-rose-200 border border-rose-500/40 text-xs font-medium"
              >
                Inspect in Contradiction Centre →
              </button>
            )}
          </div>
          {conflictingGroups.map(([groupId, items]) => (
            <div key={groupId} className="grid sm:grid-cols-2 gap-3 text-xs">
              {items.map((item) => (
                <div
                  key={item.id}
                  className="rounded-lg bg-[#07111e] border border-rose-500/30 p-3 space-y-1"
                >
                  <div className="font-semibold text-white">
                    {item.evidence_filename || item.title}
                  </div>
                  <div className="font-mono text-rose-300">{item.original_timestamp}</div>
                  <div className="text-slate-400">
                    Method: {item.extraction_method} • Timezone: {item.timezone_str || 'Unspecified'}
                  </div>
                </div>
              ))}
            </div>
          ))}
        </div>
      )}

      {/* Timeline List */}
      <div className="echo-panel rounded-xl p-5">
        {loading ? (
          <p className="text-sm text-slate-400">Reconstructing timeline from evidence records...</p>
        ) : events.length === 0 ? (
          <p className="text-sm text-slate-400">
            No timeline events match the current filter.
          </p>
        ) : (
          <div className="relative pl-6 border-l border-cyan-500/30 space-y-4">
            {events.map((evt) => {
              const isSelected = selectedEvent?.id === evt.id;
              return (
                <div
                  key={evt.id}
                  onClick={() => setSelectedEvent(evt)}
                  className={`relative echo-panel-subtle rounded-xl p-4 cursor-pointer transition-colors ${
                    isSelected ? 'border-cyan-400/60 bg-cyan-950/20' : 'hover:border-slate-600'
                  }`}
                >
                  <span
                    className={`absolute -left-[31px] top-5 w-3 h-3 rounded-full border-2 border-[#07111e] ${
                      evt.timestamp_status === 'CONFLICTING'
                        ? 'bg-rose-400'
                        : evt.timestamp_status === 'MISSING'
                        ? 'bg-orange-400'
                        : 'bg-cyan-400'
                    }`}
                  />

                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <h3 className="text-sm font-semibold text-white">{evt.title}</h3>
                      <div className="text-xs text-cyan-300 font-mono mt-0.5">
                        {evt.original_timestamp ? (
                          evt.original_timestamp
                        ) : (
                          <span className="inline-flex items-center gap-1 text-orange-300">
                            <HelpCircle className="w-3.5 h-3.5" />
                            Missing timestamp (upload time not substituted)
                          </span>
                        )}
                      </div>
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      <StatusBadge status={evt.timestamp_precision} />
                      <StatusBadge status={evt.timestamp_status} />
                    </div>
                  </div>

                  <p className="text-xs text-slate-300 mt-2 leading-relaxed">{evt.description}</p>

                  <div className="flex flex-wrap items-center justify-between gap-2 mt-3 pt-2.5 border-t border-slate-800 text-[11px] text-slate-400">
                    <div>
                      Source: <span className="text-slate-200">{evt.evidence_filename || 'User Input'}</span>
                      {' • '}
                      Entities: {evt.related_entity_ids.length}
                    </div>
                    {evt.evidence_id && (
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          onSelectEvidenceForGraph(evt.evidence_id!);
                        }}
                        className="inline-flex items-center gap-1 text-cyan-300 hover:text-cyan-200 font-medium"
                      >
                        Highlight in Graph
                        <ExternalLink className="w-3 h-3" />
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
};
