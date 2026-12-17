'use client';

import { useState } from 'react';
import Link from 'next/link';
import { 
  Sparkles, Plus, FileText, MessageSquare, Trash2, 
  Search, ShieldAlert, LogOut, ChevronLeft, ChevronRight,
  Clock, CheckCircle2, RefreshCw, AlertCircle
} from 'lucide-react';

export default function Sidebar({
  user,
  runs = [],
  chatSessions = [],
  activeSessionId,
  onSelectSession,
  onNewChat,
  onSelectReport,
  onNewResearch,
  onDeleteSession,
  collapsed,
  onToggleCollapse
}) {
  const [reportSearch, setReportSearch] = useState('');
  const [chatSearch, setChatSearch] = useState('');

  const filteredRuns = runs.filter(r => 
    r.topic.toLowerCase().includes(reportSearch.toLowerCase()) ||
    (r.core_subject && r.core_subject.toLowerCase().includes(reportSearch.toLowerCase()))
  );

  const filteredChats = chatSessions.filter(s => 
    s.title.toLowerCase().includes(chatSearch.toLowerCase())
  );

  return (
    <aside className={`bg-neutral-950 border-r border-neutral-800 flex flex-col h-full transition-all duration-300 relative z-30 select-none ${collapsed ? 'w-16' : 'w-80'}`}>
      {/* Top Header & Branding */}
      <div className="p-4 border-b border-neutral-800 flex items-center justify-between font-mono">
        {!collapsed && (
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 bg-neutral-900 border border-neutral-700 flex items-center justify-center text-white font-bold">
              <Sparkles className="w-4 h-4 text-white" />
            </div>
            <div>
              <span className="font-bold text-xs uppercase tracking-wider text-white">Research<span className="text-neutral-500 font-normal">Agent</span></span>
              <span className="block text-[9px] text-neutral-400 uppercase tracking-widest">Multi-Agent Studio</span>
            </div>
          </div>
        )}
        <button
          onClick={onToggleCollapse}
          className="p-1.5 hover:bg-neutral-900 border border-neutral-800 hover:border-neutral-700 text-neutral-400 hover:text-white transition-colors"
          title={collapsed ? "Expand Sidebar" : "Collapse Sidebar"}
        >
          {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
        </button>
      </div>

      {/* Action Buttons: New Chat & New Research */}
      <div className="p-3 border-b border-neutral-800 space-y-2 font-mono">
        <button
          onClick={onNewChat}
          className="w-full btn-primary py-2.5 px-3 text-xs uppercase tracking-wider flex items-center justify-center gap-2 font-semibold"
          title="Start New Chat"
        >
          <Plus className="w-4 h-4" />
          {!collapsed && <span>New Chat</span>}
        </button>

        <button
          onClick={onNewResearch}
          className="w-full btn-secondary py-2.5 px-3 text-xs uppercase tracking-wider flex items-center justify-center gap-2 border border-neutral-700 hover:border-white"
          title="Launch Research Run"
        >
          <Sparkles className="w-3.5 h-3.5 text-white" />
          {!collapsed && <span>New Research Run</span>}
        </button>
      </div>

      {!collapsed ? (
        <div className="flex-1 overflow-y-auto p-3 space-y-6 scrollbar-thin">
          {/* SECTION 1: GENERATED REPORTS */}
          <div className="space-y-2 font-mono">
            <div className="flex items-center justify-between text-xs font-bold text-neutral-400 uppercase tracking-wider px-1">
              <div className="flex items-center gap-1.5">
                <FileText className="w-3.5 h-3.5 text-white" />
                <span>Generated Reports</span>
              </div>
              <span className="text-[10px] bg-neutral-900 px-1.5 py-0.5 border border-neutral-800 text-neutral-400">
                {runs.length}
              </span>
            </div>

            {runs.length > 5 && (
              <div className="relative my-1">
                <input
                  type="text"
                  placeholder="Filter reports..."
                  value={reportSearch}
                  onChange={(e) => setReportSearch(e.target.value)}
                  className="w-full py-1 px-2.5 bg-black border border-neutral-800 text-white text-[11px] font-mono focus:border-neutral-600"
                />
              </div>
            )}

            {filteredRuns.length === 0 ? (
              <div className="p-3 bg-black/40 border border-neutral-900 text-center text-neutral-600 text-[11px]">
                {runs.length === 0 ? 'No research reports generated yet.' : 'No matching reports found.'}
              </div>
            ) : (
              <div className="space-y-1">
                {filteredRuns.map((run) => (
                  <button
                    key={run.id}
                    onClick={() => onSelectReport(run.id)}
                    className="w-full text-left p-2.5 bg-neutral-950 hover:bg-neutral-900 border border-neutral-900 hover:border-neutral-700 transition-colors group flex items-start justify-between gap-2"
                  >
                    <div className="space-y-1 min-w-0 flex-1">
                      <div className="flex items-center gap-1.5">
                        <span className="text-[10px] text-neutral-500 font-bold">#{run.id}</span>
                        <span className={`text-[9px] px-1 py-0.2 uppercase border font-bold ${
                          run.status === 'succeeded'
                            ? 'bg-neutral-900 text-neutral-300 border-neutral-700'
                            : run.status === 'running'
                            ? 'bg-white text-black border-white animate-pulse'
                            : 'bg-black text-neutral-500 border-neutral-800'
                        }`}>
                          {run.status}
                        </span>
                      </div>
                      <p className="text-xs text-neutral-200 group-hover:text-white truncate font-sans font-medium">
                        {run.topic}
                      </p>
                      <span className="text-[10px] text-neutral-500 block">
                        {new Date(run.created_at).toLocaleDateString()}
                      </span>
                    </div>
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* SECTION 2: PAST CHATS */}
          <div className="space-y-2 font-mono">
            <div className="flex items-center justify-between text-xs font-bold text-neutral-400 uppercase tracking-wider px-1">
              <div className="flex items-center gap-1.5">
                <MessageSquare className="w-3.5 h-3.5 text-white" />
                <span>Past Chats</span>
              </div>
              <span className="text-[10px] bg-neutral-900 px-1.5 py-0.5 border border-neutral-800 text-neutral-400">
                {chatSessions.length}
              </span>
            </div>

            {chatSessions.length > 5 && (
              <div className="relative my-1">
                <input
                  type="text"
                  placeholder="Filter chats..."
                  value={chatSearch}
                  onChange={(e) => setChatSearch(e.target.value)}
                  className="w-full py-1 px-2.5 bg-black border border-neutral-800 text-white text-[11px] font-mono focus:border-neutral-600"
                />
              </div>
            )}

            {filteredChats.length === 0 ? (
              <div className="p-3 bg-black/40 border border-neutral-900 text-center text-neutral-600 text-[11px]">
                {chatSessions.length === 0 ? 'No past chat history.' : 'No matching chats found.'}
              </div>
            ) : (
              <div className="space-y-1">
                {filteredChats.map((sess) => {
                  const isActive = sess.id === activeSessionId;
                  return (
                    <div
                      key={sess.id}
                      className={`group relative flex items-center justify-between border transition-colors ${
                        isActive
                          ? 'bg-neutral-900 border-white text-white'
                          : 'bg-neutral-950 hover:bg-neutral-900 border-neutral-900 hover:border-neutral-800 text-neutral-300'
                      }`}
                    >
                      <button
                        onClick={() => onSelectSession(sess.id)}
                        className="w-full text-left p-2.5 min-w-0 pr-8"
                      >
                        <p className="text-xs truncate font-sans font-medium">
                          {sess.title}
                        </p>
                        <span className="text-[10px] text-neutral-500 block font-mono">
                          {new Date(sess.updated_at).toLocaleDateString()}
                        </span>
                      </button>

                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          onDeleteSession(sess.id);
                        }}
                        className="absolute right-2 p-1 text-neutral-600 hover:text-white opacity-0 group-hover:opacity-100 transition-opacity"
                        title="Delete chat thread"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      ) : (
        /* Collapsed Sidebar View */
        <div className="flex-1 overflow-y-auto p-2 space-y-4 text-center">
          <div className="py-2 border-b border-neutral-900">
            <FileText className="w-5 h-5 mx-auto text-neutral-400" />
            <span className="text-[9px] text-neutral-500 font-mono block mt-1">{runs.length}</span>
          </div>
          <div className="py-2">
            <MessageSquare className="w-5 h-5 mx-auto text-neutral-400" />
            <span className="text-[9px] text-neutral-500 font-mono block mt-1">{chatSessions.length}</span>
          </div>
        </div>
      )}

      {/* Footer Profile & Admin */}
      <div className="p-3 border-t border-neutral-800 bg-black font-mono">
        {!collapsed ? (
          <div className="flex items-center justify-between text-xs">
            <div className="min-w-0">
              <p className="text-white font-bold truncate text-[11px]">{user?.email}</p>
              <span className="text-[9px] text-neutral-400 uppercase tracking-widest block">
                {user?.role === 'admin' ? '🛡️ Admin Account' : 'Customer Account'}
              </span>
            </div>

            <div className="flex items-center gap-1.5">
              {user?.role === 'admin' && (
                <Link href="/admin" className="p-1.5 text-neutral-400 hover:text-white border border-neutral-800 hover:border-neutral-700 bg-neutral-950" title="Admin Portal">
                  <ShieldAlert className="w-3.5 h-3.5" />
                </Link>
              )}
              <button
                onClick={async () => {
                  await fetch(`/api/auth/logout`, { method: 'POST' });
                  window.location.href = '/login';
                }}
                className="p-1.5 text-neutral-400 hover:text-white border border-neutral-800 hover:border-neutral-700 bg-neutral-950"
                title="Log Out"
              >
                <LogOut className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        ) : (
          <div className="text-center">
            <button
              onClick={async () => {
                await fetch(`/api/auth/logout`, { method: 'POST' });
                window.location.href = '/login';
              }}
              className="p-2 text-neutral-400 hover:text-white"
              title="Log Out"
            >
              <LogOut className="w-4 h-4 mx-auto" />
            </button>
          </div>
        )}
      </div>
    </aside>
  );
}
