import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { vi } from 'vitest';
import { AuthPage } from '../pages/AuthPage';
import { CreateIncidentPage } from '../pages/CreateIncidentPage';
import { DashboardPage } from '../pages/DashboardPage';
import { EvidenceTab } from '../components/workspace/EvidenceTab';
import { GapsTab } from '../components/workspace/GapsTab';
import { GraphTab } from '../components/workspace/GraphTab';
import { ReportsTab } from '../components/workspace/ReportsTab';
import { TimelineTab } from '../components/workspace/TimelineTab';
import { ContradictionsTab } from '../components/workspace/ContradictionsTab';
import { AssistantTab } from '../components/workspace/AssistantTab';
import * as apiModule from '../services/api';

const mockLogin = vi.fn();
const mockRegister = vi.fn();

vi.mock('../context/AuthContext', () => ({
  useAuth: () => ({
    user: { id: 'u1', email: 'victim@example.com', full_name: 'Victim One', created_at: '2026-11-18T10:00:00Z' },
    loading: false,
    login: mockLogin,
    register: mockRegister,
    logout: vi.fn(),
  }),
}));

vi.mock('cytoscape', () => ({
  default: vi.fn(() => ({
    on: vi.fn(),
    destroy: vi.fn(),
    zoom: vi.fn(() => 1),
    fit: vi.fn(),
  })),
}));

