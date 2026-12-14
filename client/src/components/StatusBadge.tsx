import React from 'react';

export const StatusBadge: React.FC<{ status: string }> = ({ status }) => {
  const s = status.toUpperCase();
  let cls = 'bg-slate-800 text-slate-300 border-slate-600/40';
  if (['PROCESSED', 'VERIFIED', 'MATCH', 'AVAILABLE', 'VALID', 'EXACT', 'RESOLVED', 'LOW'].includes(s)) {
    cls = 'bg-emerald-950/70 text-emerald-300 border-emerald-500/40';
  } else if (['USER_LINKED', 'RECORDED', 'COMPLETED', 'EXPLAINED'].includes(s)) {
    cls = 'bg-cyan-950/70 text-cyan-300 border-cyan-500/40';
  } else if (['AI_SUGGESTED', 'PARTIALLY_PROCESSED', 'PARTIAL', 'DATE_ONLY', 'APPROXIMATE', 'UNVERIFIED', 'NEEDS_REVIEW', 'MEDIUM', 'FALSE_POSITIVE'].includes(s)) {
    cls = 'bg-amber-950/70 text-amber-300 border-amber-500/40';
  } else if (['MISMATCH', 'CONFLICTING', 'CONFLICTED', 'FAILED', 'REJECTED', 'UNAVAILABLE', 'HIGH', 'UNRESOLVED'].includes(s)) {
    cls = 'bg-rose-950/70 text-rose-300 border-rose-500/40';
  } else if (['MISSING', 'UNCERTAIN'].includes(s)) {
    cls = 'bg-orange-950/70 text-orange-300 border-orange-500/40';
  }
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium border ${cls}`}>
      {status}
    </span>
  );
};

export function downloadBlobAsFile(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}
