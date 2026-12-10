/**
 * NeuroProctor Central AI Service
 * Connects frontend to NeuroProctor AI Orchestrator, Session Intelligence, and RAG endpoints.
 */

export interface AIChatMessage {
  role: 'user' | 'assistant' | 'system';
  content: string;
}

export interface Citation {
  doc_id: string;
  title: string;
  category: string;
  scope: string;
  chunk_index: number;
  snippet: string;
  relevance_score: number;
}

export interface EventCitation {
  event_code: string;
  category: string;
  severity: string;
  timestamp_offset_seconds: number;
  wall_clock_time: string;
  timecode: string;
  confidence: number;
  description: string;
  evidence_frame_url?: string;
  video_segment_index: number;
}

export interface AIChatResponse {
  answer: string;
  intent: string;
  model_used: string;
  routing_reason: string;
  context_scope?: 'system_wide' | 'session_specific';
  citations: Citation[];
  event_citations: EventCitation[];
  session_code?: string;
  suggested_followups: string[];
  is_grounded: boolean;
  latency_ms: number;
  dual_rag_mode?: string;
  dual_rag_sources?: string[];
}

export interface AIDiagnostics {
  status: string;
  device?: string;
  api_key_configured: boolean;
  api_key_preview: string;
  chat_model: string;
  reasoning_model: string;
  router_model: string;
  embedding_model: string;
  streaming_enabled: boolean;
  model_routing_enabled: boolean;
  tests: Record<string, any>;
  metrics: {
    total_requests: number;
    successful_requests: number;
    failed_requests: number;
    p50_latency_ms: number;
    p95_latency_ms: number;
    avg_ttft_ms: number;
    total_prompt_tokens: number;
    total_candidate_tokens: number;
    estimated_cost_usd: number;
  };
}

export interface LMSConfig {
  id: string;
  institution_id: string;
  provider: 'CANVAS' | 'MOODLE' | 'BLACKBOARD' | 'BRIGHTSPACE';
  display_name: string;
  issuer_url: string;
  client_id: string;
  api_base_url: string;
  is_active: boolean;
  is_demo_sandbox: boolean;
  last_sync_at?: string;
}

export interface LMSSyncResult {
  provider: string;
  status: string;
  synced_courses_count: number;
  synced_students_count: number;
  synced_enrollments_count: number;
  synced_exams_count: number;
  sync_duration_ms: number;
  sync_timestamp: string;
  errors: string[];
}

export interface DemoStats {
  students: number;
  invigilators: number;
  admins: number;
  courses: number;
  exams: number;
  sessions: number;
  events: number;
  reports: number;
  knowledge_docs: number;
}

const BASE_URL = '/api/v1/ai';

export async function chatWithAI(
  message: string,
  history: AIChatMessage[] = [],
  sessionCode?: string,
  role: string = 'invigilator',
  scope?: 'system_wide' | 'session_specific',
  invigilatorId?: string
): Promise<AIChatResponse> {
  const res = await fetch(`${BASE_URL}/chat?role=${encodeURIComponent(role)}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    credentials: 'include',
    body: JSON.stringify({
      message,
      conversation_history: history,
      session_code: sessionCode || undefined,
      scope: scope,
      invigilator_id: invigilatorId,
    }),
  });
  if (!res.ok) {
    let errDetail = res.statusText;
    try {
      const errJson = await res.json();
      if (errJson?.message) errDetail = errJson.message;
    } catch {}
    throw new Error(errDetail || `AI Chat request failed (${res.status})`);
  }
  return res.json();
}

export async function getAIDiagnostics(): Promise<AIDiagnostics> {
  const res = await fetch(`${BASE_URL}/diagnostics`, {
    credentials: 'include',
  });
  if (!res.ok) {
    throw new Error(`Diagnostics request failed: ${res.statusText}`);
  }
  return res.json();
}

export async function askSessionAI(
  question: string,
  sessionCode?: string,
  role: string = 'invigilator'
) {
  const res = await fetch(`${BASE_URL}/session-qa?role=${encodeURIComponent(role)}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    credentials: 'include',
    body: JSON.stringify({
      question,
      session_code: sessionCode || undefined,
    }),
  });
  if (!res.ok) {
    throw new Error(`Session QA request failed: ${res.statusText}`);
  }
  return res.json();
}

export async function generate15PointReport(sessionCode?: string) {
  const q = sessionCode ? `?session_code=${encodeURIComponent(sessionCode)}` : '';
  const res = await fetch(`${BASE_URL}/reports/generate${q}`, {
    method: 'POST',
    credentials: 'include',
  });
  if (!res.ok) {
    throw new Error(`Report generation failed: ${res.statusText}`);
  }
  return res.json();
}

