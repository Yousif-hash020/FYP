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

export const CentralAIAssistant: React.FC<CentralAIAssistantProps> = ({
  currentSessionCode = 'SESS-2026-001',
  onSeekVideoTimecode,
}) => {
  const [isOpen, setIsOpen] = useState(false);
  const [currentScope, setCurrentScope] = useState<'session_specific' | 'system_wide'>('session_specific');
  const [messages, setMessages] = useState<Array<{ role: 'user' | 'assistant'; text: string; data?: AIChatResponse }>>([
    {
      role: 'assistant',
      text: 'Hello! I am NeuroProctor AI, powered by Google Gemini. I can assist you with session telemetry, video timestamp indexing, invigilator reports, system architecture, and student support. How can I assist you today?',
    },
  ]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [activeIntent, setActiveIntent] = useState<string>('SYSTEM_KNOWLEDGE');
  const [expandedCitations, setExpandedCitations] = useState<Record<number, boolean>>({});
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const auth = useContext(AuthContext);
  const userRole = (auth?.user as any)?.role || 'invigilator';

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isLoading]);

  const quickPrompts = currentScope === 'session_specific' ? [
    'Summarize this examination session',
    'How many phone detections occurred?',
    'When did multiple people appear?',
    'What happened before and after the alert?',
    'Why was this alert generated?',
    'Which alerts remain unresolved?',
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
      const response = await chatWithAI(
        text,
        [],
        currentScope === 'session_specific' ? currentSessionCode : undefined,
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
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: `Error contacting NeuroProctor AI service: ${err.message || 'Network timeout'}. Please verify backend health.`,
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
          className="fixed bottom-6 right-6 z-50 flex items-center gap-2.5 px-4 py-3 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 text-white font-medium rounded-full shadow-xl shadow-blue-500/25 transition-all transform hover:scale-105 active:scale-95 border border-blue-400/30"
          aria-label="Open NeuroProctor AI"
        >
          <Sparkles className="w-5 h-5 animate-pulse text-amber-300" />
          <span className="text-sm font-semibold tracking-wide">NeuroProctor AI</span>
          <span className="w-2 h-2 rounded-full bg-emerald-400 animate-ping" />
        </button>
      )}

      {/* Slide-Over Drawer */}
      {isOpen && (
        <div className="fixed inset-y-0 right-0 z-50 w-full sm:w-[460px] bg-slate-900/95 backdrop-blur-xl border-l border-slate-700/60 shadow-2xl flex flex-col transition-all duration-300 animate-slide-left">
          {/* Header */}
          <div className="px-5 py-4 border-b border-slate-700/60 flex items-center justify-between bg-slate-800/40">
            <div className="flex items-center gap-2.5">
              <div className="p-2 rounded-lg bg-blue-600/20 text-blue-400 border border-blue-500/30">
                <Bot className="w-5 h-5" />
              </div>
              <div>
                <h3 className="font-semibold text-white text-base flex items-center gap-2">
                  NeuroProctor AI
                  <span className="text-[10px] px-1.5 py-0.5 rounded bg-blue-500/20 text-blue-300 border border-blue-500/30">
                    Gemini 3.5 Flash
                  </span>
                </h3>
                <p className="text-xs text-slate-400 flex items-center gap-1.5">
                  <span className="inline-block w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
                  Role: <span className="capitalize text-slate-300">{userRole}</span> • Session: <span className="font-mono text-blue-300">{currentSessionCode}</span>
                </p>
              </div>
            </div>
            <button
              onClick={() => setIsOpen(false)}
              className="p-1.5 text-slate-400 hover:text-white rounded-lg hover:bg-slate-800 transition"
              aria-label="Close Assistant"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          {/* Scope Toggle & Distinction Notice */}
          <div className="px-4 py-2 border-b border-slate-700/60 bg-slate-800/30 flex items-center justify-between gap-2">
            <div className="flex rounded-lg bg-slate-900/80 p-0.5 border border-slate-700/60 text-xs">
              <button
                onClick={() => setCurrentScope('session_specific')}
                className={`px-2.5 py-1 rounded-md font-medium transition ${
                  currentScope === 'session_specific'
                    ? 'bg-blue-600 text-white shadow-sm'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                Session Scope ({currentSessionCode})
              </button>
              <button
                onClick={() => setCurrentScope('system_wide')}
                className={`px-2.5 py-1 rounded-md font-medium transition ${
                  currentScope === 'system_wide'
                    ? 'bg-blue-600 text-white shadow-sm'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                System-Wide Scope
              </button>
            </div>
            <span className="text-[10px] text-slate-400 uppercase tracking-wider font-semibold">
              {currentScope === 'session_specific' ? 'Invigilator QA' : 'Admin Hub'}
            </span>
          </div>

          <div className="px-4 py-1.5 bg-amber-500/10 border-b border-amber-500/20 text-[11px] text-amber-300/90 flex items-center gap-1.5">
            <ShieldCheck className="w-3.5 h-3.5 text-amber-400 shrink-0" />
            <span>AI findings are preliminary decision support. Adjudications require human review.</span>
          </div>

          {/* Quick Prompts Bar */}
          <div className="px-4 py-2 bg-slate-800/20 border-b border-slate-700/40 overflow-x-auto flex gap-2 no-scrollbar">
            {quickPrompts.map((p, idx) => (
              <button
                key={idx}
                onClick={() => handleSend(p)}
                className="whitespace-nowrap px-2.5 py-1 text-xs rounded-full bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700/60 transition"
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
                  <div className="w-7 h-7 rounded-full bg-blue-600/20 border border-blue-500/40 text-blue-400 flex items-center justify-center shrink-0 mt-0.5">
                    <Sparkles className="w-3.5 h-3.5" />
                  </div>
                )}
                <div
                  className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                    m.role === 'user'
                      ? 'bg-blue-600 text-white rounded-br-none shadow-md'
                      : 'bg-slate-800/80 text-slate-200 border border-slate-700/50 rounded-bl-none shadow-sm'
                  }`}
                >
                  {m.role === 'assistant' ? (
                    <FormattedAIMessage text={m.text} />
                  ) : (
                    <p className="whitespace-pre-wrap">{m.text}</p>
                  )}

                  {/* Video Timecodes Chips */}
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
