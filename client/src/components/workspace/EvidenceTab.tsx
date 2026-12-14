import React, { useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  Eye,
  FileUp,
  Fingerprint,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import { evidenceApi } from '../../services/api';
import type {
  EvidenceFile,
  ExtractedEntity,
  IntegrityCheck,
  TamperSimulation,
} from '../../types/echo';
import { StatusBadge, downloadBlobAsFile, formatBytes } from '../StatusBadge';

export const EvidenceTab: React.FC<{
  incidentId: string;
  initialSelectedEvidenceId?: string | null;
  onChanged: () => void;
}> = ({ incidentId, initialSelectedEvidenceId, onChanged }) => {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [files, setFiles] = useState<EvidenceFile[]>([]);
  const [entities, setEntities] = useState<ExtractedEntity[]>([]);
  const [selectedEv, setSelectedEv] = useState<EvidenceFile | null>(null);
  const [integrityCheck, setIntegrityCheck] = useState<IntegrityCheck | null>(null);
  const [tamperSim, setTamperSim] = useState<TamperSimulation | null>(null);

  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  const loadData = async () => {
    setLoading(true);
    try {
      const [evList, entList] = await Promise.all([
        evidenceApi.list(incidentId),
        evidenceApi.entities(incidentId),
      ]);
      setFiles(evList);
      setEntities(entList);
      if (initialSelectedEvidenceId) {
        const target = evList.find((x) => x.id === initialSelectedEvidenceId);
        if (target) setSelectedEv(target);
      } else if (selectedEv) {
        const updated = evList.find((x) => x.id === selectedEv.id);
        if (updated) setSelectedEv(updated);
      } else if (evList.length > 0) {
        setSelectedEv(evList[0]);
      }
    } catch {
      setError('Failed to load evidence records.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [incidentId]);

  const handleUploadFiles = async (fileList: FileList | null) => {
    if (!fileList || fileList.length === 0) return;
    setUploading(true);
    setError('');
    setSuccessMsg('');
    try {
      const uploadedNames: string[] = [];
      for (const f of Array.from(fileList)) {
        const res = await evidenceApi.upload(incidentId, f);
        uploadedNames.push(res.original_filename);
      }
      setSuccessMsg(`Uploaded & processed: ${uploadedNames.join(', ')}`);
      await loadData();
      onChanged();
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        'Upload rejected or failed during processing.';
      setError(msg);
    } finally {
      setUploading(false);
    }
  };

  const handleVerifyIntegrity = async (ev: EvidenceFile) => {
    setError('');
    setTamperSim(null);
    try {
      const res = await evidenceApi.verifyIntegrity(ev.id);
      setIntegrityCheck(res);
      await loadData();
      onChanged();
    } catch {
      setError('Integrity verification failed.');
    }
  };

  const handleSimulateTamper = async (ev: EvidenceFile) => {
    setError('');
    try {
      const res = await evidenceApi.simulateTamperCopy(ev.id);
      setTamperSim(res);
    } catch {
      setError('Failed to run tamper copy demonstration.');
    }
  };

  const handleDownloadOriginal = async (ev: EvidenceFile) => {
    try {
      const blob = await evidenceApi.downloadBlob(ev.id);
      downloadBlobAsFile(blob, ev.original_filename);
    } catch {
      setError('Authorized download failed.');
    }
  };

  const handleReprocess = async (ev: EvidenceFile) => {
    try {
      await evidenceApi.reprocess(ev.id);
      await loadData();
      onChanged();
      setSuccessMsg(`Re-processed ${ev.original_filename}.`);
    } catch {
      setError('Re-processing failed.');
    }
  };

  const selectedEntities = selectedEv
    ? entities.filter((e) => e.evidence_id === selectedEv.id)
    : [];

  return (
    <div className="space-y-6">
      {/* Drag & Drop Upload */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragActive(false);
          handleUploadFiles(e.dataTransfer.files);
        }}
        className={`echo-panel rounded-xl p-6 border-2 border-dashed transition-colors text-center ${
          dragActive ? 'border-cyan-400 bg-cyan-950/25' : 'border-cyan-500/30'
        }`}
      >
        <input
          ref={fileInputRef}
          type="file"
          multiple
          accept=".png,.jpg,.jpeg,.pdf,.txt,.eml,.csv"
          className="hidden"
          onChange={(e) => handleUploadFiles(e.target.files)}
        />
        <FileUp className="w-8 h-8 text-cyan-400 mx-auto mb-2" />
        <h2 className="text-sm font-semibold text-white">
          Upload Digital Evidence (PNG, JPG, PDF, TXT, EML, CSV)
        </h2>
        <p className="text-xs text-slate-400 mt-1 mb-4">
          Files are validated by signature, hashed with SHA-256 before encryption, and stored encrypted with AES-256-GCM.
        </p>
        <button
          type="button"
          disabled={uploading}
          onClick={() => fileInputRef.current?.click()}
          className="px-4 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-[#07111e] text-xs font-semibold disabled:opacity-50"
        >
          {uploading ? 'Encrypting & Extracting Evidence...' : 'Select Evidence Files'}
        </button>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-rose-950/70 border border-rose-500/40 text-rose-200 text-xs">
          {error}
        </div>
      )}
      {successMsg && (
        <div className="p-3 rounded-lg bg-emerald-950/70 border border-emerald-500/40 text-emerald-200 text-xs">
          {successMsg}
        </div>
      )}

      {/* Evidence Vault Table */}
      <div className="echo-panel rounded-xl p-5">
        <h3 className="text-base font-semibold text-white mb-4">
          Preserved Evidence Vault ({files.length})
        </h3>
        {loading ? (
          <p className="text-sm text-slate-400">Loading evidence files...</p>
        ) : files.length === 0 ? (
          <p className="text-sm text-slate-400">
            No evidence files uploaded for this incident yet.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="uppercase text-slate-400 border-b border-slate-700/60">
                <tr>
                  <th className="py-2 pr-3">Filename</th>
                  <th className="py-2 pr-3">Format / Size</th>
                  <th className="py-2 pr-3">Uploaded</th>
                  <th className="py-2 pr-3">SHA-256 Fingerprint</th>
                  <th className="py-2 pr-3">Processing</th>
                  <th className="py-2 pr-3">Integrity</th>
                  <th className="py-2 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {files.map((ev) => (
                  <tr
                    key={ev.id}
                    className={`hover:bg-slate-800/40 ${
                      selectedEv?.id === ev.id ? 'bg-cyan-950/25' : ''
                    }`}
                  >
                    <td className="py-3 pr-3 font-medium text-white">{ev.original_filename}</td>
                    <td className="py-3 pr-3 text-slate-300">
                      {ev.file_format} • {formatBytes(ev.file_size)}
                    </td>
                    <td className="py-3 pr-3 text-slate-400">
                      {new Date(ev.upload_timestamp).toLocaleString()}
                    </td>
                    <td className="py-3 pr-3 font-mono text-cyan-300" title={ev.sha256_hash}>
                      {ev.sha256_hash.slice(0, 16)}...
                    </td>
                    <td className="py-3 pr-3">
                      <StatusBadge status={ev.processing_status} />
                    </td>
                    <td className="py-3 pr-3">
                      <StatusBadge status={ev.integrity_status} />
                    </td>
                    <td className="py-3 text-right whitespace-nowrap space-x-1.5">
                      <button
                        onClick={() => setSelectedEv(ev)}
                        title="Inspect extracted text & entities"
                        className="p-1.5 rounded bg-slate-800 hover:bg-slate-700 text-cyan-300"
                      >
                        <Eye className="w-3.5 h-3.5" />
                      </button>
                      <button
                        onClick={() => handleVerifyIntegrity(ev)}
                        title="Verify SHA-256 integrity"
                        className="p-1.5 rounded bg-slate-800 hover:bg-slate-700 text-emerald-300"
                      >
                        <Fingerprint className="w-3.5 h-3.5" />
                      </button>
                      <button
                        onClick={() => handleReprocess(ev)}
                        title="Re-run extraction"
                        className="p-1.5 rounded bg-slate-800 hover:bg-slate-700 text-slate-300"
                      >
                        <RefreshCw className="w-3.5 h-3.5" />
                      </button>
                      <button
                        onClick={() => handleDownloadOriginal(ev)}
                        title="Download preserved original"
                        className="p-1.5 rounded bg-slate-800 hover:bg-slate-700 text-slate-200"
                      >
                        <Download className="w-3.5 h-3.5" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Selected Evidence Inspector + Dedicated Integrity Panel */}
      {selectedEv && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Extraction Inspector */}
          <div className="echo-panel rounded-xl p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-white">
                Extraction Results: {selectedEv.original_filename}
              </h3>
              <StatusBadge status={selectedEv.extraction_status} />
            </div>

            {selectedEv.processing_error && (
              <div className="p-2.5 rounded bg-amber-950/60 border border-amber-500/40 text-amber-200 text-xs">
                Notice: {selectedEv.processing_error}
              </div>
            )}

            <div>
              <div className="text-xs text-slate-400 mb-1">Extracted Entities ({selectedEntities.length})</div>
              {selectedEntities.length === 0 ? (
                <p className="text-xs text-slate-400">No entities extracted from this artifact.</p>
              ) : (
                <div className="max-h-52 overflow-y-auto space-y-1.5 pr-1">
                  {selectedEntities.map((ent) => (
                    <div
                      key={ent.id}
                      className="echo-panel-subtle rounded-lg p-2.5 flex items-center justify-between gap-2 text-xs"
                    >
                      <div className="min-w-0">
                        <span className="text-cyan-300 font-semibold">{ent.entity_type}</span>
                        <div className="text-white font-mono truncate">{ent.normalized_value}</div>
                        <div className="text-[11px] text-slate-400">
                          Raw: {ent.raw_value} • {ent.source_location || 'doc'} • {ent.extraction_method}
                        </div>
                      </div>
                      <span className="text-[11px] text-slate-300 shrink-0">
                        {Math.round(ent.confidence * 100)}%
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div>
              <div className="text-xs text-slate-400 mb-1">Extracted Text Preview</div>
              <pre className="echo-panel-subtle rounded-lg p-3 text-[11px] text-slate-300 max-h-48 overflow-auto whitespace-pre-wrap font-mono">
                {selectedEv.extracted_text || 'No text content extracted.'}
              </pre>
            </div>
          </div>

          {/* Dedicated Integrity Verification Panel */}
          <div className="echo-panel rounded-xl p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                <ShieldCheck className="w-4 h-4 text-emerald-400" />
                SHA-256 Integrity &amp; Provenance Panel
              </h3>
              <StatusBadge status={selectedEv.integrity_status} />
            </div>

            <div className="echo-panel-subtle rounded-lg p-3 space-y-2 text-xs">
              <div>
                <span className="text-slate-400">Evidence Filename:</span>{' '}
                <span className="text-white font-medium">{selectedEv.original_filename}</span>
              </div>
              <div>
                <span className="text-slate-400">Recorded Upload SHA-256:</span>
                <div className="font-mono text-cyan-300 break-all mt-0.5">
                  {selectedEv.sha256_hash}
                </div>
              </div>
            </div>

            <div className="flex flex-wrap gap-2">
              <button
                onClick={() => handleVerifyIntegrity(selectedEv)}
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-emerald-500/20 hover:bg-emerald-500/30 text-emerald-300 border border-emerald-500/40 text-xs font-semibold"
              >
                <CheckCircle2 className="w-3.5 h-3.5" />
                Run Integrity Check
              </button>
              <button
                onClick={() => handleSimulateTamper(selectedEv)}
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-amber-500/15 hover:bg-amber-500/25 text-amber-300 border border-amber-500/40 text-xs font-medium"
              >
                <ShieldAlert className="w-3.5 h-3.5" />
                Test Mismatch on Separate Copy
              </button>
            </div>

            {integrityCheck && integrityCheck.evidence_id === selectedEv.id && (
              <div className="p-3 rounded-lg bg-emerald-950/50 border border-emerald-500/40 text-xs space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-white">Latest Verification Result</span>
                  <StatusBadge status={integrityCheck.status} />
                </div>
                <div className="text-slate-300">
                  Checked at: {new Date(integrityCheck.checked_at).toLocaleString()}
                </div>
                <div className="font-mono text-[11px] text-emerald-300 break-all">
                  Current Hash: {integrityCheck.current_hash}
                </div>
                <div className="text-slate-300">{integrityCheck.notes}</div>
              </div>
            )}

            {tamperSim && tamperSim.evidence_id === selectedEv.id && (
              <div className="p-3 rounded-lg bg-rose-950/40 border border-rose-500/40 text-xs space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-rose-200 flex items-center gap-1.5">
                    <AlertTriangle className="w-3.5 h-3.5" />
                    Modified Copy Test Result
                  </span>
                  <StatusBadge status={tamperSim.status} />
                </div>
                <div className="font-mono text-[11px] text-rose-300 break-all">
                  Modified Copy Hash: {tamperSim.tampered_copy_hash}
                </div>
                <div className="text-emerald-300 font-medium">
                  Preserved Original Untouched: {tamperSim.original_preserved ? 'YES (MATCH)' : 'NO'}
                </div>
                <p className="text-slate-300 leading-relaxed">{tamperSim.explanation}</p>
              </div>
            )}

            <div className="p-3 rounded-lg bg-slate-900/80 border border-slate-700/60 text-[11px] text-slate-400">
              <strong>Important Limitation:</strong> SHA-256 verifies only whether the stored file
              matches its fingerprint recorded at upload. A matching hash does not prove that a
              screenshot or document was genuine or unedited before upload.
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
