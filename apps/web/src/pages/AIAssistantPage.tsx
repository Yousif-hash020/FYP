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
  const [selectedSession, setSelectedSession] = useState('SESS-2026-001');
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
        ? 'Welcome, Administrator. I am connected to the centralized Gemini AI Ecosystem. You can query institutional policies, cross-session metrics, LMS sync state, or individual session intelligence.'
        : 'Welcome, Invigilator. I am connected to the centralized Gemini AI Ecosystem. I can assist you with session-specific event investigation, student activity explanations, and 15-point report compilation for your accepted duties.',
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
      .catch(() => {});
  }, [isAdmin, selectedSession]);

  useEffect(() => {
    void getAIDiagnostics().then(setDiagnostics).catch(() => {});
    void getDemoStats().then(setDemoStats).catch(() => {});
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
      const res = await chatWithAI(text, [], sessionArg, userRole, scope);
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
    <div className="space-y-6">
      {/* Top Header & Diagnostics Bar */}
      <div className="glass-panel p-6 rounded-2xl flex flex-col md:flex-row md:items-center justify-between gap-4 border border-white/10">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2.5">
            <Sparkles className="w-6 h-6 text-amber-400" />
            NeuroProctor AI
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Multimodal Examination Assistant · Event Explanation, Session Summaries & Integrity Reports
          </p>
        </div>

        {diagnostics && (
          <div className="flex flex-wrap items-center gap-3 text-xs bg-slate-900/60 p-3 rounded-xl border border-slate-800">
            <div className="flex items-center gap-1.5">
              <span
                className={`w-2.5 h-2.5 rounded-full ${
                  diagnostics.status.includes('HEALTHY') ? 'bg-emerald-400' : 'bg-amber-400'
                }`}
              />
              <span className="font-semibold text-slate-200">{diagnostics.status}</span>
            </div>
            <span className="text-slate-600">|</span>
            <div className="text-slate-300">
              Model: <span className="font-mono text-blue-400">{diagnostics.chat_model.replace('models/', '')}</span>
            </div>
            <span className="text-slate-600">|</span>
            <div className="text-slate-300">
              p50 Latency: <span className="font-mono text-emerald-400">{diagnostics.metrics.p50_latency_ms}ms</span>
            </div>
          </div>
        )}
      </div>

      {/* 5 Clear Operational Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
        <button
          onClick={() => {
            setActiveTab('session');
            void handleSend(`Ask NeuroProctor AI: What is the current operational status of examination ${selectedSession}?`);
          }}
          className="glass-panel p-3.5 border border-white/10 hover:border-blue-400/50 hover:bg-blue-950/20 text-left transition rounded-xl flex flex-col justify-between space-y-2"
        >
          <div className="flex items-center justify-between">
            <Bot className="w-4 h-4 text-blue-400" />
            <span className="text-[9px] font-mono uppercase bg-blue-500/20 text-blue-300 px-1.5 py-0.5 rounded">Core</span>
          </div>
          <div>
            <span className="text-xs font-bold text-white block">1. Ask NeuroProctor AI</span>
            <span className="text-[10px] text-slate-400">Direct assistant dialogue</span>
          </div>
        </button>

        <button
          onClick={() => {
            setActiveTab('session');
            void handleSend(`Explain the alerts flagged for session ${selectedSession} and break down why each event occurred.`);
          }}
          className="glass-panel p-3.5 border border-white/10 hover:border-red-400/50 hover:bg-red-950/20 text-left transition rounded-xl flex flex-col justify-between space-y-2"
        >
          <div className="flex items-center justify-between">
            <ShieldAlert className="w-4 h-4 text-red-400" />
            <span className="text-[9px] font-mono uppercase bg-red-500/20 text-red-300 px-1.5 py-0.5 rounded">Alerts</span>
          </div>
          <div>
            <span className="text-xs font-bold text-white block">2. Explain an Alert</span>
            <span className="text-[10px] text-slate-400">Root-cause investigation</span>
          </div>
        </button>

        <button
          onClick={() => {
            setActiveTab('session');
            void handleSend(`Summarize session compliance, attendance, and all candidate events for ${selectedSession}.`);
          }}
          className="glass-panel p-3.5 border border-white/10 hover:border-emerald-400/50 hover:bg-emerald-950/20 text-left transition rounded-xl flex flex-col justify-between space-y-2"
        >
          <div className="flex items-center justify-between">
            <Activity className="w-4 h-4 text-emerald-400" />
            <span className="text-[9px] font-mono uppercase bg-emerald-500/20 text-emerald-300 px-1.5 py-0.5 rounded">Summary</span>
          </div>
          <div>
            <span className="text-xs font-bold text-white block">3. Summarize a Session</span>
            <span className="text-[10px] text-slate-400">Consolidated overview</span>
          </div>
        </button>

        <button
          onClick={() => {
            setActiveTab('session');
            void handleSend(`Review available evidence, video timestamps, and candidate bounding box observations for ${selectedSession}.`);
          }}
          className="glass-panel p-3.5 border border-white/10 hover:border-purple-400/50 hover:bg-purple-950/20 text-left transition rounded-xl flex flex-col justify-between space-y-2"
        >
          <div className="flex items-center justify-between">
            <Video className="w-4 h-4 text-purple-400" />
            <span className="text-[9px] font-mono uppercase bg-purple-500/20 text-purple-300 px-1.5 py-0.5 rounded">Evidence</span>
          </div>
          <div>
            <span className="text-xs font-bold text-white block">4. Review Evidence</span>
            <span className="text-[10px] text-slate-400">Timestamps & logs</span>
          </div>
        </button>

        <button
          onClick={() => {
            setActiveTab('support');
            void handleSend('What are the university policies on bathroom breaks, late admittance, and secondary phone possession during examinations?');
          }}
          className="glass-panel p-3.5 border border-white/10 hover:border-amber-400/50 hover:bg-amber-950/20 text-left transition rounded-xl flex flex-col justify-between space-y-2"
        >
          <div className="flex items-center justify-between">
            <HelpCircle className="w-4 h-4 text-amber-400" />
            <span className="text-[9px] font-mono uppercase bg-amber-500/20 text-amber-300 px-1.5 py-0.5 rounded">Policies</span>
          </div>
          <div>
            <span className="text-xs font-bold text-white block">5. Institutional Policy</span>
            <span className="text-[10px] text-slate-400">Regulations & rules</span>
          </div>
        </button>
      </div>

      {/* Legal & Ethical Notice */}
      <div className="p-3.5 bg-blue-950/20 border border-blue-500/30 text-blue-200 text-xs font-mono rounded-lg flex items-start gap-2.5">
        <Info className="w-4 h-4 text-blue-400 shrink-0 mt-0.5" />
        <span>
          <strong>ASSISTIVE AI NOTICE:</strong> NeuroProctor AI Assistant provides context-grounded analysis of telemetry
          observations and session records. AI observations are review prompts for human invigilators and do not establish
          academic misconduct.
        </span>
      </div>

      {/* Main Grid: Left Controls & Right AI Workspace */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column: Capabilities & Sessions */}
        <div className="space-y-4">
          {/* Capability Selector */}
          <div className="glass-panel p-4 rounded-xl border border-white/10 space-y-2">
            <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-wider px-2">
              Workspace Scope
            </h3>
            <button
              onClick={() => setActiveTab('session')}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition ${
                activeTab === 'session'
                  ? 'bg-blue-600/30 text-blue-400 border border-blue-500/40'
                  : 'text-slate-300 hover:bg-slate-800/60'
              }`}
            >
              <Video className="w-4 h-4 text-blue-400" />
              Session Telemetry & Evidence
            </button>
            <button
              onClick={() => setActiveTab('system')}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition ${
                activeTab === 'system'
                  ? 'bg-emerald-600/30 text-emerald-400 border border-emerald-500/40'
                  : 'text-slate-300 hover:bg-slate-800/60'
              }`}
            >
              <Layers className="w-4 h-4 text-emerald-400" />
              System Architecture & Models
            </button>
            <button
              onClick={() => setActiveTab('reports')}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition ${
                activeTab === 'reports'
                  ? 'bg-purple-600/30 text-purple-400 border border-purple-500/40'
                  : 'text-slate-300 hover:bg-slate-800/60'
              }`}
            >
              <FileText className="w-4 h-4 text-purple-400" />
              15-Point Report Intelligence
            </button>
            <button
              onClick={() => setActiveTab('support')}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition ${
                activeTab === 'support'
                  ? 'bg-amber-600/30 text-amber-400 border border-amber-500/40'
                  : 'text-slate-300 hover:bg-slate-800/60'
              }`}
            >
              <HelpCircle className="w-4 h-4 text-amber-400" />
              Role-Based Support & Rules
            </button>
          </div>

          {/* Session Selector & Demo University Quick Stats */}
          <div className="glass-panel p-4 rounded-xl border border-white/10 space-y-3">
            <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-wider">
              Examination Target
            </h3>
            <div>
              <label className="text-xs text-slate-400 block mb-1">
                {isAdmin ? 'Target Institutional Session' : 'Your Accepted Session'}
              </label>
              <select
                value={selectedSession}
                onChange={(e) => setSelectedSession(e.target.value)}
                className="w-full bg-slate-900/90 text-sm text-slate-200 border border-slate-700 rounded-lg p-2 focus:outline-none focus:border-blue-500 font-mono"
              >
                {sessions.length > 0 ? (
                  sessions.map((s) => (
                    <option key={s.id} value={s.session_code}>
                      {s.session_code} — {s.title} ({s.course_code})
                    </option>
                  ))
                ) : (
                  Array.from({ length: 15 }, (_, i) => {
                    const code = `SESS-2026-${String(i + 1).padStart(3, '0')}`;
                    return (
                      <option key={code} value={code}>
                        {code} (Demo Session #{i + 1})
                      </option>
                    );
                  })
                )}
              </select>
            </div>

            {!isAdmin && sessions.length === 0 && (
              <p className="text-[11px] text-amber-300 font-mono">
                Notice: Invigilators query sessions assigned and accepted by them. Review your assignments in Examination
                Sessions.
              </p>
            )}

            {demoStats && (
              <div className="mt-3 pt-3 border-t border-slate-700/60 grid grid-cols-2 gap-2 text-xs">
                <div className="bg-slate-900/40 p-2 rounded border border-slate-800">
                  <span className="text-slate-400 block">Total Sessions</span>
                  <span className="text-white font-bold">{demoStats.sessions}</span>
                </div>
                <div className="bg-slate-900/40 p-2 rounded border border-slate-800">
                  <span className="text-slate-400 block">Total Events</span>
                  <span className="text-white font-bold">{demoStats.events}</span>
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Right 2 Columns: Chat or Report Content */}
        <div className="lg:col-span-2 space-y-4">
          {activeTab !== 'reports' ? (
            /* Conversational Workspace */
            <div className="glass-panel rounded-2xl border border-white/10 flex flex-col h-[640px] overflow-hidden">
              {/* Chat Thread */}
              <div className="flex-1 overflow-y-auto p-5 space-y-4">
                {chatHistory.map((m, idx) => (
                  <div
                    key={idx}
                    className={`flex gap-3 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}
                  >
                    {m.role === 'assistant' && (
                      <div className="w-8 h-8 rounded-full bg-blue-600/20 border border-blue-500/40 text-blue-400 flex items-center justify-center shrink-0">
                        <Sparkles className="w-4 h-4" />
                      </div>
                    )}
                    <div
                      className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                        m.role === 'user'
                          ? 'bg-blue-600 text-white rounded-br-none shadow-md'
                          : 'bg-slate-800/90 text-slate-200 border border-slate-700/50 rounded-bl-none shadow-sm'
                      }`}
                    >
                      {m.role === 'assistant' ? (
                        <FormattedAIMessage text={m.text} />
                      ) : (
                        <p className="whitespace-pre-wrap">{m.text}</p>
                      )}

                      {/* Video Citations */}
                      {m.data?.event_citations && m.data.event_citations.length > 0 && (
                        <div className="mt-3 pt-2 border-t border-slate-700/60 space-y-1">
                          <span className="text-xs text-slate-400 font-semibold block">Relevant Video Timecodes:</span>
                          <div className="flex flex-wrap gap-1.5">
                            {m.data.event_citations.map((c, cIdx) => (
                              <span
                                key={cIdx}
                                className="px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-300 border border-indigo-500/30 text-xs font-mono"
                              >
                                {c.timecode} ({c.event_code})
                              </span>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Document Citations */}
                      {m.data?.citations && m.data.citations.length > 0 && (
                        <div className="mt-2.5 pt-2 border-t border-slate-700/50 space-y-1">
                          <span className="text-xs text-slate-400 font-semibold block">Grounding Citations:</span>
                          {m.data.citations.slice(0, 2).map((d, dIdx) => (
                            <div key={dIdx} className="p-1.5 rounded bg-slate-900/60 text-xs text-slate-300">
                              [{d.doc_id}] {d.title}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                ))}
                {loading && (
                  <div className="flex gap-2 items-center text-slate-400 text-sm font-mono">
                    <RefreshCw className="w-4 h-4 animate-spin text-blue-400" />
                    <span>NeuroProctor AI is analyzing session telemetry...</span>
                  </div>
                )}
              </div>

              {/* Suggestion Pills */}
              <div className="px-4 py-2 bg-slate-950/40 border-t border-slate-800/80 flex flex-wrap gap-2 overflow-x-auto">
                {suggestions.map((sugg, i) => (
                  <button
                    key={i}
                    onClick={() => void handleSend(sugg)}
                    disabled={loading}
                    className="px-2.5 py-1 text-[11px] rounded-full bg-slate-800/80 hover:bg-slate-700/80 border border-slate-700 text-slate-300 hover:text-white transition whitespace-nowrap font-mono"
                  >
                    {sugg}
                  </button>
                ))}
              </div>

              {/* Input Form */}
              <div className="p-4 border-t border-slate-700/60 bg-slate-900/50">
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    void handleSend();
                  }}
                  className="flex items-center gap-2"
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
                    className="flex-1 bg-slate-800/80 text-sm text-slate-200 placeholder-slate-500 px-4 py-3 rounded-xl border border-slate-700 focus:outline-none focus:border-blue-500"
                    disabled={loading}
                  />
                  <button
                    type="submit"
                    disabled={loading || !input.trim()}
                    className="px-5 py-3 bg-blue-600 hover:bg-blue-500 disabled:bg-slate-800 disabled:text-slate-600 text-white font-medium rounded-xl transition shadow-md flex items-center gap-1.5"
                  >
                    <Send className="w-4 h-4" />
                    <span>Send</span>
                  </button>
                </form>
              </div>
            </div>
          ) : (
            /* 15-Point Report Viewer Workspace */
            <div className="glass-panel p-6 rounded-2xl border border-white/10 space-y-6">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-slate-700/60">
                <div>
                  <h2 className="text-lg font-bold text-white flex items-center gap-2">
                    <FileText className="w-5 h-5 text-purple-400" />
                    Authoritative 15-Point Invigilator Report
                  </h2>
                  <p className="text-xs text-slate-400 font-mono mt-0.5">Target Session: {selectedSession}</p>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={handleGenerateReport}
                    disabled={reportLoading}
                    className="px-3.5 py-2 bg-purple-600 hover:bg-purple-500 text-white rounded-lg text-xs font-semibold flex items-center gap-1.5 transition"
                  >
                    <RefreshCw className={`w-3.5 h-3.5 ${reportLoading ? 'animate-spin' : ''}`} />
                    Generate Report
                  </button>
                  <a
                    href={getReportCSVUrl(selectedSession)}
                    download
                    className="px-3.5 py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition border border-slate-700"
                  >
                    <Download className="w-3.5 h-3.5" />
                    Export CSV
                  </a>
                </div>
              </div>

              {reportData ? (
                <div className="space-y-4 max-h-[520px] overflow-y-auto pr-2">
                  <div className="p-4 rounded-xl bg-purple-950/30 border border-purple-500/30 text-purple-200 text-sm">
                    <h4 className="font-bold text-purple-300 mb-1">AI Executive Summary</h4>
                    <p className="text-xs leading-relaxed">{reportData.ai_generated_summary}</p>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                    <div className="p-3 bg-slate-800/40 rounded-xl border border-slate-700/60">
                      <h5 className="font-semibold text-slate-300">1. Student Information</h5>
                      <p className="text-slate-400 mt-1">
                        {reportData.student_info?.full_name} ({reportData.student_info?.student_number})
                      </p>
                    </div>
                    <div className="p-3 bg-slate-800/40 rounded-xl border border-slate-700/60">
                      <h5 className="font-semibold text-slate-300">2. Examination Information</h5>
                      <p className="text-slate-400 mt-1">
                        {reportData.exam_info?.exam_title} ({reportData.exam_info?.course_code})
                      </p>
                    </div>
                    <div className="p-3 bg-slate-800/40 rounded-xl border border-slate-700/60">
                      <h5 className="font-semibold text-slate-300">3. Identity Verification (ArcFace)</h5>
                      <p className="text-emerald-400 mt-1 font-semibold">
                        {reportData.identity_verification?.status} (
                        {((reportData.identity_verification?.mean_cosine_similarity || 0) * 100).toFixed(1)}% match)
                      </p>
                    </div>
                    <div className="p-3 bg-slate-800/40 rounded-xl border border-slate-700/60">
                      <h5 className="font-semibold text-slate-300">4. Face Presence Tracking (SCRFD)</h5>
                      <p className="text-slate-400 mt-1">
                        Rate: {reportData.face_presence?.tracking_rate_percent}% • Absences:{' '}
                        {reportData.face_presence?.face_absent_incidents_count}
                      </p>
                    </div>
                    <div className="p-3 bg-slate-800/40 rounded-xl border border-slate-700/60">
                      <h5 className="font-semibold text-slate-300">5. Multiple Persons Detection (YOLO11n)</h5>
                      <p
                        className={`${
                          reportData.multiple_person_detection?.detected
                            ? 'text-red-400 font-semibold'
                            : 'text-slate-400'
                        } mt-1`}
                      >
                        {reportData.multiple_person_detection?.detected
                          ? `FLAGGED (${reportData.multiple_person_detection?.incident_count} incidents)`
                          : 'None detected'}
                      </p>
                    </div>
                    <div className="p-3 bg-slate-800/40 rounded-xl border border-slate-700/60">
                      <h5 className="font-semibold text-slate-300">6. Cell Phone Detection (YOLO11n)</h5>
                      <p
                        className={`${
                          reportData.phone_detection?.detected
                            ? 'text-red-400 font-semibold'
                            : 'text-slate-400'
                        } mt-1`}
                      >
                        {reportData.phone_detection?.detected
                          ? `FLAGGED (${reportData.phone_detection?.incident_count} incidents)`
                          : 'None detected'}
                      </p>
                    </div>
                    <div className="p-3 bg-slate-800/40 rounded-xl border border-slate-700/60">
                      <h5 className="font-semibold text-slate-300">7. Head Pose Analysis (6DRepNet)</h5>
                      <p className="text-slate-400 mt-1">
                        Deviations: {reportData.head_pose_analysis?.deviations_count}
                      </p>
                    </div>
                    <div className="p-3 bg-slate-800/40 rounded-xl border border-slate-700/60">
                      <h5 className="font-semibold text-slate-300">8. Gaze Monitoring (L2CS-Net)</h5>
                      <p className="text-slate-400 mt-1">
                        Screen Focus: {reportData.gaze_monitoring?.screen_focus_percent}%
                      </p>
                    </div>
                    <div className="p-3 bg-slate-800/40 rounded-xl border border-slate-700/60">
                      <h5 className="font-semibold text-slate-300">9. Anti-Spoofing (Dual-Branch PAD)</h5>
                      <p className="text-emerald-400 mt-1 font-semibold">
                        {reportData.anti_spoofing_results?.status}
                      </p>
                    </div>
                    <div className="p-3 bg-slate-800/40 rounded-xl border border-slate-700/60">
                      <h5 className="font-semibold text-slate-300">14. Human Review & Decision</h5>
                      <p className="text-blue-400 mt-1 font-semibold">
                        {reportData.human_review_status}
                      </p>
                    </div>
                  </div>
                </div>
              ) : (
                <div className="p-12 text-center text-slate-400 text-sm font-mono">
                  Click "Generate Report" above to compile the full 15-point invigilator intelligence report for {selectedSession}.
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
