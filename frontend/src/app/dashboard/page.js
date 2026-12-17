'use client';

import { useState, useEffect, useRef } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import Sidebar from '../../components/Sidebar';
import CitationModal from '../../components/CitationModal';
import ResearchLockModal from '../../components/ResearchLockModal';
import ReportViewModal from '../../components/ReportViewModal';

import { 
  Send, Sparkles, RefreshCw, Bot, User, Lock, 
  FileText, Globe, ExternalLink, HelpCircle, ArrowRight,
  ShieldCheck, AlertCircle, Plus, Zap
} from 'lucide-react';

import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import rehypeRaw from 'rehype-raw';

export default function DashboardPage() {
  const router = useRouter();

  // Core State
  const [user, setUser] = useState(null);
  const [runs, setRuns] = useState([]);
  const [chatSessions, setChatSessions] = useState([]);
  const [activeSessionId, setActiveSessionId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [fetchingUser, setFetchingUser] = useState(true);

  // Modals & UI State
  const [selectedReportId, setSelectedReportId] = useState(null);
  const [selectedCitation, setSelectedCitation] = useState(null);
  const [showResearchLock, setShowResearchLock] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [skillOverride, setSkillOverride] = useState('');
  const [showNewResearchPrompt, setShowNewResearchPrompt] = useState(false);
  const [newResearchTopic, setNewResearchTopic] = useState('');
  const [researchLaunching, setResearchLaunching] = useState(false);

  const messagesEndRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, loading]);

  // Active Research Run Helper
  const activeRun = runs.find(r => r.status === 'running' || r.status === 'queued');

  // Fetch Auth User & Workspace Data
  const fetchUser = async () => {
    try {
      const res = await fetch(`/api/auth/me`);
      if (!res.ok) {
        router.push('/login');
        return;
      }
      const data = await res.json();
      setUser(data.user);
      fetchRuns();
      fetchChatSessions();
    } catch (err) {
      router.push('/login');
    } finally {
      setFetchingUser(false);
    }
  };

  const fetchRuns = async () => {
    try {
      const res = await fetch(`/api/runs`);
      if (res.ok) {
        const data = await res.json();
        setRuns(data.runs || []);
      }
    } catch (err) {
      console.error('Error fetching runs:', err);
    }
  };

  const fetchChatSessions = async () => {
    try {
      const res = await fetch(`/api/chat/sessions`);
      if (res.ok) {
        const data = await res.json();
        const sessList = data.sessions || [];
        setChatSessions(sessList);
        if (sessList.length > 0 && !activeSessionId) {
          loadSession(sessList[0].id);
        }
      }
    } catch (err) {
      console.error('Error fetching chat sessions:', err);
    }
  };

  const loadSession = async (sessionId) => {
    setActiveSessionId(sessionId);
    setLoading(true);
    try {
      const res = await fetch(`/api/chat/sessions/${sessionId}`);
      if (res.ok) {
        const data = await res.json();
        setMessages(data.messages || []);
      }
    } catch (err) {
      console.error('Error loading session:', err);
    }
    setLoading(false);
  };

  useEffect(() => {
    fetchUser();
    const interval = setInterval(() => {
      fetchRuns();
    }, 4000);
    return () => clearInterval(interval);
  }, []);

  // Handlers for Chat & Research
  const handleNewChat = async () => {
    try {
      const res = await fetch(`/api/chat/sessions`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title: 'New Research Chat' }),
      });
      if (res.ok) {
        const data = await res.json();
        setChatSessions(prev => [data.session, ...prev]);
        setActiveSessionId(data.session.id);
        setMessages([]);
      }
    } catch (err) {
      console.error(err);
    }
  };

  const handleDeleteSession = async (sessionId) => {
    try {
      const res = await fetch(`/api/chat/sessions/${sessionId}`, {
        method: 'DELETE',
      });
      if (res.ok) {
        setChatSessions(prev => prev.filter(s => s.id !== sessionId));
        if (activeSessionId === sessionId) {
          const remaining = chatSessions.filter(s => s.id !== sessionId);
          if (remaining.length > 0) {
            loadSession(remaining[0].id);
          } else {
            setActiveSessionId(null);
            setMessages([]);
          }
        }
      }
    } catch (err) {
      console.error(err);
    }
  };

  const handleSendMessage = async (e) => {
    e?.preventDefault();
    if (!input.trim() || loading) return;

    // RESEARCH LOCK CHECK: If research is running/queued, show popup lock!
    if (activeRun) {
      setShowResearchLock(true);
      return;
    }

    const userText = input.trim();
    setInput('');

    // Optimistic message update
    const userMsg = { role: 'user', content: userText };
    setMessages(prev => [...prev, userMsg]);
    setLoading(true);

    try {
      const res = await fetch(`/api/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: userText,
          session_id: activeSessionId,
        }),
      });

      const data = await res.json();
      if (res.ok) {
        if (data.session_id && data.session_id !== activeSessionId) {
          setActiveSessionId(data.session_id);
          fetchChatSessions();
        }

        setMessages(prev => [
          ...prev,
          {
            role: 'assistant',
            content: data.response,
            citations: data.citations || [],
            action: data.action || null,
            suggested_topic: data.suggested_topic || null,
          },
        ]);
      } else {
        setMessages(prev => [
          ...prev,
          {
            role: 'assistant',
            content: `Error: ${data.detail || 'Failed to generate response.'}`,
          },
        ]);
      }
    } catch (err) {
      setMessages(prev => [
        ...prev,
        {
          role: 'assistant',
          content: 'Network error connecting to assistant server.',
        },
      ]);
    }
    setLoading(false);
  };

  const handleLaunchResearch = async (e) => {
    e.preventDefault();
    if (!newResearchTopic.trim()) return;

    if (activeRun) {
      setShowResearchLock(true);
      return;
    }

    setResearchLaunching(true);
    try {
      const res = await fetch(`/api/runs`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          topic: newResearchTopic.trim(),
          skill_override: skillOverride || null,
        }),
      });

      const data = await res.json();
      if (res.ok) {
        setShowNewResearchPrompt(false);
        setNewResearchTopic('');
        fetchRuns();
        setSelectedReportId(data.run_id);
      }
    } catch (err) {
      console.error(err);
    }
    setResearchLaunching(false);
  };

  const handleCancelRun = (runId) => {
    // Optimistically remove from active state and refresh
    setRuns(prev => prev.map(r => r.id === runId ? { ...r, status: 'cancelled' } : r));
    setTimeout(fetchRuns, 500);
  };

  if (fetchingUser) {
    return (
      <div className="min-h-screen bg-black text-white flex items-center justify-center font-mono text-xs">
        <div className="flex items-center gap-3 p-4 border border-neutral-800 bg-neutral-950">
          <RefreshCw className="w-4 h-4 animate-spin text-white" />
          <span>Authenticating Session...</span>
        </div>
      </div>
    );
  }

  const activeChat = chatSessions.find(s => s.id === activeSessionId);

  return (
    <div className="h-screen w-screen flex bg-black text-white font-sans overflow-hidden selection:bg-white selection:text-black">
      {/* Left Sidebar */}
      <Sidebar
        user={user}
        runs={runs}
        chatSessions={chatSessions}
        activeSessionId={activeSessionId}
        onSelectSession={loadSession}
        onNewChat={handleNewChat}
        onSelectReport={(id) => setSelectedReportId(id)}
        onNewResearch={() => {
          if (activeRun) {
            setShowResearchLock(true);
          } else {
            setShowNewResearchPrompt(true);
          }
        }}
        onDeleteSession={handleDeleteSession}
        collapsed={sidebarCollapsed}
        onToggleCollapse={() => setSidebarCollapsed(!sidebarCollapsed)}
      />

      {/* Main AI Chat Interface */}
      <main className="flex-1 flex flex-col h-full min-w-0 bg-black relative">
        {/* Top Navigation Bar */}
        <header className="h-14 border-b border-neutral-800 px-6 flex items-center justify-between font-mono bg-neutral-950/60 backdrop-blur-sm z-10 flex-shrink-0">
          <div className="flex items-center gap-3 min-w-0">
            <span className="text-xs text-neutral-500 font-bold">CHAT:</span>
            <h1 className="text-xs font-bold text-white uppercase tracking-wider truncate">
              {activeChat ? activeChat.title : 'Market Research Assistant'}
            </h1>
          </div>

          {/* Active Research Indicator Banner */}
          {activeRun && (
            <div 
              onClick={() => setSelectedReportId(activeRun.id)}
              className="hidden md:flex items-center gap-2.5 px-3 py-1 bg-neutral-900 border border-neutral-700 hover:border-white cursor-pointer transition-colors text-xs font-mono"
            >
              <RefreshCw className="w-3.5 h-3.5 animate-spin text-white" />
              <span className="text-neutral-300">
                Research Run <strong className="text-white">#{activeRun.id}</strong> in progress
              </span>
              <span className="px-1.5 py-0.2 bg-white text-black text-[9px] font-bold uppercase">View Stepper</span>
            </div>
          )}
        </header>

        {/* Chat Messages Body */}
        <div className="flex-1 overflow-y-auto p-4 md:p-8 space-y-6 scrollbar-thin">
          {messages.length === 0 ? (
            /* Empty State / Welcome Screen */
            <div className="max-w-2xl mx-auto py-16 text-center space-y-8 font-mono">
              <div className="w-12 h-12 bg-neutral-900 border border-neutral-700 mx-auto flex items-center justify-center text-white">
                <Sparkles className="w-6 h-6" />
              </div>

              <div className="space-y-2">
                <h2 className="text-xl font-bold text-white uppercase tracking-tight">
                  Market Research AI Assistant
                </h2>
                <p className="text-xs text-neutral-400 max-w-md mx-auto leading-relaxed">
                  Ask questions grounded in vector evidence from scraped web pages and past chemical commodity reports.
                </p>
              </div>

              {/* Quick Action Prompt Cards */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-left">
                <button
                  onClick={() => {
                    setInput('What bulk pricing benchmarks do we have for industrial chemicals?');
                  }}
                  className="p-4 bg-neutral-950 border border-neutral-800 hover:border-neutral-700 transition-colors space-y-1.5 text-xs group"
                >
                  <div className="flex items-center gap-2 text-neutral-400 group-hover:text-white">
                    <FileText className="w-4 h-4 text-neutral-500" />
                    <span className="font-bold uppercase">Pricing Benchmarks</span>
                  </div>
                  <p className="text-[11px] text-neutral-500 font-sans">
                    Summarize normalized price ranges across past supplier extractions.
                  </p>
                </button>

                <button
                  onClick={() => {
                    setInput('/reports');
                  }}
                  className="p-4 bg-neutral-950 border border-neutral-800 hover:border-neutral-700 transition-colors space-y-1.5 text-xs group"
                >
                  <div className="flex items-center gap-2 text-neutral-400 group-hover:text-white">
                    <Globe className="w-4 h-4 text-neutral-500" />
                    <span className="font-bold uppercase">List Past Reports</span>
                  </div>
                  <p className="text-[11px] text-neutral-500 font-sans">
                    Execute /reports command to browse completed research runs.
                  </p>
                </button>
              </div>
            </div>
          ) : (
            <div className="max-w-3xl mx-auto space-y-6">
              {messages.map((m, idx) => (
                <div
                  key={idx}
                  className={`flex gap-3 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  {m.role === 'assistant' && (
                    <div className="w-8 h-8 bg-neutral-900 border border-neutral-700 text-white flex items-center justify-center flex-shrink-0 mt-1 font-mono text-xs">
                      <Bot className="w-4 h-4" />
                    </div>
                  )}

                  <div className="space-y-3 max-w-[88%]">
                    {/* Message Card */}
                    <div
                      className={`p-4 text-sm leading-relaxed ${
                        m.role === 'user'
                          ? 'bg-white text-black font-mono border border-white'
                          : 'bg-neutral-950 border border-neutral-800 text-neutral-200 font-sans'
                      }`}
                    >
                      {m.role === 'user' ? (
                        <p className="whitespace-pre-wrap">{m.content}</p>
                      ) : (
                        <div className="markdown-body">
                          <ReactMarkdown
                            remarkPlugins={[remarkGfm]}
                            rehypePlugins={[rehypeRaw]}
                          >
                            {m.content}
                          </ReactMarkdown>
                        </div>
                      )}
                    </div>

                    {/* Research Suggestion Card */}
                    {m.role === 'assistant' && m.action === 'suggest_research' && m.suggested_topic && (
                      <div className="mt-3 p-4 bg-neutral-900 border border-neutral-700 hover:border-white transition-colors space-y-3 font-mono">
                        <div className="flex items-center gap-2 text-xs">
                          <Zap className="w-3.5 h-3.5 text-white flex-shrink-0" />
                          <span className="font-bold text-white uppercase tracking-wider">Research Suggestion</span>
                        </div>
                        <p className="text-[11px] text-neutral-400 leading-relaxed">
                          Suggested topic: <span className="text-white font-bold">&ldquo;{m.suggested_topic}&rdquo;</span>
                        </p>
                        <button
                          onClick={() => {
                            if (activeRun) {
                              setShowResearchLock(true);
                            } else {
                              setNewResearchTopic(m.suggested_topic);
                              setShowNewResearchPrompt(true);
                            }
                          }}
                          className="w-full flex items-center justify-center gap-2 py-2.5 px-4 bg-white text-black text-xs font-bold uppercase tracking-wider hover:bg-neutral-200 transition-colors"
                        >
                          <Sparkles className="w-3.5 h-3.5" />
                          Launch Research Run
                        </button>
                      </div>
                    )}

                    {/* Citations Badges (if present) */}
                    {m.citations && m.citations.length > 0 && (
                      <div className="flex flex-wrap items-center gap-2 pt-1 font-mono text-xs">
                        <span className="text-[10px] text-neutral-500 uppercase tracking-widest font-bold">
                          Citations:
                        </span>
                        {m.citations.map((cite, cIdx) => (
                          <button
                            key={cIdx}
                            onClick={() => setSelectedCitation(cite)}
                            className="inline-flex items-center gap-1.5 px-2.5 py-1 bg-neutral-900 hover:bg-neutral-800 border border-neutral-700 hover:border-white text-[11px] text-neutral-200 transition-colors"
                            title={`View Citation ${cite.id}`}
                          >
                            {cite.type === 'online' ? (
                              <Globe className="w-3 h-3 text-neutral-400" />
                            ) : (
                              <FileText className="w-3 h-3 text-neutral-400" />
                            )}
                            <span className="font-bold">[{cite.id}]</span>
                            <span className="max-w-[120px] truncate text-[10px] text-neutral-400">
                              {cite.title}
                            </span>
                          </button>
                        ))}
                      </div>
                    )}
                  </div>

                  {m.role === 'user' && (
                    <div className="w-8 h-8 bg-white text-black flex items-center justify-center flex-shrink-0 mt-1 font-mono text-xs font-bold">
                      <User className="w-4 h-4" />
                    </div>
                  )}
                </div>
              ))}

              {loading && (
                <div className="flex items-center gap-3 p-4 bg-neutral-950 border border-neutral-800 text-xs font-mono text-neutral-400 max-w-[88%]">
                  <Bot className="w-4 h-4 animate-spin text-white" />
                  <span>Searching vector evidence base & generating reply...</span>
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>
          )}
        </div>

        {/* Bottom Input Area */}
        <div className="p-4 md:p-6 border-t border-neutral-800 bg-black font-mono flex-shrink-0">
          <div className="max-w-3xl mx-auto relative">
            <form onSubmit={handleSendMessage} className="flex items-center gap-3">
              <div className="relative flex-1">
                <input
                  type="text"
                  placeholder={
                    activeRun 
                      ? "⚠️ Research in progress... Input temporarily locked (Click to view notice)"
                      : "Ask a question about past runs, pricing, suppliers, or type /help..."
                  }
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onClick={() => {
                    if (activeRun) setShowResearchLock(true);
                  }}
                  disabled={loading}
                  className="w-full py-3.5 px-4 bg-neutral-950 border border-neutral-800 text-white rounded-none focus:border-white text-xs font-mono disabled:opacity-50"
                />

                {activeRun && (
                  <button
                    type="button"
                    onClick={() => setShowResearchLock(true)}
                    className="absolute right-3 top-3.5 text-neutral-400 hover:text-white"
                    title="Research lock active"
                  >
                    <Lock className="w-4 h-4 text-white" />
                  </button>
                )}
              </div>

              <button
                type="submit"
                disabled={loading || !input.trim()}
                className="btn-primary py-3.5 px-5 rounded-none font-mono text-xs uppercase tracking-wider font-bold flex items-center gap-2 flex-shrink-0"
              >
                <span>Send</span>
                <Send className="w-3.5 h-3.5 text-black" />
              </button>
            </form>

            <div className="flex items-center justify-between text-[10px] text-neutral-500 font-mono mt-2 px-1">
              <span>Press Enter to send message</span>
              <button
                onClick={() => {
                  if (activeRun) {
                    setShowResearchLock(true);
                  } else {
                    setShowNewResearchPrompt(true);
                  }
                }}
                className="hover:text-white underline flex items-center gap-1"
              >
                <Sparkles className="w-3 h-3" /> Launch New Research Run
              </button>
            </div>
          </div>
        </div>
      </main>

      {/* New Research Prompt Modal */}
      {showNewResearchPrompt && (
        <div className="fixed inset-0 z-50 bg-black/85 backdrop-blur-md flex items-center justify-center p-4 font-mono">
          <div className="bg-neutral-950 border border-neutral-700 max-w-lg w-full p-6 shadow-2xl space-y-6">
            <div className="flex items-center justify-between border-b border-neutral-800 pb-3">
              <div className="flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-white" />
                <h3 className="text-xs font-bold text-white uppercase tracking-wider">Launch 9-Stage Research Run</h3>
              </div>
              <button onClick={() => setShowNewResearchPrompt(false)} className="text-neutral-400 hover:text-white p-1">
                ✕
              </button>
            </div>

            <form onSubmit={handleLaunchResearch} className="space-y-4">
              <div className="space-y-1.5">
                <label className="text-xs uppercase font-bold text-neutral-400">Research Topic / Commodity:</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Niacinamide Bulk Pricing in India"
                  value={newResearchTopic}
                  onChange={(e) => setNewResearchTopic(e.target.value)}
                  className="w-full p-3 bg-black border border-neutral-800 text-white text-xs font-mono focus:border-white"
                />
              </div>

              <div className="space-y-1.5">
                <label className="text-xs uppercase font-bold text-neutral-400">Skill Override (Optional):</label>
                <select
                  value={skillOverride}
                  onChange={(e) => setSkillOverride(e.target.value)}
                  className="w-full p-2.5 bg-black border border-neutral-800 text-white text-xs font-mono focus:border-white"
                >
                  <option value="">Auto-Detect Skill</option>
                  <option value="chemical_commodity_pricing">Chemical Commodity Pricing</option>
                  <option value="supplier_discovery">Supplier & Producer Discovery</option>
                  <option value="market_size_estimation">Market Size & CAGR Estimation</option>
                </select>
              </div>

              <div className="flex items-center justify-end gap-3 pt-3 border-t border-neutral-800">
                <button
                  type="button"
                  onClick={() => setShowNewResearchPrompt(false)}
                  className="btn-secondary py-2.5 px-4 text-xs uppercase"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={researchLaunching || !newResearchTopic.trim()}
                  className="btn-primary py-2.5 px-5 text-xs uppercase font-bold flex items-center gap-2"
                >
                  {researchLaunching ? (
                    <>
                      <RefreshCw className="w-3.5 h-3.5 animate-spin text-black" />
                      <span>Enqueueing...</span>
                    </>
                  ) : (
                    <>
                      <Sparkles className="w-3.5 h-3.5 text-black" />
                      <span>Dispatch Agent</span>
                    </>
                  )}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Research Interaction Lock Modal */}
      {showResearchLock && (
        <ResearchLockModal
          activeRun={activeRun}
          onClose={() => setShowResearchLock(false)}
          onViewPipeline={(runId) => setSelectedReportId(runId)}
          onCancelRun={handleCancelRun}
        />
      )}

      {/* Citation Preview Modal */}
      {selectedCitation && (
        <CitationModal
          citation={selectedCitation}
          onClose={() => setSelectedCitation(null)}
          onViewReport={(runId) => setSelectedReportId(runId)}
        />
      )}

      {/* Report View Modal */}
      {selectedReportId && (
        <ReportViewModal
          runId={selectedReportId}
          onClose={() => setSelectedReportId(null)}
        />
      )}
    </div>
  );
}
