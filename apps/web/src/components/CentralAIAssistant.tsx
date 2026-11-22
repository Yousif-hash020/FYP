import React, { useState, useEffect, useRef, useContext } from 'react';
import {
  Sparkles,
  X,
  Send,
  Bot,
  User,
  ShieldCheck,
  FileText,
  Clock,
  Layers,
  ChevronDown,
  ChevronUp,
  RefreshCw,
  Video,
  ExternalLink,
  Zap,
} from 'lucide-react';
import { AuthContext } from '../context/AuthContext';
import {
  chatWithAI,
  askSessionAI,
  AIChatResponse,
  AIChatMessage,
} from '../services/aiService';
import { FormattedAIMessage } from './FormattedAIMessage';

interface CentralAIAssistantProps {
  currentSessionCode?: string;
  onSeekVideoTimecode?: (seconds: number) => void;
}

import React, { useState, useEffect, useRef, useContext } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Sparkles,
  X,
  Send,
  Bot,
  User,
  ShieldCheck,
  FileText,
  Clock,
  Layers,
  ChevronDown,
  ChevronUp,
  RefreshCw,
  Video,
  ExternalLink,
  Zap,
} from 'lucide-react';
import { AuthContext } from '../context/AuthContext';
import {
  chatWithAI,
  askSessionAI,
  AIChatResponse,
  AIChatMessage,
} from '../services/aiService';
import { listGroupSessions, type GroupSessionResponse } from '../services/groupSessionService';
import { FormattedAIMessage } from './FormattedAIMessage';

interface CentralAIAssistantProps {
  currentSessionCode?: string;
  onSeekVideoTimecode?: (seconds: number) => void;
}

