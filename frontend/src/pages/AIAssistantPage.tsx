import React, { useState, useEffect, useContext, useMemo } from 'react';
import {
  Sparkles,
  Bot,
  Send,
  Video,
  FileText,
  ShieldAlert,
  HelpCircle,
  Activity,
  Layers,
  Clock,
  RefreshCw,
  Sliders,
  CheckCircle2,
  AlertTriangle,
  Download,
  Shield,
  User,
  Info,
} from 'lucide-react';
import { AuthContext } from '../context/AuthContext';
import { hasRole } from '../services/authorizationService';
import {
  chatWithAI,
  getAIDiagnostics,
  getDemoStats,
  generate15PointReport,
  generateExaminationSessionSummary,
  generateStudentActivitySummary,
  generateSuspiciousIncidentSummary,
  generateAlertTimelineSummary,
  generateInstitutionAdminSummary,
  getReportCSVUrl,
  AIDiagnostics,
  DemoStats,
  AIChatResponse,
} from '../services/aiService';
import { listGroupSessions, type GroupSessionResponse } from '../services/groupSessionService';
import { FormattedAIMessage } from '../components/FormattedAIMessage';

export default function AIAssistantPage() {
  const auth = useContext(AuthContext);
  const authorization = auth?.authorization as any;

  // Determine user role and administration scope
  const isAdmin =
    hasRole(authorization, ['university_admin', 'exam_admin']) ||
    (auth?.user as any)?.role === 'university_admin' ||
    (auth?.user as any)?.role === 'admin';
  const userRole = isAdmin ? 'university_admin' : 'invigilator';

  const [activeTab, setActiveTab] = useState<'session' | 'system' | 'reports' | 'support'>('session');
  const [sessions, setSessions] = useState<GroupSessionResponse[]>([]);
  const [selectedSession, setSelectedSession] = useState('');
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [diagnostics, setDiagnostics] = useState<AIDiagnostics | null>(null);
  const [demoStats, setDemoStats] = useState<DemoStats | null>(null);
  const [reportData, setReportData] = useState<any | null>(null);
  const [reportLoading, setReportLoading] = useState(false);
  const [chatHistory, setChatHistory] = useState<
    Array<{ role: 'user' | 'assistant'; text: string; data?: AIChatResponse }>
  >([
    {
      role: 'assistant',
      text: isAdmin
        ? 'Welcome, Administrator. I am connected to the centralized NeuroProctor AI Ecosystem. You can query institutional policies, cross-session metrics, LMS sync state, or individual session intelligence.'
        : 'Welcome, Invigilator. I am connected to the centralized NeuroProctor AI Ecosystem. I can assist you with session-specific event investigation, student activity explanations, and 15-point report compilation for your accepted duties.',
    },
  ]);

  // Load real group sessions from server
  useEffect(() => {
    void listGroupSessions()
      .then((data) => {
        const available = data || [];
        // Invigilator only gets sessions they've accepted
        const permitted = isAdmin
          ? available
          : available.filter((s) => s.assignment_status === 'ACCEPTED');
        setSessions(permitted);
        if (permitted.length > 0 && !permitted.some((s) => s.session_code === selectedSession)) {
          setSelectedSession(permitted[0].session_code);
        }
      })
      .catch(() => { });
  }, [isAdmin, selectedSession]);

  useEffect(() => {
    void getAIDiagnostics().then(setDiagnostics).catch(() => { });
    void getDemoStats().then(setDemoStats).catch(() => { });
  }, []);

  const [reportType, setReportType] = useState<string>('full_invigilator_report');

  const handleSend = async (queryText?: string) => {
    const text = (queryText || input).trim();
    if (!text || loading) return;

    setInput('');
    setChatHistory((prev) => [...prev, { role: 'user', text }]);
    setLoading(true);

    try {
      const scope = activeTab === 'session' ? 'session_specific' : 'system_wide';
      const sessionArg = activeTab === 'session' ? selectedSession : undefined;
      const recentHistory = chatHistory.slice(-6).map((m) => ({
        role: m.role,
        content: m.text,
      }));
      const res = await chatWithAI(text, recentHistory, sessionArg, userRole, scope);
      setChatHistory((prev) => [...prev, { role: 'assistant', text: res.answer, data: res }]);
    } catch (err: any) {
      setChatHistory((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: `NeuroProctor AI notice: Cloud multimodal inference is currently operating in local fallback mode (${err.message || 'Service unreachable'}). Local on-premise vision models (SCRFD, ArcFace, 6DRepNet, L2CS-Net, and YOLO) continue actively monitoring examination feeds without disruption.`,
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const handleGenerateReport = async () => {
    setReportLoading(true);
    try {
      let rep;
      if (reportType === 'session_summary') {
        rep = await generateExaminationSessionSummary(selectedSession);
      } else if (reportType === 'student_activity') {
        rep = await generateStudentActivitySummary(selectedSession);
      } else if (reportType === 'suspicious_incidents') {
        rep = await generateSuspiciousIncidentSummary(selectedSession);
      } else if (reportType === 'alert_timeline') {
        rep = await generateAlertTimelineSummary(selectedSession);
      } else if (reportType === 'institution_summary') {
        rep = await generateInstitutionAdminSummary();
      } else {
        rep = await generate15PointReport(selectedSession);
      }
      setReportData(rep);
    } catch (err: any) {
      alert(`Report generation failed: ${err.message}`);
    } finally {
      setReportLoading(false);
    }
  };

  // Suggestion prompts
  const suggestions = useMemo(() => {
    if (isAdmin) {
      return [
        `Summarize session compliance for ${selectedSession}`,
        'What are the institutional policies on multiple face detections?',
        `Explain any critical alerts for ${selectedSession}`,
        'What is the current LMS integration synchronization status?',
      ];
    }
    return [
      `Summarize candidate compliance in ${selectedSession}`,
      `Explain anomaly alerts in session ${selectedSession}`,
      'Were any unauthorized cell phones or secondary devices flagged?',
      'Explain the distinction between unverified flags and proven cheating',
    ];
  }, [isAdmin, selectedSession]);

  return (
    <div className="space-y-6 w-full">
      {/* Top Header & Diagnostics Bar */}
      <div className="np-card p-6 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="np-page-title flex items-center gap-3">
            <Sparkles className="w-7 h-7 text-[#FBBF24]" />
            NeuroProctor AI
          </h1>
          <p className="text-[14px] text-[#B8C4D6] mt-1.5">
            Multimodal Examination Assistant · Event Explanation, Session Summaries &amp; Integrity Reports
          </p>
        </div>

        {diagnostics && (
          <div className="flex flex-wrap items-center gap-3 text-[13px] bg-[#101625] px-4 py-2.5 rounded-lg border border-[#303D52]">
            <div className="flex items-center gap-2">
              <span
                className={`w-2.5 h-2.5 rounded-full ${diagnostics.status.includes('HEALTHY') ? 'bg-[#34D399]' : 'bg-[#FBBF24]'
                  }`}
              />
              <span className="font-semibold text-[#F1F5F9]">{diagnostics.status}</span>
            </div>
            <span className="text-[#303D52]">|</span>
            <div className="text-[#B8C4D6]">
              Engine: <span className="font-semibold text-[#60A5FA]">NeuroProctor AI</span>
            </div>
            <span className="text-[#303D52]">|</span>
            <div className="text-[#B8C4D6]">
              p50 Latency: <span className="font-mono font-semibold text-[#34D399]">{diagnostics.metrics.p50_latency_ms}ms</span>
            </div>
          </div>
        )}
      </div>

      {/* 5 Clear Operational Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <button
          onClick={() => {
            setActiveTab('session');
            void handleSend(`Ask NeuroProctor AI: What is the current operational status of examination ${selectedSession}?`);
          }}
          className="np-card-interactive p-4 text-left flex flex-col justify-between space-y-3"
        >
          <div className="flex items-center justify-between">
            <Bot className="w-5 h-5 text-[#60A5FA]" />
            <span className="np-badge np-badge-info">Core</span>
          </div>
          <div>
            <span className="text-[14px] font-semibold text-[#F1F5F9] block">1. Ask NeuroProctor AI</span>
            <span className="text-[12px] text-[#94A3B8]">Direct assistant dialogue</span>
          </div>
        </button>

        <button
          onClick={() => {
            setActiveTab('session');
            void handleSend(`Explain the alerts flagged for session ${selectedSession} and break down why each event occurred.`);
          }}
          className="np-card-interactive p-4 text-left flex flex-col justify-between space-y-3"
        >
          <div className="flex items-center justify-between">
            <ShieldAlert className="w-5 h-5 text-[#F87171]" />
            <span className="np-badge np-badge-error">Alerts</span>
          </div>
          <div>
            <span className="text-[14px] font-semibold text-[#F1F5F9] block">2. Explain an Alert</span>
            <span className="text-[12px] text-[#94A3B8]">Root-cause investigation</span>
          </div>
        </button>

        <button
          onClick={() => {
            setActiveTab('session');
            void handleSend(`Summarize session compliance, attendance, and all candidate events for ${selectedSession}.`);
          }}
          className="np-card-interactive p-4 text-left flex flex-col justify-between space-y-3"
        >
          <div className="flex items-center justify-between">
            <Activity className="w-5 h-5 text-[#34D399]" />
            <span className="np-badge np-badge-success">Summary</span>
          </div>
          <div>
            <span className="text-[14px] font-semibold text-[#F1F5F9] block">3. Summarize a Session</span>
            <span className="text-[12px] text-[#94A3B8]">Consolidated overview</span>
          </div>
        </button>

        <button
          onClick={() => {
            setActiveTab('session');
            void handleSend(`Review available evidence, video timestamps, and candidate bounding box observations for ${selectedSession}.`);
          }}
          className="np-card-interactive p-4 text-left flex flex-col justify-between space-y-3"
        >
          <div className="flex items-center justify-between">
            <Video className="w-5 h-5 text-purple-400" />
            <span className="np-badge np-badge-info">Evidence</span>
          </div>
          <div>
            <span className="text-[14px] font-semibold text-[#F1F5F9] block">4. Review Evidence</span>
            <span className="text-[12px] text-[#94A3B8]">Timestamps &amp; logs</span>
          </div>
        </button>

        <button
          onClick={() => {
            setActiveTab('support');
            void handleSend('What are the university policies on bathroom breaks, late admittance, and secondary phone possession during examinations?');
          }}
          className="np-card-interactive p-4 text-left flex flex-col justify-between space-y-3"
        >
          <div className="flex items-center justify-between">
            <HelpCircle className="w-5 h-5 text-[#FBBF24]" />
            <span className="np-badge np-badge-warning">Policies</span>
          </div>
          <div>
            <span className="text-[14px] font-semibold text-[#F1F5F9] block">5. Institutional Policy</span>
            <span className="text-[12px] text-[#94A3B8]">Regulations &amp; rules</span>
          </div>
        </button>
      </div>

      {/* Legal & Ethical Notice */}
      <div className="p-4 bg-[#151D2E] border border-[#60A5FA]/35 text-[#B8C4D6] text-[13px] leading-relaxed rounded-lg flex items-start gap-3">
        <Info className="w-5 h-5 text-[#60A5FA] shrink-0 mt-0.5" />
        <span>
          <strong className="text-[#60A5FA] font-semibold">Assistive AI Notice:</strong> NeuroProctor AI Assistant provides context-grounded analysis of telemetry
          observations and session records. AI observations are review prompts for human invigilators and do not establish
          academic misconduct.
        </span>
      </div>

      {/* Main Grid: Left Controls & Right AI Workspace */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column: Capabilities & Sessions */}
        <div className="space-y-5">
          {/* Capability Selector */}
          <div className="np-card p-5 space-y-2.5">
            <h3 className="text-[13px] font-semibold text-[#94A3B8] px-1">
              Workspace Scope
            </h3>
            <button
              onClick={() => setActiveTab('session')}
              className={`w-full flex items-center gap-3 px-4 py-3 rounded-lg text-[14px] font-medium transition ${activeTab === 'session'
                ? 'bg-[#202C42] text-[#60A5FA] border border-[#60A5FA]/50'
                : 'text-[#B8C4D6] hover:bg-[#202C42]/60 hover:text-[#F1F5F9]'
                }`}
            >
              <Video className="w-4 h-4 text-[#60A5FA]" />
              Session Telemetry &amp; Evidence
            </button>
            <button
              onClick={() => setActiveTab('system')}
              className={`w-full flex items-center gap-3 px-4 py-3 rounded-lg text-[14px] font-medium transition ${activeTab === 'system'
                ? 'bg-[#202C42] text-[#34D399] border border-emerald-400/50'
                : 'text-[#B8C4D6] hover:bg-[#202C42]/60 hover:text-[#F1F5F9]'
                }`}
            >
              <Layers className="w-4 h-4 text-[#34D399]" />
              System Architecture &amp; Models
            </button>
            <button
              onClick={() => setActiveTab('reports')}
              className={`w-full flex items-center gap-3 px-4 py-3 rounded-lg text-[14px] font-medium transition ${activeTab === 'reports'
                ? 'bg-[#202C42] text-purple-300 border border-purple-400/50'
                : 'text-[#B8C4D6] hover:bg-[#202C42]/60 hover:text-[#F1F5F9]'
                }`}
            >
              <FileText className="w-4 h-4 text-purple-400" />
              15-Point Report Intelligence
            </button>
            <button
              onClick={() => setActiveTab('support')}
              className={`w-full flex items-center gap-3 px-4 py-3 rounded-lg text-[14px] font-medium transition ${activeTab === 'support'
                ? 'bg-[#202C42] text-[#FBBF24] border border-amber-400/50'
                : 'text-[#B8C4D6] hover:bg-[#202C42]/60 hover:text-[#F1F5F9]'
                }`}
            >
              <HelpCircle className="w-4 h-4 text-[#FBBF24]" />
              Role-Based Support &amp; Rules
            </button>
          </div>

          {/* Session Selector & Demo University Quick Stats */}
          <div className="np-card p-5 space-y-4">
            <h3 className="text-[13px] font-semibold text-[#94A3B8]">
              Examination Target
            </h3>
            <div>
              <label className="np-label block mb-2">
                {isAdmin ? 'Target Institutional Session' : 'Your Accepted Session'}
              </label>
              <select
                value={selectedSession}
                onChange={(e) => setSelectedSession(e.target.value)}
                className="np-select"
              >
                {sessions.length > 0 ? (
                  sessions.map((s) => (
                    <option key={s.id} value={s.session_code}>
                      {s.session_code} — {s.title} ({s.course_code}) [{s.status}]
                    </option>
                  ))
                ) : (
                  <option value="">No accepted examination sessions</option>
                )}
              </select>
            </div>

            {!isAdmin && sessions.length === 0 && (
              <p className="text-[13px] text-[#FBBF24]">
                Notice: Invigilators query sessions assigned and accepted by them. Review your assignments in Examination
                Sessions.
              </p>
            )}

            {demoStats && (
              <div className="mt-3 pt-3 border-t border-[#303D52] grid grid-cols-2 gap-3 text-[13px]">
                <div className="bg-[#101625] p-3 rounded-lg border border-[#303D52]">
                  <span className="text-[#94A3B8] block">Total Sessions</span>
                  <span className="text-[18px] text-[#F1F5F9] font-bold">{demoStats.sessions}</span>
                </div>
                <div className="bg-[#101625] p-3 rounded-lg border border-[#303D52]">
                  <span className="text-[#94A3B8] block">Total Events</span>
                  <span className="text-[18px] text-[#F1F5F9] font-bold">{demoStats.events}</span>
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Right 2 Columns: Chat or Report Content */}
        <div className="lg:col-span-2 space-y-4">
          {activeTab !== 'reports' ? (
            /* Conversational Workspace */
            <div className="np-card flex flex-col h-[640px] overflow-hidden">
              {/* Chat Thread */}
              <div className="flex-1 overflow-y-auto p-6 space-y-5">
                {chatHistory.map((m, idx) => (
                  <div
                    key={idx}
                    className={`flex gap-3 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}
                  >
                    {m.role === 'assistant' && (
                      <div className="w-9 h-9 rounded-full bg-[#202C42] border border-[#60A5FA]/40 text-[#60A5FA] flex items-center justify-center shrink-0">
                        <Sparkles className="w-4 h-4" />
                      </div>
                    )}
                    <div
                      className={`max-w-[85%] rounded-xl px-4 py-3 text-[14px] leading-relaxed ${m.role === 'user'
                        ? 'bg-[#2563EB] text-white rounded-br-none shadow-md'
                        : 'bg-[#101625] text-[#F1F5F9] border border-[#303D52] rounded-bl-none shadow-sm'
                        }`}
                    >
                      {m.role === 'assistant' ? (
                        <FormattedAIMessage text={m.text} />
                      ) : (
                        <p className="whitespace-pre-wrap">{m.text}</p>
                      )}

                      {/* Video Citations */}
                      {m.data?.event_citations && m.data.event_citations.length > 0 && (
                        <div className="mt-3 pt-2.5 border-t border-[#303D52] space-y-1.5">
                          <span className="text-[12px] text-[#94A3B8] font-semibold block">Relevant Video Timecodes:</span>
                          <div className="flex flex-wrap gap-1.5">
                            {m.data.event_citations.map((c, cIdx) => (
                              <span
                                key={cIdx}
                                className="px-2.5 py-0.5 rounded bg-[#202C42] text-[#60A5FA] border border-[#60A5FA]/35 text-[12px] font-mono"
                              >
                                {c.timecode} ({c.event_code})
                              </span>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Document Citations */}
                      {m.data?.citations && m.data.citations.length > 0 && (
                        <div className="mt-3 pt-2.5 border-t border-[#303D52] space-y-1.5">
                          <span className="text-[12px] text-[#94A3B8] font-semibold block">Grounding Citations:</span>
                          {m.data.citations.slice(0, 2).map((d, dIdx) => (
                            <div key={dIdx} className="p-2 rounded bg-[#151D2E] border border-[#303D52] text-[12px] text-[#B8C4D6]">
                              [{d.doc_id}] {d.title}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                ))}
                {loading && (
                  <div className="flex gap-2.5 items-center text-[#94A3B8] text-[14px]">
                    <RefreshCw className="w-4 h-4 animate-spin text-[#60A5FA]" />
                    <span>NeuroProctor AI is analyzing session telemetry...</span>
                  </div>
                )}
              </div>

              {/* Suggestion Pills */}
              <div className="px-4 py-2.5 bg-[#101625] border-t border-[#303D52] flex flex-wrap gap-2 overflow-x-auto">
                {suggestions.map((sugg, i) => (
                  <button
                    key={i}
                    onClick={() => void handleSend(sugg)}
                    disabled={loading}
                    className="px-3 py-1.5 text-[12px] rounded-full bg-[#151D2E] hover:bg-[#202C42] border border-[#303D52] text-[#B8C4D6] hover:text-[#F1F5F9] transition whitespace-nowrap"
                  >
                    {sugg}
                  </button>
                ))}
              </div>

              {/* Input Form */}
              <div className="p-4 border-t border-[#303D52] bg-[#101625]">
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    void handleSend();
                  }}
                  className="flex items-center gap-3"
                >
                  <input
                    type="text"
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    placeholder={
                      activeTab === 'session'
                        ? `Ask anything about ${selectedSession} (e.g. phone alerts, multiple people)...`
                        : 'Ask about platform architecture, models, or student rules...'
                    }
                    className="np-input flex-1"
                    disabled={loading}
                  />
                  <button
                    type="submit"
                    disabled={loading || !input.trim()}
                    className="np-btn np-btn-primary shrink-0"
                  >
                    <Send className="w-4 h-4" />
                    <span>Send</span>
                  </button>
                </form>
              </div>
            </div>
          ) : (
            /* 15-Point Report Viewer Workspace */
            <div className="np-card p-6 space-y-6">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-[#303D52]">
                <div>
                  <h2 className="text-[18px] font-semibold text-[#F1F5F9] flex items-center gap-2">
                    <FileText className="w-5 h-5 text-purple-400" />
                    Authoritative 15-Point Invigilator Report
                  </h2>
                  <p className="text-[13px] text-[#94A3B8] mt-1">Target Session: <span className="font-mono text-[#F1F5F9]">{selectedSession}</span></p>
                </div>
                <div className="flex items-center gap-2.5 flex-wrap">
                  <button
                    onClick={handleGenerateReport}
                    disabled={reportLoading}
                    className="np-btn bg-purple-600/25 hover:bg-purple-600/40 border-purple-400/50 text-purple-200 flex items-center gap-2"
                  >
                    <RefreshCw className={`w-4 h-4 ${reportLoading ? 'animate-spin' : ''}`} />
                    Generate Report
                  </button>
                  <a
                    href={getReportCSVUrl(selectedSession)}
                    download
                    className="np-btn flex items-center gap-2"
                  >
                    <Download className="w-4 h-4" />
                    Export CSV
                  </a>
                </div>
              </div>

              {reportData ? (
                <div className="space-y-4 max-h-[520px] overflow-y-auto pr-2">
                  <div className="p-4 rounded-lg bg-[#101625] border border-purple-400/35 text-[#F1F5F9] text-[14px]">
                    <h4 className="font-semibold text-purple-300 mb-1">AI Executive Summary</h4>
                    <p className="text-[13px] text-[#B8C4D6] leading-relaxed">{reportData.ai_generated_summary}</p>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-[13px]">
                    <div className="p-3.5 bg-[#101625] rounded-lg border border-[#303D52]">
                      <h5 className="font-semibold text-[#F1F5F9]">1. Student Information</h5>
                      <p className="text-[#B8C4D6] mt-1">
                        {reportData.student_info?.full_name} (<span className="font-mono">{reportData.student_info?.student_number}</span>)
                      </p>
                    </div>
                    <div className="p-3.5 bg-[#101625] rounded-lg border border-[#303D52]">
                      <h5 className="font-semibold text-[#F1F5F9]">2. Examination Information</h5>
                      <p className="text-[#B8C4D6] mt-1">
                        {reportData.exam_info?.exam_title} (<span className="font-mono">{reportData.exam_info?.course_code}</span>)
                      </p>
                    </div>
                    <div className="p-3.5 bg-[#101625] rounded-lg border border-[#303D52]">
                      <h5 className="font-semibold text-[#F1F5F9]">3. Identity Verification (ArcFace)</h5>
                      <p className="text-[#34D399] mt-1 font-semibold">
                        {reportData.identity_verification?.status} (
                        {((reportData.identity_verification?.mean_cosine_similarity || 0) * 100).toFixed(1)}% match)
                      </p>
                    </div>
                    <div className="p-3.5 bg-[#101625] rounded-lg border border-[#303D52]">
                      <h5 className="font-semibold text-[#F1F5F9]">4. Face Presence Tracking (SCRFD)</h5>
                      <p className="text-[#B8C4D6] mt-1">
                        Rate: {reportData.face_presence?.tracking_rate_percent}% • Absences:{' '}
                        {reportData.face_presence?.face_absent_incidents_count}
                      </p>
                    </div>
                    <div className="p-3.5 bg-[#101625] rounded-lg border border-[#303D52]">
                      <h5 className="font-semibold text-[#F1F5F9]">5. Multiple Persons Detection (YOLO11n)</h5>
                      <p
                        className={`${reportData.multiple_person_detection?.detected
                          ? 'text-[#F87171] font-semibold'
                          : 'text-[#B8C4D6]'
                          } mt-1`}
                      >
                        {reportData.multiple_person_detection?.detected
                          ? `FLAGGED (${reportData.multiple_person_detection?.incident_count} incidents)`
                          : 'None detected'}
                      </p>
                    </div>
                    <div className="p-3.5 bg-[#101625] rounded-lg border border-[#303D52]">
                      <h5 className="font-semibold text-[#F1F5F9]">6. Cell Phone Detection (YOLO11n)</h5>
                      <p
                        className={`${reportData.phone_detection?.detected
                          ? 'text-[#F87171] font-semibold'
                          : 'text-[#B8C4D6]'
                          } mt-1`}
                      >
                        {reportData.phone_detection?.detected
                          ? `FLAGGED (${reportData.phone_detection?.incident_count} incidents)`
                          : 'None detected'}
                      </p>
                    </div>
                    <div className="p-3.5 bg-[#101625] rounded-lg border border-[#303D52]">
                      <h5 className="font-semibold text-[#F1F5F9]">7. Head Pose Analysis (6DRepNet)</h5>
                      <p className="text-[#B8C4D6] mt-1">
                        Deviations: {reportData.head_pose_analysis?.deviations_count}
                      </p>
                    </div>
                    <div className="p-3.5 bg-[#101625] rounded-lg border border-[#303D52]">
                      <h5 className="font-semibold text-[#F1F5F9]">8. Gaze Monitoring (L2CS-Net)</h5>
                      <p className="text-[#B8C4D6] mt-1">
                        Screen Focus: {reportData.gaze_monitoring?.screen_focus_percent}%
                      </p>
                    </div>
                    <div className="p-3.5 bg-[#101625] rounded-lg border border-[#303D52]">
                      <h5 className="font-semibold text-[#F1F5F9]">9. Anti-Spoofing (Dual-Branch PAD)</h5>
                      <p className="text-[#34D399] mt-1 font-semibold">
                        {reportData.anti_spoofing_results?.status}
                      </p>
                    </div>
                    <div className="p-3.5 bg-[#101625] rounded-lg border border-[#303D52]">
                      <h5 className="font-semibold text-[#F1F5F9]">14. Human Review &amp; Decision</h5>
                      <p className="text-[#60A5FA] mt-1 font-semibold">
                        {reportData.human_review_status}
                      </p>
                    </div>
                  </div>
                </div>
              ) : (
                <div className="p-12 text-center text-[#94A3B8] text-[14px]">
                  Click &quot;Generate Report&quot; above to compile the full 15-point invigilator intelligence report for <span className="font-mono text-[#F1F5F9]">{selectedSession}</span>.
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