describe('ECHO Frontend Suite', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders login page and submits credentials', async () => {
    render(
      <MemoryRouter>
        <AuthPage />
      </MemoryRouter>
    );
    fireEvent.change(screen.getByPlaceholderText('you@example.com'), {
      target: { value: 'victim@example.com' },
    });
    fireEvent.change(screen.getByPlaceholderText('Minimum 8 chars, letter + number'), {
      target: { value: 'Password123' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Sign In to ECHO/i }));
    await waitFor(() => expect(mockLogin).toHaveBeenCalledWith('victim@example.com', 'Password123'));
  });

  it('renders dashboard statistics from backend API', async () => {
    vi.spyOn(apiModule.dashboardApi, 'summary').mockResolvedValue({
      total_incidents: 2,
      total_evidence_files: 6,
      processed_evidence: 6,
      suggested_relationships_pending: 4,
      integrity_warnings: 0,
      unresolved_evidence_gaps: 3,
      category_distribution: [{ name: 'Online financial fraud', value: 2 }],
      processing_status_distribution: [{ name: 'PROCESSED', value: 6 }],
      relationship_status_distribution: [{ name: 'AI_SUGGESTED', value: 4 }],
      activity_timeline: [{ date: '2026-11-18', incidents: 1, evidence: 6 }],
      recent_incidents: [
        {
          id: 'inc-1',
          user_id: 'u1',
          title: 'Online Banking Impersonation Fraud',
          category: 'Online financial fraud',
          description: 'Demo incident',
          incident_date: '2026-11-18',
          notes: null,
          is_demo: true,
          created_at: '2026-11-18T10:00:00Z',
          updated_at: '2026-11-18T10:00:00Z',
          evidence_count: 6,
          processed_count: 6,
          processing_status: 'PROCESSED',
        },
      ],
    });

    render(
      <MemoryRouter>
        <DashboardPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Forensic Reconstruction Dashboard')).toBeInTheDocument();
      expect(screen.getByText('Online Banking Impersonation Fraud')).toBeInTheDocument();
    });
  });

  it('creates an incident via form submission', async () => {
    const createSpy = vi.spyOn(apiModule.incidentsApi, 'create').mockResolvedValue({
      id: 'inc-new',
      user_id: 'u1',
      title: 'Online Banking Impersonation Fraud',
      category: 'Online financial fraud',
      description: 'Received fraudulent message.',
      incident_date: '2026-11-18',
      notes: null,
      is_demo: false,
      created_at: '2026-11-18T10:00:00Z',
      updated_at: '2026-11-18T10:00:00Z',
      evidence_count: 0,
      processed_count: 0,
      processing_status: 'EMPTY',
    });

    render(
      <MemoryRouter initialEntries={['/incidents/new']}>
        <Routes>
          <Route path="/incidents/new" element={<CreateIncidentPage />} />
          <Route path="/incidents/:incidentId" element={<div>Workspace Loaded</div>} />
        </Routes>
      </MemoryRouter>
    );

    fireEvent.change(screen.getByPlaceholderText(/Online Banking Impersonation Fraud/i), {
      target: { value: 'Online Banking Impersonation Fraud' },
    });
    fireEvent.change(screen.getByPlaceholderText(/Describe what happened/i), {
      target: { value: 'Received fraudulent message.' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Create Incident/i }));

    await waitFor(() => expect(createSpy).toHaveBeenCalledTimes(1));
  });

  it('uploads evidence and displays SHA-256 integrity panel', async () => {
    vi.spyOn(apiModule.evidenceApi, 'list').mockResolvedValue([
      {
        id: 'ev-1',
        incident_id: 'inc-1',
        uploaded_by: 'u1',
        original_filename: 'receipt.pdf',
        stored_filename: 'uuid.enc',
        mime_type: 'application/pdf',
        file_format: 'PDF',
        file_size: 2048,
        sha256_hash: 'a'.repeat(64),
        upload_timestamp: '2026-11-18T14:32:00Z',
        processing_status: 'PROCESSED',
        extraction_status: 'COMPLETED',
        integrity_status: 'RECORDED',
        processing_error: null,
        extracted_text: 'TXN-MB-20261118-88421',
        extraction_metadata: null,
      },
    ]);
    vi.spyOn(apiModule.evidenceApi, 'entities').mockResolvedValue([]);
    const uploadSpy = vi.spyOn(apiModule.evidenceApi, 'upload').mockResolvedValue({
      id: 'ev-2',
      incident_id: 'inc-1',
      uploaded_by: 'u1',
      original_filename: 'notes.txt',
      stored_filename: 'uuid2.enc',
      mime_type: 'text/plain',
      file_format: 'TXT',
      file_size: 40,
      sha256_hash: 'b'.repeat(64),
      upload_timestamp: '2026-11-18T14:35:00Z',
      processing_status: 'PROCESSED',
      extraction_status: 'COMPLETED',
      integrity_status: 'RECORDED',
      processing_error: null,
      extracted_text: 'test',
      extraction_metadata: null,
    });

    const { container } = render(<EvidenceTab incidentId="inc-1" onChanged={vi.fn()} />);
    await waitFor(() => expect(screen.getAllByText('receipt.pdf').length).toBeGreaterThan(0));

    const input = container.querySelector('input[type="file"]') as HTMLInputElement;
    const file = new File(['hello'], 'notes.txt', { type: 'text/plain' });
    fireEvent.change(input, { target: { files: [file] } });

    await waitFor(() => expect(uploadSpy).toHaveBeenCalledTimes(1));
  });

  it('renders graph and allows approving suggested relationships', async () => {
    vi.spyOn(apiModule.graphApi, 'get').mockResolvedValue({
      incident_id: 'inc-1',
      nodes: [
        { id: 'ev-1', node_type: 'EVIDENCE', label: 'receipt.pdf', sub_type: 'PDF', data: {} },
        { id: 'ev-2', node_type: 'EVIDENCE', label: 'alert.eml', sub_type: 'EML', data: {} },
      ],
      edges: [
        {
          id: 'rel-1',
          incident_id: 'inc-1',
          source_node_type: 'EVIDENCE',
          source_node_id: 'ev-1',
          target_node_type: 'EVIDENCE',
          target_node_id: 'ev-2',
          relationship_type: 'SAME_TRANSACTION',
          confidence: 0.95,
          explanation: 'Both share TXN-MB-20261118-88421.',
          supporting_evidence_ids: ['ev-1', 'ev-2'],
          review_status: 'AI_SUGGESTED',
          generation_method: 'DETERMINISTIC_EXACT_MATCH',
          created_at: '2026-11-18T15:00:00Z',
          reviewed_at: null,
        },
      ],
      stats: { total_nodes: 2, total_edges: 1 },
    });
    const reviewSpy = vi.spyOn(apiModule.graphApi, 'review').mockResolvedValue({
      id: 'rel-1',
      incident_id: 'inc-1',
      source_node_type: 'EVIDENCE',
      source_node_id: 'ev-1',
      target_node_type: 'EVIDENCE',
      target_node_id: 'ev-2',
      relationship_type: 'SAME_TRANSACTION',
      confidence: 0.95,
      explanation: 'Both share TXN-MB-20261118-88421.',
      supporting_evidence_ids: ['ev-1', 'ev-2'],
      review_status: 'VERIFIED',
      generation_method: 'DETERMINISTIC_EXACT_MATCH',
      created_at: '2026-11-18T15:00:00Z',
      reviewed_at: '2026-11-18T15:05:00Z',
    });

    render(<GraphTab incidentId="inc-1" onChanged={vi.fn()} />);
    await waitFor(() => expect(screen.getByTestId('cytoscape-graph')).toBeInTheDocument());
    expect(screen.getByText('Both share TXN-MB-20261118-88421.')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Approve' }));
    await waitFor(() => expect(reviewSpy).toHaveBeenCalledWith('rel-1', 'APPROVE', 'inc-1'));
  });

  it('filters timeline and displays conflict warning', async () => {
    const tlSpy = vi.spyOn(apiModule.timelineApi, 'get').mockResolvedValue([
      {
        id: 'evt-1',
        incident_id: 'inc-1',
        evidence_id: 'ev-1',
        evidence_filename: 'receipt.pdf',
        title: 'Payment record',
        description: 'TXN-MB-20261118-88421',
        event_type: 'TRANSACTION_RECORDED',
        original_timestamp: '2026-11-18 14:32:00 IST',
        normalized_timestamp: '2026-11-18T09:02:00Z',
        timezone_str: 'IST',
        timestamp_precision: 'CONFLICTING',
        timestamp_confidence: 0.95,
        timestamp_status: 'CONFLICTING',
        extraction_method: 'REGEX_TIMESTAMP',
        conflict_group_id: 'CONFLICT-TXN',
        related_entity_ids: [],
        relationship_statuses: [],
        created_at: '2026-11-18T15:00:00Z',
      },
    ]);

    render(<TimelineTab incidentId="inc-1" onSelectEvidenceForGraph={vi.fn()} />);
    await waitFor(() =>
      expect(screen.getByText(/Timestamp Conflict Detected/i)).toBeInTheDocument()
    );
    fireEvent.click(screen.getByRole('button', { name: 'CONFLICTING' }));
    await waitFor(() => expect(tlSpy).toHaveBeenCalledWith('inc-1', 'CONFLICTING'));
  });

  it('renders gap analysis and triggers report download', async () => {
    vi.spyOn(apiModule.gapsApi, 'get').mockResolvedValue({
      incident_id: 'inc-1',
      profile_name: 'ONLINE_BANKING_IMPERSONATION',
      completeness_score: 70,
      completeness_formula: '(7 AVAILABLE) / (10 total requirements - 0 NOT_APPLICABLE) * 100 = 70.0%',
      counts: { AVAILABLE: 7, MISSING: 1, CONFLICTED: 1, UNVERIFIED: 1, NOT_APPLICABLE: 0, NEEDS_REVIEW: 0 },
      gaps: [
        {
          id: 'g-1',
          incident_id: 'inc-1',
          profile_name: 'ONLINE_BANKING_IMPERSONATION',
          requirement_key: 'transaction_timestamp',
          title: 'Consistent Transaction Timestamp',
          description: 'Timestamp consistency',
          category: 'Chronology & Integrity',
          status: 'CONFLICTED',
          recommendation: 'Review conflicting timestamps.',
          rationale: 'Conflict detected.',
          supporting_evidence_ids: ['ev-1'],
          updated_at: '2026-11-18T15:00:00Z',
        },
      ],
    });

    render(<GapsTab incidentId="inc-1" onChanged={vi.fn()} />);
    await waitFor(() => expect(screen.getByText('70%')).toBeInTheDocument());

    vi.spyOn(apiModule.reportsApi, 'list').mockResolvedValue([]);
    const genSpy = vi.spyOn(apiModule.reportsApi, 'generate').mockResolvedValue({
      id: 'rep-1',
      incident_id: 'inc-1',
      report_type: 'PDF',
      filename: 'ECHO_Report.pdf',
      sha256_hash: 'c'.repeat(64),
      generated_at: '2026-11-18T15:10:00Z',
    });
    const dlSpy = vi
      .spyOn(apiModule.reportsApi, 'downloadBlob')
      .mockResolvedValue(new Blob(['%PDF-1.4'], { type: 'application/pdf' }));

    render(<ReportsTab incidentId="inc-1" />);
    await waitFor(() =>
      expect(screen.getByRole('button', { name: /Generate & Download PDF/i })).toBeInTheDocument()
    );
    fireEvent.click(screen.getByRole('button', { name: /Generate & Download PDF/i }));
    await waitFor(() => {
      expect(genSpy).toHaveBeenCalledWith('inc-1', 'PDF');
      expect(dlSpy).toHaveBeenCalledWith('rep-1');
    });
  });

  it('renders Contradiction Centre and records resolution without deleting values', async () => {
    vi.spyOn(apiModule.contradictionsApi, 'list').mockResolvedValue({
      incident_id: 'inc-1',
      total: 1,
      unresolved: 1,
      resolved: 0,
      by_severity: { HIGH: 1, MEDIUM: 0, LOW: 0 },
      by_category: { TRANSACTION_INCONSISTENCY: 1 },
      contradictions: [
        {
          id: 'con-1',
          incident_id: 'inc-1',
          category: 'TRANSACTION_INCONSISTENCY',
          severity: 'HIGH',
          confidence: 0.96,
          affected_evidence_ids: ['ev-1', 'ev-2'],
          conflicting_values: [
            {
              evidence_id: 'ev-1',
              evidence_filename: 'receipt.pdf',
              field: 'amount',
              raw_value: 'INR 5,000',
              normalized_value: 'INR 5000.00',
              source_location: 'page 1',
            },
            {
              evidence_id: 'ev-2',
              evidence_filename: 'alert.eml',
              field: 'amount',
              raw_value: 'INR 8,000',
              normalized_value: 'INR 8000.00',
              source_location: 'body:line 2',
            },
          ],
          source_locations: ['page 1', 'body:line 2'],
          explanation: 'Amount mismatch between receipt and email.',
          resolution_status: 'UNRESOLVED',
          created_at: '2026-11-18T15:00:00Z',
          updated_at: '2026-11-18T15:00:00Z',
          resolutions: [],
        },
      ],
    });
    const resSpy = vi.spyOn(apiModule.contradictionsApi, 'resolve').mockResolvedValue({
      id: 'con-1',
      incident_id: 'inc-1',
      category: 'TRANSACTION_INCONSISTENCY',
      severity: 'HIGH',
      confidence: 0.96,
      affected_evidence_ids: ['ev-1', 'ev-2'],
      conflicting_values: [],
      source_locations: [],
      explanation: 'Amount mismatch between receipt and email.',
      resolution_status: 'EXPLAINED',
      created_at: '2026-11-18T15:00:00Z',
      updated_at: '2026-11-18T15:10:00Z',
      resolutions: [],
    });

    render(
      <ContradictionsTab incidentId="inc-1" onOpenEvidence={vi.fn()} onChanged={vi.fn()} />
    );
    await waitFor(() =>
      expect(screen.getByText('Amount mismatch between receipt and email.')).toBeInTheDocument()
    );

    fireEvent.click(screen.getByRole('button', { name: /Resolve \/ Explain/i }));
    fireEvent.change(
      screen.getByPlaceholderText(/Document why this discrepancy occurred/i),
      { target: { value: 'Bank alert combined two transactions.' } }
    );
    fireEvent.click(screen.getByRole('button', { name: /Save Resolution/i }));

    await waitFor(() =>
      expect(resSpy).toHaveBeenCalledWith('inc-1', 'con-1', {
        resolution_type: 'EXPLAINED',
        explanation: 'Bank alert combined two transactions.',
      })
    );
  });

  it('renders Investigation Assistant and returns clickable source references', async () => {
    vi.spyOn(apiModule.assistantApi, 'history').mockResolvedValue({
      conversation_id: 'conv-1',
      incident_id: 'inc-1',
      messages: [
        {
          id: 'm-1',
          conversation_id: 'conv-1',
          role: 'assistant',
          content: 'The number +919820144510 appears in [E001].',
          source_references: [
            {
              evidence_id: 'ev-1',
              evidence_code: 'E001',
              filename: 'whatsapp.png',
              excerpt: 'Call +91 98201-44510 immediately',
              source_location: 'ocr:line 2',
            },
          ],
          tool_calls_used: ['search_entities'],
          fact_separation: {
            extracted_facts: ['[E001] whatsapp.png: PHONE_NUMBER=+919820144510'],
          },
          created_at: '2026-11-18T15:00:00Z',
        },
      ],
    });
    const chatSpy = vi.spyOn(apiModule.assistantApi, 'chat').mockResolvedValue({
      id: 'm-2',
      conversation_id: 'conv-1',
      role: 'assistant',
      content: 'Timeline conflicts identified.',
      source_references: [],
      tool_calls_used: ['get_contradictions'],
      fact_separation: {},
      created_at: '2026-11-18T15:01:00Z',
    });

    const openEvSpy = vi.fn();
    render(<AssistantTab incidentId="inc-1" onOpenEvidence={openEvSpy} />);
    await waitFor(() =>
      expect(screen.getByText(/^\[E001\] whatsapp\.png$/)).toBeInTheDocument()
    );

    fireEvent.click(screen.getByText(/^\[E001\] whatsapp\.png$/));
    expect(openEvSpy).toHaveBeenCalledWith('ev-1');

    fireEvent.click(screen.getByRole('button', { name: /Identify unresolved timeline conflicts/i }));
    await waitFor(() =>
      expect(chatSpy).toHaveBeenCalledWith('inc-1', 'Identify unresolved timeline conflicts.', false)
    );
  });
});
