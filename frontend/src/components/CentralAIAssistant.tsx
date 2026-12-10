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
      const sessionMatch = text.match(/\b(GS-[A-Za-z0-9_-]+)\b/i);
      let targetSession = currentScope === 'session_specific' ? effectiveSession : undefined;
      let reqScope = currentScope;
      if (sessionMatch) {
        targetSession = sessionMatch[1].toUpperCase();
        setSelectedSessionCode(targetSession);
        reqScope = 'session_specific';
        setCurrentScope('session_specific');
      }

      const recentHistory: AIChatMessage[] = messages.slice(-6).map((m) => ({
        role: m.role,
        content: m.text,
      }));

      const response = await chatWithAI(
        text,
        recentHistory,
        targetSession,
        userRole,
        reqScope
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
          className="fixed bottom-6 right-6 z-50 flex items-center gap-2.5 px-4 py-3 bg-[#2563EB] hover:bg-[#1D4ED8] text-[#F1F5F9] font-medium rounded-full shadow-xl transition-colors border border-[#60A5FA]/50 no-print"
          aria-label="Open NeuroProctor AI"
        >
          <Sparkles className="w-5 h-5 text-[#FBBF24]" />
          <span className="text-sm font-semibold">NeuroProctor AI</span>
          <span className="w-2 h-2 rounded-full bg-[#34D399]" />
        </button>
      )}

      {/* Slide-Over Drawer */}
      {isOpen && (
        <div className="fixed inset-y-0 right-0 z-50 w-full sm:w-[480px] bg-[#101625] border-l border-[#303D52] shadow-2xl flex flex-col transition-all duration-300 no-print">
          {/* Header */}
          <div className="px-5 py-4 border-b border-[#303D52] flex items-center justify-between bg-[#151D2E]">
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-lg bg-[#202C42] text-[#60A5FA] border border-[#303D52]">
                <Bot className="w-5 h-5" />
              </div>
              <div>
                <h3 className="font-semibold text-[#F1F5F9] text-[15px] flex items-center gap-2">
                  NeuroProctor AI
                  <span className="text-xs px-2 py-0.5 rounded bg-[#60A5FA]/15 text-[#60A5FA] border border-[#60A5FA]/35 font-semibold">
                    Session Intelligence
                  </span>
                </h3>
                <div className="text-[13px] text-[#94A3B8] flex items-center gap-2 mt-0.5">
                  <span className="w-2 h-2 rounded-full bg-[#34D399]"></span>
                  <span>Role: <strong className="text-[#F1F5F9] capitalize">{userRole}</strong></span>
                  {effectiveSession && (
                    <>
                      <span>•</span>
                      <span>Target: <strong className="font-mono text-[#60A5FA]">{effectiveSession}</strong></span>
                    </>
                  )}
                </div>
              </div>
            </div>
            <button
              onClick={() => setIsOpen(false)}
              className="p-2 text-[#B8C4D6] hover:text-[#F1F5F9] rounded-lg hover:bg-[#202C42] transition"
              aria-label="Close Assistant"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          {/* Scope Selector & Session Target Bar */}
          <div className="px-4 py-3 border-b border-[#303D52] bg-[#101625] space-y-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex rounded-lg bg-[#0D101B] p-1 border border-[#303D52] text-[13px]">
                <button
                  onClick={() => setCurrentScope('session_specific')}
                  disabled={!effectiveSession && assignedSessions.length === 0}
                  className={`px-3 py-1.5 rounded-md font-medium transition ${currentScope === 'session_specific'
                    ? 'bg-[#2563EB] text-[#F1F5F9] shadow-sm'
                    : 'text-[#B8C4D6] hover:text-[#F1F5F9] disabled:opacity-45'
                    }`}
                >
                  Session Specific
                </button>
                <button
                  onClick={() => setCurrentScope('system_wide')}
                  className={`px-3 py-1.5 rounded-md font-medium transition ${currentScope === 'system_wide'
                    ? 'bg-[#2563EB] text-[#F1F5F9] shadow-sm'
                    : 'text-[#B8C4D6] hover:text-[#F1F5F9]'
                    }`}
                >
                  System Wide
                </button>
              </div>

              {/* Session Selector Dropdown if multiple assigned */}
              {currentScope === 'session_specific' && assignedSessions.length > 0 && (
                <div className="flex items-center gap-1.5 text-[13px]">
                  <select
                    value={effectiveSession}
                    onChange={(e) => setSelectedSessionCode(e.target.value)}
                    className="bg-[#0D101B] border border-[#303D52] rounded-lg px-3 py-1.5 text-[#F1F5F9] font-mono text-[13px] focus:outline-none focus:border-[#60A5FA]"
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
            <div className="px-3 py-2 bg-[#FBBF24]/10 border border-[#FBBF24]/30 rounded-lg text-[13px] text-[#FBBF24] flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-[#FBBF24] shrink-0" />
              <span>AI observations require human review and do not constitute verified misconduct.</span>
            </div>
          </div>

          {/* Quick Prompts Bar */}
          <div className="px-4 py-2.5 bg-[#151D2E]/60 border-b border-[#303D52] overflow-x-auto flex gap-2 no-scrollbar">
            {quickPrompts.map((p, idx) => (
              <button
                key={idx}
                onClick={() => handleSend(p)}
                className="whitespace-nowrap px-3 py-1.5 text-[13px] font-medium rounded-lg bg-[#151D2E] hover:bg-[#202C42] text-[#B8C4D6] hover:text-[#F1F5F9] border border-[#303D52] transition shrink-0"
              >
                {p}
              </button>
            ))}
          </div>

          {/* Message Thread */}
          <div className="flex-1 overflow-y-auto p-4 space-y-4 bg-[#0D101B]">
            {messages.map((m, idx) => (
              <div
                key={idx}
                className={`flex gap-3 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}
              >
                {m.role === 'assistant' && (
                  <div className="w-8 h-8 rounded-lg bg-[#202C42] border border-[#303D52] text-[#60A5FA] flex items-center justify-center shrink-0 mt-0.5">
                    <Sparkles className="w-4 h-4" />
                  </div>
                )}
                <div
                  className={`max-w-[85%] rounded-xl px-4 py-3 text-sm leading-relaxed ${m.role === 'user'
                    ? 'bg-[#2563EB] text-[#F1F5F9] rounded-br-sm'
                    : 'bg-[#151D2E] text-[#F1F5F9] border border-[#303D52] rounded-bl-sm'
                    }`}
                >
                  {m.role === 'assistant' ? (
                    <FormattedAIMessage text={m.text} />
                  ) : (
                    <p className="whitespace-pre-wrap">{m.text}</p>
                  )}

                  {/* Video Timecodes Chips */}
                  {m.data?.event_citations && m.data.event_citations.length > 0 && (
                    <div className="mt-3 pt-2.5 border-t border-[#303D52] space-y-2">
                      <span className="text-[13px] text-[#B8C4D6] font-semibold flex items-center gap-1.5">
                        <Video className="w-4 h-4 text-[#60A5FA]" /> Grounded Evidence Citations:
                      </span>
                      <div className="flex flex-wrap gap-1.5">
                        {m.data.event_citations.map((c, cIdx) => (
                          <button
                            key={cIdx}
                            onClick={() => onSeekVideoTimecode?.(parseTimecodeToSeconds(c.timecode))}
                            className="px-2.5 py-1 rounded-md bg-[#202C42] text-[#60A5FA] border border-[#303D52] text-xs font-mono flex items-center gap-1.5 hover:border-[#60A5FA] transition"
                          >
                            <Clock className="w-3.5 h-3.5 text-[#60A5FA]" />
                            {c.timecode} · {c.event_code}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
                {m.role === 'user' && (
                  <div className="w-8 h-8 rounded-lg bg-[#202C42] border border-[#303D52] text-[#B8C4D6] flex items-center justify-center shrink-0 mt-0.5">
                    <User className="w-4 h-4" />
                  </div>
                )}
              </div>
            ))}

            {isLoading && (
              <div className="flex gap-3 justify-start items-center text-[#94A3B8] text-[13px]">
                <div className="w-8 h-8 rounded-lg bg-[#202C42] border border-[#303D52] text-[#60A5FA] flex items-center justify-center shrink-0">
                  <RefreshCw className="w-4 h-4 animate-spin" />
                </div>
                <span>Analyzing session telemetry with NeuroProctor AI...</span>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {/* Input Box */}
          <div className="p-4 border-t border-[#303D52] bg-[#101625]">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void handleSend();
              }}
              className="flex items-center gap-2.5"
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
                className="flex-1 min-h-11 bg-[#0D101B] border border-[#303D52] rounded-lg px-3.5 py-2.5 text-sm text-[#F1F5F9] placeholder-[#94A3B8] focus:outline-none focus:border-[#60A5FA] transition disabled:opacity-55"
              />
              <button
                type="submit"
                disabled={!input.trim() || isLoading}
                className="h-11 px-4 bg-[#2563EB] hover:bg-[#1D4ED8] disabled:opacity-50 text-[#F1F5F9] rounded-lg transition flex items-center justify-center shrink-0"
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