export async function generateExaminationSessionSummary(sessionCode?: string) {
  const q = sessionCode ? `?session_code=${encodeURIComponent(sessionCode)}` : '';
  const res = await fetch(`${BASE_URL}/reports/session-summary${q}`, {
    method: 'POST',
    credentials: 'include',
  });
  if (!res.ok) {
    throw new Error(`Session summary report failed: ${res.statusText}`);
  }
  return res.json();
}

export async function generateStudentActivitySummary(sessionCode?: string) {
  const q = sessionCode ? `?session_code=${encodeURIComponent(sessionCode)}` : '';
  const res = await fetch(`${BASE_URL}/reports/student-activity${q}`, {
    method: 'POST',
    credentials: 'include',
  });
  if (!res.ok) {
    throw new Error(`Student activity summary failed: ${res.statusText}`);
  }
  return res.json();
}

export async function generateSuspiciousIncidentSummary(sessionCode?: string) {
  const q = sessionCode ? `?session_code=${encodeURIComponent(sessionCode)}` : '';
  const res = await fetch(`${BASE_URL}/reports/suspicious-incidents${q}`, {
    method: 'POST',
    credentials: 'include',
  });
  if (!res.ok) {
    throw new Error(`Suspicious incident summary failed: ${res.statusText}`);
  }
  return res.json();
}

export async function generateAlertTimelineSummary(sessionCode?: string) {
  const q = sessionCode ? `?session_code=${encodeURIComponent(sessionCode)}` : '';
  const res = await fetch(`${BASE_URL}/reports/alert-timeline${q}`, {
    method: 'POST',
    credentials: 'include',
  });
  if (!res.ok) {
    throw new Error(`Alert timeline summary failed: ${res.statusText}`);
  }
  return res.json();
}

export async function generateInstitutionAdminSummary(institutionId?: string) {
  const url = institutionId
    ? `${BASE_URL}/reports/institution-summary?institution_id=${encodeURIComponent(institutionId)}`
    : `${BASE_URL}/reports/institution-summary`;
  const res = await fetch(url, {
    credentials: 'include',
  });
  if (!res.ok) {
    throw new Error(`Institution admin summary failed: ${res.statusText}`);
  }
  return res.json();
}

export async function executeAITool(actionName: string, params: Record<string, any> = {}, role: string = 'invigilator') {
  const res = await fetch(`${BASE_URL}/tools/execute?role=${encodeURIComponent(role)}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ action_name: actionName, params }),
  });
  if (!res.ok) {
    throw new Error(`Tool execution failed: ${res.statusText}`);
  }
  return res.json();
}

export async function getAIToolsCatalog(role: string = 'invigilator') {
  const res = await fetch(`${BASE_URL}/tools/catalog?role=${encodeURIComponent(role)}`);
  if (!res.ok) {
    throw new Error(`Tool catalog request failed: ${res.statusText}`);
  }
  return res.json();
}

export function getReportCSVUrl(sessionCode: string = 'SESS-2026-001'): string {
  return `${BASE_URL}/reports/${encodeURIComponent(sessionCode)}/csv`;
}

export async function compareSessions(sessionCodes: string[]) {
  const res = await fetch(`${BASE_URL}/reports/compare`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(sessionCodes),
  });
  if (!res.ok) {
    throw new Error(`Session comparison failed: ${res.statusText}`);
  }
  return res.json();
}

export async function listLMSConfigs(): Promise<LMSConfig[]> {
  const res = await fetch(`${BASE_URL}/lms/configs`);
  if (!res.ok) {
    throw new Error(`Failed to fetch LMS configs: ${res.statusText}`);
  }
  return res.json();
}

export async function triggerLMSSync(configId: string): Promise<LMSSyncResult> {
  const res = await fetch(`${BASE_URL}/lms/sync/${configId}`, {
    method: 'POST',
  });
  if (!res.ok) {
    throw new Error(`LMS sync failed: ${res.statusText}`);
  }
  return res.json();
}

export async function getDemoStats(): Promise<DemoStats> {
  const res = await fetch('/api/v1/demo/stats');
  if (!res.ok) {
    throw new Error(`Failed to fetch demo stats: ${res.statusText}`);
  }
  return res.json();
}

export async function resetDemoUniversity(): Promise<{ status: string; message: string; stats: DemoStats }> {
  const res = await fetch('/api/v1/demo/reset', {
    method: 'POST',
  });
  if (!res.ok) {
    throw new Error(`Failed to reset Demo University: ${res.statusText}`);
  }
  return res.json();
}
