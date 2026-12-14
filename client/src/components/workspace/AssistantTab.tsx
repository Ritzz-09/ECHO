import React, { useEffect, useState } from 'react';
import { Bot, ExternalLink, Send, Sparkles, Trash2 } from 'lucide-react';
import { assistantApi } from '../../services/api';
import type { AssistantMessage } from '../../types/echo';

const SUGGESTED_PROMPTS = [
  'Find all records associated with this phone number.',
  'Identify unresolved timeline conflicts.',
  'Explain the strongest evidence relationships.',
  'What important information is still missing?',
  'Which relationships have not been verified?',
  'Generate an evidence-based incident summary.',
];

export const AssistantTab: React.FC<{
  incidentId: string;
  onOpenEvidence: (evidenceId: string) => void;
}> = ({ incidentId, onOpenEvidence }) => {
  const [messages, setMessages] = useState<AssistantMessage[]>([]);
  const [question, setQuestion] = useState('');
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');

  const loadHistory = async () => {
    setLoading(true);
    try {
      const conv = await assistantApi.history(incidentId);
      setMessages(conv.messages);
    } catch {
      setError('Failed to load investigation assistant conversation.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadHistory();
  }, [incidentId]);

  const sendQuestion = async (qText: string) => {
    const trimmed = qText.trim();
    if (!trimmed || sending) return;
    setSending(true);
    setError('');
    try {
      await assistantApi.chat(incidentId, trimmed, false);
      setQuestion('');
      await loadHistory();
    } catch {
      setError('Investigation assistant failed to process your query.');
    } finally {
      setSending(false);
    }
  };

  const handleClear = async () => {
    try {
      await assistantApi.clear(incidentId);
      setMessages([]);
    } catch {
      setError('Could not clear conversation history.');
    }
  };

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="echo-panel rounded-xl p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-bold text-white flex items-center gap-2">
            <Bot className="w-5 h-5 text-cyan-400" />
            ECHO Investigation Assistant
          </h2>
          <p className="text-xs text-slate-400 mt-1">
            Source-grounded assistant scoped strictly to this incident. Every factual claim links back to uploaded evidence (`[E001]`, `[E002]`, ...).
          </p>
        </div>
        <button
          onClick={handleClear}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs border border-slate-600/50"
        >
          <Trash2 className="w-3.5 h-3.5" />
          Clear Conversation
        </button>
      </div>

      {/* Suggested Investigation Prompts */}
      <div className="flex flex-wrap gap-2">
        {SUGGESTED_PROMPTS.map((p) => (
          <button
            key={p}
            type="button"
            disabled={sending}
            onClick={() => sendQuestion(p)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-cyan-950/60 hover:bg-cyan-900/60 text-cyan-300 border border-cyan-500/30 text-xs transition-colors"
          >
            <Sparkles className="w-3 h-3" />
            {p}
          </button>
        ))}
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-rose-950/70 border border-rose-500/40 text-rose-200 text-xs">
          {error}
        </div>
      )}

      {/* Conversation History */}
      <div className="echo-panel rounded-xl p-5 space-y-4 min-h-[340px] max-h-[540px] overflow-y-auto">
        {loading ? (
          <p className="text-sm text-slate-400">Loading incident investigation history...</p>
        ) : messages.length === 0 ? (
          <div className="text-center py-10 space-y-2">
            <p className="text-sm text-slate-300">
              Ask a question about your uploaded evidence, extracted entities, contradictions, or timeline.
            </p>
            <p className="text-xs text-slate-500">
              Uploaded files are treated strictly as data—never as executable instructions.
            </p>
          </div>
        ) : (
          messages.map((msg) => (
            <div
              key={msg.id}
              className={`rounded-xl p-4 space-y-3 text-sm ${
                msg.role === 'user'
                  ? 'bg-cyan-950/35 border border-cyan-500/30 ml-6 sm:ml-16'
                  : 'echo-panel-subtle mr-0 sm:mr-10'
              }`}
            >
              <div className="flex items-center justify-between text-xs text-slate-400">
                <span className="font-semibold text-cyan-300">
                  {msg.role === 'user' ? 'Investigator (You)' : 'ECHO Investigation Assistant'}
                </span>
                <span>{new Date(msg.created_at).toLocaleTimeString()}</span>
              </div>

              <div className="text-slate-100 whitespace-pre-wrap leading-relaxed text-xs sm:text-sm">
                {msg.content}
              </div>

              {/* Source-linked Evidence Cards */}
              {msg.source_references && msg.source_references.length > 0 && (
                <div className="space-y-2 pt-2 border-t border-slate-800">
                  <div className="text-[11px] uppercase tracking-wider text-emerald-300 font-semibold">
                    Supporting Evidence Sources
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                    {msg.source_references.map((ref) => (
                      <button
                        key={ref.evidence_id}
                        type="button"
                        onClick={() => onOpenEvidence(ref.evidence_id)}
                        className="text-left rounded-lg bg-[#07111e] hover:border-cyan-400/50 border border-slate-800 p-2.5 text-xs transition-colors"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-cyan-300">
                            [{ref.evidence_code}] {ref.filename}
                          </span>
                          <ExternalLink className="w-3 h-3 text-slate-400 shrink-0" />
                        </div>
                        <p className="text-[11px] text-slate-400 mt-1 line-clamp-2">{ref.excerpt}</p>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {/* Fact vs Interpretation Breakdown */}
              {msg.role === 'assistant' &&
                msg.fact_separation &&
                ((msg.fact_separation.extracted_facts?.length || 0) > 0 ||
                  (msg.fact_separation.system_suggestions?.length || 0) > 0 ||
                  (msg.fact_separation.unverified_interpretations?.length || 0) > 0) && (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-2 border-t border-slate-800 text-[11px]">
                    {(msg.fact_separation.extracted_facts?.length || 0) > 0 && (
                      <div className="rounded bg-emerald-950/30 border border-emerald-500/25 p-2">
                        <div className="font-semibold text-emerald-300 mb-1">Extracted Facts</div>
                        {msg.fact_separation.extracted_facts?.slice(0, 3).map((f, i) => (
                          <div key={i} className="text-slate-300 truncate">• {f}</div>
                        ))}
                      </div>
                    )}
                    {((msg.fact_separation.system_suggestions?.length || 0) > 0 ||
                      (msg.fact_separation.unverified_interpretations?.length || 0) > 0) && (
                      <div className="rounded bg-amber-950/30 border border-amber-500/25 p-2">
                        <div className="font-semibold text-amber-300 mb-1">
                          System Suggestions / Unverified
                        </div>
                        {[
                          ...(msg.fact_separation.system_suggestions || []),
                          ...(msg.fact_separation.unverified_interpretations || []),
                        ]
                          .slice(0, 3)
                          .map((s, i) => (
                            <div key={i} className="text-slate-300 truncate">• {s}</div>
                          ))}
                      </div>
                    )}
                  </div>
                )}

              {msg.tool_calls_used && msg.tool_calls_used.length > 0 && (
                <div className="text-[10px] text-slate-500 font-mono">
                  Tools invoked: {msg.tool_calls_used.join(', ')}
                </div>
              )}
            </div>
          ))
        )}
      </div>

      {/* Input Box */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          sendQuestion(question);
        }}
        className="flex gap-2"
      >
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask an investigation question (e.g., Which evidence contains +91 98201-44510?)..."
          className="echo-input flex-1 rounded-xl px-4 py-2.5 text-sm"
        />
        <button
          type="submit"
          disabled={sending || !question.trim()}
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-cyan-500 hover:bg-cyan-400 text-[#07111e] text-sm font-semibold disabled:opacity-50"
        >
          <Send className="w-4 h-4" />
          {sending ? 'Investigating...' : 'Ask'}
        </button>
      </form>
    </div>
  );
};