export const CentralAIAssistant: React.FC<CentralAIAssistantProps> = ({
  currentSessionCode: propSessionCode,
  onSeekVideoTimecode,
}) => {
  const [searchParams] = useSearchParams();
  const urlSession = searchParams.get('session') || '';

  const auth = useContext(AuthContext);
  const userRole = (auth?.user as any)?.role || 'invigilator';
  const isAdmin = userRole === 'university_admin' || userRole === 'admin' || userRole === 'exam_admin';

  const [isOpen, setIsOpen] = useState(false);
  const [assignedSessions, setAssignedSessions] = useState<GroupSessionResponse[]>([]);
  const [selectedSessionCode, setSelectedSessionCode] = useState<string>(propSessionCode || urlSession || '');
  const [currentScope, setCurrentScope] = useState<'session_specific' | 'system_wide'>('system_wide');

  // Load authorized sessions for the current user
  useEffect(() => {
    let active = true;
    void listGroupSessions()
      .then((sessions) => {
        if (!active) return;
        const valid = sessions || [];
        setAssignedSessions(valid);

        // Determine effective session
        if (propSessionCode) {
          setSelectedSessionCode(propSessionCode);
          setCurrentScope('session_specific');
        } else if (urlSession) {
          setSelectedSessionCode(urlSession);
          setCurrentScope('session_specific');
        } else if (valid.length > 0) {
          // If user has accepted/live sessions, prefer them
          const live = valid.find((s) => s.status === 'LIVE');
          const accepted = valid.find((s) => s.assignment_status === 'ACCEPTED');
          const candidate = live || accepted || valid[0];
          setSelectedSessionCode(candidate.session_code);
          setCurrentScope('session_specific');
        } else {
          setCurrentScope('system_wide');
        }
      })
      .catch(() => {
        if (active) setCurrentScope('system_wide');
      });
    return () => {
      active = false;
    };
  }, [propSessionCode, urlSession]);

  const [messages, setMessages] = useState<Array<{ role: 'user' | 'assistant'; text: string; data?: AIChatResponse }>>([
    {
      role: 'assistant',
      text: 'Hello! I am NeuroProctor AI, connected to the institutional examination intelligence engine. I can assist you with session telemetry, video timestamp indexing, invigilator duty reports, computer vision models, and student examination policies. How can I assist you today?',
    },
  ]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [activeIntent, setActiveIntent] = useState<string>('SYSTEM_KNOWLEDGE');
  const [expandedCitations, setExpandedCitations] = useState<Record<number, boolean>>({});
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isLoading]);

  const effectiveSession = selectedSessionCode || propSessionCode || urlSession || '';

  const quickPrompts = currentScope === 'session_specific' && effectiveSession ? [
    'Summarize this examination session',
    'How many phone detections occurred?',
    'What candidate biometric alerts were recorded?',
    'Show candidate attendance summary',
    'Which alerts remain unacknowledged?',
    'Generate full 15-point invigilator report',
  ] : [
    'Explain the active computer vision models',
    'What is the institutional system architecture?',
    'Show operational statistics and review backlog',
    'Explain student biometric enrollment policy',
  ];

  const handleSend = async (textToSend?: string) => {
    const text = (textToSend || input).trim();
    if (!text || isLoading) return;

    setInput('');
    const newHistory = [...messages, { role: 'user' as const, text }];
    setMessages(newHistory);
    setIsLoading(true);

    try {
      const targetSession = currentScope === 'session_specific' ? effectiveSession : undefined;
      const response = await chatWithAI(
        text,
        [],
        targetSession,
        userRole,
        currentScope
      );
      setActiveIntent(response.intent);
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: response.answer,
          data: response,
        },
      ]);
    } catch (err: any) {
      const errMsg = err.message || 'Service request failed';
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: `NeuroProctor AI notice: Unable to process request (${errMsg}). Please confirm that your session assignment is accepted and authorized.`,
        },
      ]);
    } finally {
      setIsLoading(false);
    }
  };

  const toggleCitation = (idx: number) => {
    setExpandedCitations((prev) => ({ ...prev, [idx]: !prev[idx] }));
  };

  const parseTimecodeToSeconds = (tc: string) => {
    const parts = tc.split(':').map(Number);
    if (parts.length === 3) return parts[0] * 3600 + parts[1] * 60 + parts[2];
    if (parts.length === 2) return parts[0] * 60 + parts[1];
    return 0;
  };

  return (
    <>
      {/* Floating Launcher Button */}
      {!isOpen && (
        <button
          onClick={() => setIsOpen(true)}
          className="fixed bottom-6 right-6 z-50 flex items-center gap-2.5 px-4 py-3 bg-gradient-to-r from-blue-600 via-indigo-600 to-cyan-600 hover:from-blue-500 hover:to-indigo-500 text-white font-medium rounded-full shadow-2xl shadow-blue-500/30 transition-all transform hover:scale-105 active:scale-95 border border-white/20"
          aria-label="Open NeuroProctor AI"
        >
          <Sparkles className="w-5 h-5 text-amber-300 animate-pulse" />
          <span className="text-sm font-semibold tracking-wide">NeuroProctor AI</span>
          <span className="w-2 h-2 rounded-full bg-emerald-400 animate-ping" />
        </button>
      )}

      {/* Slide-Over Drawer */}
      {isOpen && (
        <div className="fixed inset-y-0 right-0 z-50 w-full sm:w-[480px] bg-slate-950/95 backdrop-blur-2xl border-l border-white/10 shadow-2xl flex flex-col transition-all duration-300 animate-slide-left">
          {/* Header */}
          <div className="px-5 py-4 border-b border-white/10 flex items-center justify-between bg-slate-900/60">
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-xl bg-blue-600/20 text-blue-400 border border-blue-500/30">
                <Bot className="w-5 h-5" />
              </div>
              <div>
                <h3 className="font-semibold text-white text-sm flex items-center gap-2">
                  NeuroProctor AI
                  <span className="text-[10px] px-1.5 py-0.5 rounded bg-blue-500/20 text-blue-300 border border-blue-500/30 font-mono">
                    Session Intelligence
                  </span>
                </h3>
                <div className="text-[11px] text-slate-400 flex items-center gap-2 mt-0.5">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
                  <span>Role: <strong className="text-slate-300 capitalize">{userRole}</strong></span>
                  {effectiveSession && (
                    <>
                      <span>•</span>
                      <span>Target: <strong className="font-mono text-cyan-300">{effectiveSession}</strong></span>
                    </>
                  )}
                </div>
              </div>
            </div>
            <button
              onClick={() => setIsOpen(false)}
              className="p-1.5 text-slate-400 hover:text-white rounded-lg hover:bg-white/10 transition"
              aria-label="Close Assistant"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          {/* Scope Selector & Session Target Bar */}
          <div className="px-4 py-2.5 border-b border-white/10 bg-slate-900/40 space-y-2">
            <div className="flex items-center justify-between gap-2">
              <div className="flex rounded-lg bg-black/60 p-0.5 border border-white/10 text-xs font-mono">
                <button
                  onClick={() => setCurrentScope('session_specific')}
                  disabled={!effectiveSession && assignedSessions.length === 0}
                  className={`px-3 py-1 rounded font-medium transition ${
                    currentScope === 'session_specific'
                      ? 'bg-blue-600 text-white shadow-sm'
                      : 'text-slate-400 hover:text-slate-200 disabled:opacity-40'
                  }`}
                >
                  Session Specific
                </button>
                <button
                  onClick={() => setCurrentScope('system_wide')}
                  className={`px-3 py-1 rounded font-medium transition ${
                    currentScope === 'system_wide'
                      ? 'bg-blue-600 text-white shadow-sm'
                      : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  System Wide
                </button>
              </div>

              {/* Session Selector Dropdown if multiple assigned */}
              {currentScope === 'session_specific' && assignedSessions.length > 0 && (
                <div className="flex items-center gap-1.5 text-xs font-mono">
                  <select
                    value={effectiveSession}
                    onChange={(e) => setSelectedSessionCode(e.target.value)}
                    className="bg-black border border-white/20 rounded px-2 py-1 text-cyan-300 text-xs focus:outline-none focus:border-cyan-400"
                  >
                    {assignedSessions.map((s) => (
                      <option key={s.id} value={s.session_code}>
                        {s.session_code} ({s.status})
                      </option>
                    ))}
                  </select>
                </div>
              )}
            </div>

            {/* Statutory Legal & Ethical proctoring badge */}
            <div className="px-3 py-1 bg-amber-500/10 border border-amber-500/20 rounded text-[11px] text-amber-300/90 flex items-center gap-2">
              <ShieldCheck className="w-3.5 h-3.5 text-amber-400 shrink-0" />
              <span>AI observations require human review and do not constitute verified misconduct.</span>
            </div>
          </div>

          {/* Quick Prompts Bar */}
          <div className="px-4 py-2 bg-slate-900/30 border-b border-white/5 overflow-x-auto flex gap-2 no-scrollbar">
            {quickPrompts.map((p, idx) => (
              <button
                key={idx}
                onClick={() => handleSend(p)}
                className="whitespace-nowrap px-3 py-1 text-xs rounded-full bg-white/5 hover:bg-white/10 text-slate-300 border border-white/10 hover:border-blue-500/40 transition shrink-0"
              >
                {p}
              </button>
            ))}
          </div>

          {/* Message Thread */}
          <div className="flex-1 overflow-y-auto p-4 space-y-4">
            {messages.map((m, idx) => (
              <div
                key={idx}
                className={`flex gap-3 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}
              >
                {m.role === 'assistant' && (
                  <div className="w-7 h-7 rounded-xl bg-blue-600/20 border border-blue-500/40 text-blue-400 flex items-center justify-center shrink-0 mt-0.5">
                    <Sparkles className="w-3.5 h-3.5" />
                  </div>
                )}
                <div
                  className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                    m.role === 'user'
                      ? 'bg-blue-600 text-white rounded-br-none shadow-lg shadow-blue-600/20'
                      : 'bg-slate-900/90 text-slate-200 border border-white/10 rounded-bl-none shadow-md'
                  }`}
                >
                  {m.role === 'assistant' ? (
                    <FormattedAIMessage text={m.text} />
                  ) : (
                    <p className="whitespace-pre-wrap">{m.text}</p>
                  )}

                  {/* Video Timecodes Chips */}
                  {m.data?.event_citations && m.data.event_citations.length > 0 && (
                    <div className="mt-3 pt-2.5 border-t border-white/10 space-y-1.5">
                      <span className="text-xs text-slate-400 font-semibold flex items-center gap-1.5">
                        <Video className="w-3.5 h-3.5 text-cyan-400" /> Grounded Evidence Citations:
                      </span>
                      <div className="flex flex-wrap gap-1.5">
                        {m.data.event_citations.map((c, cIdx) => (
                          <button
                            key={cIdx}
                            onClick={() => onSeekVideoTimecode?.(parseTimecodeToSeconds(c.timecode))}
                            className="px-2.5 py-1 rounded bg-cyan-950/40 text-cyan-300 border border-cyan-500/40 text-xs font-mono flex items-center gap-1 hover:bg-cyan-900/50 transition"
                          >
                            <Clock className="w-3 h-3 text-cyan-400" />
                            {c.timecode} · {c.event_code}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
                {m.role === 'user' && (
                  <div className="w-7 h-7 rounded-xl bg-slate-800 border border-white/20 text-slate-300 flex items-center justify-center shrink-0 mt-0.5">
                    <User className="w-3.5 h-3.5" />
                  </div>
                )}
              </div>
            ))}

            {isLoading && (
              <div className="flex gap-3 justify-start items-center text-slate-400 text-xs font-mono animate-pulse">
                <div className="w-7 h-7 rounded-xl bg-blue-600/20 border border-blue-500/40 text-blue-400 flex items-center justify-center shrink-0">
                  <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                </div>
                <span>Analyzing session telemetry with Gemini 3.5 Flash...</span>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {/* Input Box */}
          <div className="p-4 border-t border-white/10 bg-slate-900/60">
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
                  currentScope === 'session_specific' && effectiveSession
                    ? `Ask about session ${effectiveSession}...`
                    : 'Ask about models, architecture, or university policies...'
                }
                disabled={isLoading}
                className="flex-1 bg-black/60 border border-white/20 rounded-xl px-4 py-2.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-blue-500 transition disabled:opacity-50"
              />
              <button
                type="submit"
                disabled={!input.trim() || isLoading}
                className="p-2.5 bg-blue-600 hover:bg-blue-500 disabled:opacity-40 text-white rounded-xl shadow-lg transition flex items-center justify-center shrink-0"
                aria-label="Send Message"
              >
                <Send className="w-4 h-4" />
              </button>
            </form>
          </div>
        </div>
      )}
    </>
  );
};

export default CentralAIAssistant;
                  {m.data?.event_citations && m.data.event_citations.length > 0 && (
                    <div className="mt-3 pt-2.5 border-t border-slate-700/60 space-y-1.5">
                      <div className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider flex items-center gap-1">
                        <Video className="w-3 h-3 text-indigo-400" />
                        Video Timecode Citations
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        {m.data.event_citations.map((c, cIdx) => (
                          <button
                            key={cIdx}
                            onClick={() => onSeekVideoTimecode?.(c.timestamp_offset_seconds)}
                            className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-300 hover:bg-indigo-500/30 border border-indigo-500/30 text-xs font-mono transition"
                            title={c.description}
                          >
                            <Clock className="w-3 h-3" />
                            {c.timecode} ({c.event_code})
                          </button>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Knowledge Citations Accordion */}
                  {m.data?.citations && m.data.citations.length > 0 && (
                    <div className="mt-2.5 pt-2 border-t border-slate-700/50">
                      <button
                        onClick={() => toggleCitation(idx)}
                        className="text-xs text-blue-400 hover:text-blue-300 flex items-center gap-1 font-medium"
                      >
                        <Layers className="w-3 h-3" />
                        {m.data.citations.length} Grounded Document Citation(s)
                        {expandedCitations[idx] ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
                      </button>
                      {expandedCitations[idx] && (
                        <div className="mt-2 space-y-2">
                          {m.data.citations.map((doc, dIdx) => (
                            <div key={dIdx} className="p-2 rounded bg-slate-900/60 border border-slate-700/40 text-xs">
                              <div className="font-semibold text-slate-300 flex items-center justify-between">
                                <span>[{doc.doc_id}] {doc.title}</span>
                                <span className="text-[10px] text-emerald-400">{(doc.relevance_score * 100).toFixed(0)}% match</span>
                              </div>
                              <p className="text-slate-400 mt-1 italic text-[11px] line-clamp-2">{doc.snippet}</p>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}

                  {/* Metadata Tag */}
                  {m.data?.latency_ms && (
                    <div className="mt-1 text-[10px] text-slate-500 flex items-center gap-2">
                      <span>Model: {m.data.model_used}</span>
                      <span>•</span>
                      <span>Latency: {m.data.latency_ms.toFixed(0)}ms</span>
                    </div>
                  )}
                </div>
                {m.role === 'user' && (
                  <div className="w-7 h-7 rounded-full bg-slate-700 border border-slate-600 text-slate-300 flex items-center justify-center shrink-0 mt-0.5">
                    <User className="w-3.5 h-3.5" />
                  </div>
                )}
              </div>
            ))}

            {isLoading && (
              <div className="flex gap-3 items-center text-slate-400 text-sm">
                <div className="w-7 h-7 rounded-full bg-blue-600/20 border border-blue-500/40 text-blue-400 flex items-center justify-center shrink-0">
                  <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                </div>
                <div className="flex items-center gap-1.5 px-3 py-2 rounded-2xl bg-slate-800/50 border border-slate-700/40">
                  <span className="w-2 h-2 rounded-full bg-blue-400 animate-bounce" />
                  <span className="w-2 h-2 rounded-full bg-indigo-400 animate-bounce [animation-delay:0.2s]" />
                  <span className="w-2 h-2 rounded-full bg-purple-400 animate-bounce [animation-delay:0.4s]" />
                  <span className="text-xs text-slate-400 ml-1">Analyzing examination telemetry...</span>
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {/* Input Footer */}
          <div className="p-3 border-t border-slate-700/60 bg-slate-800/40">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                handleSend();
              }}
              className="flex items-center gap-2"
            >
              <input
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Ask about this session, phone alerts, or platform policies..."
                className="flex-1 bg-slate-900/90 text-sm text-slate-200 placeholder-slate-500 px-3.5 py-2.5 rounded-xl border border-slate-700 focus:outline-none focus:border-blue-500 transition"
                disabled={isLoading}
              />
              <button
                type="submit"
                disabled={isLoading || !input.trim()}
                className="p-2.5 bg-blue-600 hover:bg-blue-500 disabled:bg-slate-800 disabled:text-slate-600 text-white rounded-xl transition shadow-md"
              >
                <Send className="w-4 h-4" />
              </button>
            </form>
            <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500">
              <span className="flex items-center gap-1">
                <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" /> Grounded in authenticated event telemetry
              </span>
              <span>NeuroProctor v2.0</span>
            </div>
          </div>
        </div>
      )}
    </>
  );
};

export default CentralAIAssistant;
