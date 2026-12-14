import axios from 'axios';
import type {
  AssistantConversation,
  AssistantMessage,
  AuditLog,
  AuthResponse,
  Contradiction,
  ContradictionSummary,
  DashboardSummary,
  EvidenceFile,
  EvidenceGap,
  EvidenceRelationship,
  ExtractedEntity,
  GapAnalysisSummary,
  GapStatus,
  GraphData,
  Incident,
  IncidentEvent,
  IncidentSummary,
  IntegrityCheck,
  IntelligenceAnalyzeResult,
  ReportExport,
  TamperSimulation,
  User,
} from '../types/echo';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api';

export const apiClient = axios.create({
  baseURL: API_BASE,
  timeout: 120000,
});

apiClient.interceptors.request.use((config) => {
  const token = sessionStorage.getItem('echo_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error?.response?.status;
    const reqUrl: string = error?.config?.url || '';
    const isAuthEndpoint = reqUrl.includes('/auth/login') || reqUrl.includes('/auth/register');
    if (status === 401 && !isAuthEndpoint && typeof window !== 'undefined') {
      sessionStorage.removeItem('echo_token');
      const detail =
        error?.response?.data?.detail ||
        'Your session expired or the temporary database reset. Please sign in again.';
      window.dispatchEvent(new CustomEvent('echo:unauthorized', { detail }));
    }
    return Promise.reject(error);
  }
);

export const authApi = {
  register: (payload: { email: string; password: string; full_name?: string }) =>
    apiClient.post<AuthResponse>('/auth/register', payload).then((r) => r.data),
  login: (payload: { email: string; password: string }) =>
    apiClient.post<AuthResponse>('/auth/login', payload).then((r) => r.data),
  demoSession: () =>
    apiClient.post<AuthResponse>('/auth/demo-session').then((r) => r.data),
  me: () => apiClient.get<User>('/auth/me').then((r) => r.data),
};

export const dashboardApi = {
  summary: () => apiClient.get<DashboardSummary>('/dashboard/summary').then((r) => r.data),
};

export const incidentsApi = {
  list: () => apiClient.get<Incident[]>('/incidents').then((r) => r.data),
  get: (id: string) => apiClient.get<Incident>(`/incidents/${id}`).then((r) => r.data),
  create: (payload: {
    title: string;
    category: string;
    description: string;
    incident_date?: string;
    notes?: string;
  }) => apiClient.post<Incident>('/incidents', payload).then((r) => r.data),
  update: (
    id: string,
    payload: {
      title?: string;
      category?: string;
      description?: string;
      incident_date?: string;
      notes?: string;
    }
  ) => apiClient.put<Incident>(`/incidents/${id}`, payload).then((r) => r.data),
  remove: (id: string) => apiClient.delete(`/incidents/${id}`),
};

export const evidenceApi = {
  list: (incidentId: string) =>
    apiClient.get<EvidenceFile[]>(`/incidents/${incidentId}/evidence`).then((r) => r.data),
  upload: (incidentId: string, file: File) => {
    const form = new FormData();
    form.append('file', file);
    return apiClient
      .post<EvidenceFile>(`/incidents/${incidentId}/evidence`, form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      .then((r) => r.data);
  },
  reprocess: (evidenceId: string) =>
    apiClient.post<EvidenceFile>(`/evidence/${evidenceId}/process`).then((r) => r.data),
  verifyIntegrity: (evidenceId: string) =>
    apiClient.post<IntegrityCheck>(`/evidence/${evidenceId}/verify-integrity`).then((r) => r.data),
  integrityHistory: (evidenceId: string) =>
    apiClient.get<IntegrityCheck[]>(`/evidence/${evidenceId}/integrity-history`).then((r) => r.data),
  simulateTamperCopy: (evidenceId: string) =>
    apiClient.post<TamperSimulation>(`/evidence/${evidenceId}/simulate-tamper-copy`).then((r) => r.data),
  downloadBlob: (evidenceId: string) =>
    apiClient.get<Blob>(`/evidence/${evidenceId}/download`, { responseType: 'blob' }).then((r) => r.data),
  entities: (incidentId: string) =>
    apiClient.get<ExtractedEntity[]>(`/incidents/${incidentId}/entities`).then((r) => r.data),
};

export const graphApi = {
  get: (incidentId: string, rebuild = false) =>
    apiClient.get<GraphData>(`/incidents/${incidentId}/graph`, { params: { rebuild } }).then((r) => r.data),
  createRelationship: (
    incidentId: string,
    payload: {
      source_node_type: 'EVIDENCE' | 'ENTITY' | 'EVENT';
      source_node_id: string;
      target_node_type: 'EVIDENCE' | 'ENTITY' | 'EVENT';
      target_node_id: string;
      relationship_type: string;
      explanation: string;
      supporting_evidence_ids: string[];
    }
  ) =>
    apiClient
      .post<EvidenceRelationship>(`/incidents/${incidentId}/relationships`, payload)
      .then((r) => r.data),
  review: (
    relationshipId: string,
    decision: 'APPROVE' | 'REJECT' | 'UNCERTAIN' | 'CONFLICTING' | 'UNDO',
    incidentId?: string
  ) =>
    (incidentId
      ? apiClient.post<EvidenceRelationship>(
          `/incidents/${incidentId}/relationships/${relationshipId}/review`,
          { decision }
        )
      : apiClient.patch<EvidenceRelationship>(`/relationships/${relationshipId}/review`, {
          decision,
        })
    ).then((r) => r.data),
  list: (incidentId: string, params?: { status?: string; cross_evidence_only?: boolean }) =>
    apiClient
      .get<EvidenceRelationship[]>(`/incidents/${incidentId}/relationships`, { params })
      .then((r) => r.data),
  remove: (relationshipId: string) => apiClient.delete(`/relationships/${relationshipId}`),
};

export const contradictionsApi = {
  list: (
    incidentId: string,
    params?: { category?: string; severity?: string; resolution_status?: string; refresh?: boolean }
  ) =>
    apiClient
      .get<ContradictionSummary>(`/incidents/${incidentId}/contradictions`, { params })
      .then((r) => r.data),
  resolve: (
    incidentId: string,
    contradictionId: string,
    payload: { resolution_type: 'RESOLVED' | 'EXPLAINED' | 'FALSE_POSITIVE' | 'REOPENED'; explanation: string }
  ) =>
    apiClient
      .post<Contradiction>(`/incidents/${incidentId}/contradictions/${contradictionId}/resolve`, payload)
      .then((r) => r.data),
};

export const assistantApi = {
  history: (incidentId: string) =>
    apiClient
      .get<AssistantConversation>(`/incidents/${incidentId}/assistant/history`)
      .then((r) => r.data),
  chat: (incidentId: string, question: string, use_llm = false) =>
    apiClient
      .post<AssistantMessage>(`/incidents/${incidentId}/assistant/chat`, { question, use_llm })
      .then((r) => r.data),
  clear: (incidentId: string) => apiClient.delete(`/incidents/${incidentId}/assistant/history`),
};

export const intelligenceApi = {
  analyze: (incidentId: string) =>
    apiClient
      .post<IntelligenceAnalyzeResult>(`/incidents/${incidentId}/intelligence/analyze`)
      .then((r) => r.data),
  summary: (incidentId: string) =>
    apiClient.get<IncidentSummary>(`/incidents/${incidentId}/intelligence/summary`).then((r) => r.data),
};

export const timelineApi = {
  get: (incidentId: string, precision?: string) =>
    apiClient
      .get<IncidentEvent[]>(`/incidents/${incidentId}/timeline`, {
        params: precision && precision !== 'ALL' ? { precision } : undefined,
      })
      .then((r) => r.data),
};

export const gapsApi = {
  get: (incidentId: string) =>
    apiClient.get<GapAnalysisSummary>(`/incidents/${incidentId}/gaps`).then((r) => r.data),
  analyze: (incidentId: string) =>
    apiClient.post<GapAnalysisSummary>(`/incidents/${incidentId}/analyze-gaps`).then((r) => r.data),
  updateStatus: (incidentId: string, gapId: string, status: GapStatus) =>
    apiClient
      .post<EvidenceGap>(`/incidents/${incidentId}/gaps/${gapId}/status`, { status })
      .then((r) => r.data),
};

export const summaryApi = {
  get: (incidentId: string) =>
    apiClient.get<IncidentSummary>(`/incidents/${incidentId}/summary`).then((r) => r.data),
};

export const reportsApi = {
  list: (incidentId: string) =>
    apiClient.get<ReportExport[]>(`/incidents/${incidentId}/reports`).then((r) => r.data),
  generate: (incidentId: string, report_type: 'PDF' | 'JSON') =>
    apiClient
      .post<ReportExport>(`/incidents/${incidentId}/reports`, { report_type })
      .then((r) => r.data),
  downloadBlob: (reportId: string) =>
    apiClient.get<Blob>(`/reports/${reportId}/download`, { responseType: 'blob' }).then((r) => r.data),
};

export const auditApi = {
  forIncident: (incidentId: string) =>
    apiClient.get<AuditLog[]>(`/incidents/${incidentId}/audit`).then((r) => r.data),
  mine: () => apiClient.get<AuditLog[]>('/audit/me').then((r) => r.data),
};

export const demoApi = {
  load: () => apiClient.post<Incident>('/demo/load').then((r) => r.data),
  reset: () => apiClient.post<Incident>('/demo/reset').then((r) => r.data),
};
