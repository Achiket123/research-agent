'use client';

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import Navbar from '../../components/Navbar';
import ChatWidget from '../../components/ChatWidget';
import { Shield, Users, FileCode, CheckCircle, XCircle, Plus, Trash2, History } from 'lucide-react';

export default function AdminPage() {
  const [user, setUser] = useState(null);
  const [tab, setTab] = useState('preferences');
  
  const [usersList, setUsersList] = useState([]);
  const [templates, setTemplates] = useState([]);
  const [preferences, setPreferences] = useState([]);
  const [guardrails, setGuardrails] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);

  const [selectedAgent, setSelectedAgent] = useState('report_writer_agent');
  const [coreText, setCoreText] = useState('');
  const [ruleType, setRuleType] = useState('blocked_keyword');
  const [ruleValue, setRuleValue] = useState('');

  const [statusMsg, setStatusMsg] = useState('');
  const [errorMsg, setErrorMsg] = useState('');
  const router = useRouter();

  const fetchUser = async () => {
    try {
      const res = await fetch(`/api/auth/me`);
      if (!res.ok) {
        router.push('/login');
        return;
      }
      const data = await res.json();
      if (data.user.role !== 'admin') {
        router.push('/dashboard');
        return;
      }
      setUser(data.user);
      loadAllAdminData();
    } catch (err) {
      router.push('/login');
    }
  };

  const loadAllAdminData = async () => {
    fetchUsers();
    fetchTemplates();
    fetchPreferences();
    fetchGuardrails();
    fetchAuditLogs();
  };

  const fetchUsers = async () => {
    const res = await fetch(`/api/admin/users`);
    if (res.ok) setUsersList((await res.json()).users || []);
  };

  const fetchTemplates = async () => {
    const res = await fetch(`/api/admin/prompt-templates`);
    if (res.ok) {
      const data = await res.json();
      setTemplates(data.templates || []);
      const cur = (data.templates || []).find((t) => t.agent_name === selectedAgent);
      if (cur) setCoreText(cur.core_instructions);
    }
  };

  const fetchPreferences = async () => {
    const res = await fetch(`/api/admin/prompt-preferences`);
    if (res.ok) setPreferences((await res.json()).preferences || []);
  };

  const fetchGuardrails = async () => {
    const res = await fetch(`/api/admin/guardrails`);
    if (res.ok) setGuardrails((await res.json()).guardrails || []);
  };

  const fetchAuditLogs = async () => {
    const res = await fetch(`/api/admin/audit-logs`);
    if (res.ok) setAuditLogs((await res.json()).audit_logs || []);
  };

  useEffect(() => {
    fetchUser();
  }, []);

  useEffect(() => {
    const cur = templates.find((t) => t.agent_name === selectedAgent);
    if (cur) setCoreText(cur.core_instructions);
  }, [selectedAgent, templates]);

  const handleUpdateTemplate = async (e) => {
    e.preventDefault();
    setStatusMsg('');
    setErrorMsg('');
    try {
      const res = await fetch(`/api/admin/prompt-templates/${selectedAgent}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ core_instructions: coreText }),
      });
      if (res.ok) {
        setStatusMsg(`Updated core prompt for agent ${selectedAgent}`);
        fetchTemplates();
        fetchAuditLogs();
      } else {
        setErrorMsg('Failed to update core template');
      }
    } catch (err) {
      setErrorMsg('Error updating template');
    }
  };

  const handleSetPreferenceStatus = async (prefId, newStatus) => {
    try {
      const res = await fetch(`/api/admin/prompt-preferences/${prefId}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status: newStatus }),
      });
      if (res.ok) {
        fetchPreferences();
        fetchAuditLogs();
      }
    } catch (err) {
      console.error(err);
    }
  };

  const handleAddGuardrail = async (e) => {
    e.preventDefault();
    if (!ruleValue.trim()) return;
    try {
      const res = await fetch(`/api/admin/guardrails`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ rule_type: ruleType, value: ruleValue.trim() }),
      });
      if (res.ok) {
        setRuleValue('');
        fetchGuardrails();
      }
    } catch (err) {
      console.error(err);
    }
  };

  const handleDeleteGuardrail = async (ruleId) => {
    try {
      await fetch(`/api/admin/guardrails/${ruleId}`, { method: 'DELETE' });
      fetchGuardrails();
    } catch (err) {
      console.error(err);
    }
  };

  const handleToggleUserRole = async (userId, currentRole) => {
    const newRole = currentRole === 'admin' ? 'customer' : 'admin';
    try {
      const res = await fetch(`/api/admin/users/${userId}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ role: newRole }),
      });
      if (res.ok) fetchUsers();
    } catch (err) {
      console.error(err);
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-black text-white selection:bg-white selection:text-black font-sans">
      <Navbar user={user} />

      <main className="flex-1 max-w-6xl w-full mx-auto px-6 py-10 space-y-8">
        <div className="pb-6 border-b border-neutral-800 flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-white uppercase tracking-tight font-mono flex items-center gap-2.5">
              <Shield className="w-6 h-6 text-white" />
              Admin Governance Console
            </h1>
            <p className="text-xs text-neutral-400 font-mono mt-1">
              Manage agent prompt templates, review user preferences, enforce guardrails, and monitor audit logs.
            </p>
          </div>
        </div>

        {/* Tab Navigation */}
        <div className="flex flex-wrap gap-2 border-b border-neutral-800 pb-3 font-mono text-xs">
          <button
            onClick={() => setTab('preferences')}
            className={`px-4 py-2.5 rounded-none font-semibold flex items-center gap-2 uppercase tracking-wider transition-all ${
              tab === 'preferences' ? 'bg-neutral-900 text-white border border-neutral-700' : 'text-neutral-400 hover:text-white hover:bg-neutral-900/50'
            }`}
          >
            <CheckCircle className="w-4 h-4" /> User Preferences ({preferences.filter(p => p.status === 'pending_review').length} Pending)
          </button>

          <button
            onClick={() => setTab('templates')}
            className={`px-4 py-2.5 rounded-none font-semibold flex items-center gap-2 uppercase tracking-wider transition-all ${
              tab === 'templates' ? 'bg-neutral-900 text-white border border-neutral-700' : 'text-neutral-400 hover:text-white hover:bg-neutral-900/50'
            }`}
          >
            <FileCode className="w-4 h-4" /> Agent Prompt Templates
          </button>

          <button
            onClick={() => setTab('guardrails')}
            className={`px-4 py-2.5 rounded-none font-semibold flex items-center gap-2 uppercase tracking-wider transition-all ${
              tab === 'guardrails' ? 'bg-neutral-900 text-white border border-neutral-700' : 'text-neutral-400 hover:text-white hover:bg-neutral-900/50'
            }`}
          >
            <Shield className="w-4 h-4" /> Safety Guardrails ({guardrails.length})
          </button>

          <button
            onClick={() => setTab('users')}
            className={`px-4 py-2.5 rounded-none font-semibold flex items-center gap-2 uppercase tracking-wider transition-all ${
              tab === 'users' ? 'bg-neutral-900 text-white border border-neutral-700' : 'text-neutral-400 hover:text-white hover:bg-neutral-900/50'
            }`}
          >
            <Users className="w-4 h-4" /> User Accounts ({usersList.length})
          </button>

          <button
            onClick={() => setTab('audit')}
            className={`px-4 py-2.5 rounded-none font-semibold flex items-center gap-2 uppercase tracking-wider transition-all ${
              tab === 'audit' ? 'bg-neutral-900 text-white border border-neutral-700' : 'text-neutral-400 hover:text-white hover:bg-neutral-900/50'
            }`}
          >
            <History className="w-4 h-4" /> Immutable Audit Trail
          </button>
        </div>

        {/* TAB 1: User Preferences Review */}
        {tab === 'preferences' && (
          <div className="space-y-4">
            {preferences.length === 0 ? (
              <div className="glass-panel p-12 text-center text-neutral-400 text-xs font-mono border border-neutral-800 bg-neutral-950">
                No user prompt preferences submitted yet.
              </div>
            ) : (
              preferences.map((p) => (
                <div key={p.id} className="glass-panel p-6 flex flex-col md:flex-row md:items-center justify-between gap-4 border border-neutral-800 bg-neutral-950">
                  <div className="space-y-2 flex-1">
                    <div className="flex items-center gap-3 font-mono">
                      <span className="font-bold text-white text-sm uppercase">{p.agent_name}</span>
                      <span className="text-xs text-neutral-400">• {p.user_email}</span>
                      <span className={`badge badge-${p.status === 'active' ? 'succeeded' : p.status === 'rejected' ? 'failed' : 'queued'}`}>
                        {p.status}
                      </span>
                    </div>
                    <p className="text-xs text-neutral-300 bg-black p-4 border border-neutral-800 font-mono leading-relaxed">
                      "{p.preference_text}"
                    </p>
                  </div>

                  <div className="flex items-center gap-2 flex-shrink-0">
                    <button
                      onClick={() => handleSetPreferenceStatus(p.id, 'active')}
                      className="btn-primary py-2 px-4 text-xs rounded-none font-mono uppercase"
                    >
                      <CheckCircle className="w-4 h-4 text-black" /> Approve
                    </button>

                    <button
                      onClick={() => handleSetPreferenceStatus(p.id, 'rejected')}
                      className="btn-secondary py-2 px-4 text-xs rounded-none font-mono uppercase"
                    >
                      <XCircle className="w-4 h-4 text-white" /> Reject
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        )}

        {/* TAB 2: Core Templates Editor */}
        {tab === 'templates' && (
          <div className="glass-panel p-8 border border-neutral-800 bg-neutral-950 space-y-6">
            {statusMsg && <div className="p-4 bg-black border border-white text-white text-xs font-mono">{statusMsg}</div>}
            {errorMsg && <div className="p-4 bg-neutral-900 border border-neutral-700 text-neutral-300 text-xs font-mono">{errorMsg}</div>}

            <form onSubmit={handleUpdateTemplate} className="space-y-6 font-mono">
              <div className="flex items-center gap-4">
                <label className="text-xs font-semibold text-neutral-300 uppercase">Select Target Agent:</label>
                <select
                  value={selectedAgent}
                  onChange={(e) => setSelectedAgent(e.target.value)}
                  className="py-2 px-4 text-xs bg-black border border-neutral-800 text-white rounded-none focus:border-white"
                >
                  <option value="planner">Planner Agent</option>
                  <option value="extractor_agent">Extractor Agent</option>
                  <option value="analyst_agent">Analyst Agent</option>
                  <option value="fact_checker_agent">Fact Checker Agent</option>
                  <option value="report_writer_agent">Report Writer Agent</option>
                  <option value="chat_agent">Chat Assistant</option>
                </select>
              </div>

              <div className="space-y-2">
                <label className="block text-xs font-semibold text-neutral-300 uppercase">
                  Immutable Core Instructions for [{selectedAgent}]
                </label>
                <textarea
                  rows={12}
                  value={coreText}
                  onChange={(e) => setCoreText(e.target.value)}
                  className="w-full text-xs font-mono bg-black border border-neutral-800 text-white rounded-none p-4 focus:border-white leading-relaxed"
                />
              </div>

              <button type="submit" className="btn-primary py-3 px-6 text-xs rounded-none font-mono uppercase font-semibold">
                Save Core Template
              </button>
            </form>
          </div>
        )}

        {/* TAB 3: Guardrail Rules */}
        {tab === 'guardrails' && (
          <div className="space-y-6">
            <div className="glass-panel p-6 border border-neutral-800 bg-neutral-950 font-mono space-y-4">
              <h3 className="text-sm font-bold text-white uppercase tracking-wider">Add Guardrail Rule</h3>
              <form onSubmit={handleAddGuardrail} className="flex flex-col sm:flex-row gap-3">
                <select
                  value={ruleType}
                  onChange={(e) => setRuleType(e.target.value)}
                  className="text-xs py-2.5 px-3 bg-black border border-neutral-800 text-white rounded-none"
                >
                  <option value="blocked_keyword">Blocked Keyword / Phrase</option>
                  <option value="max_length">Max Character Length</option>
                  <option value="disabled_agent">Disable Agent Preferences</option>
                </select>

                <input
                  type="text"
                  placeholder="Value (e.g. phrase to block or char limit)..."
                  value={ruleValue}
                  onChange={(e) => setRuleValue(e.target.value)}
                  className="flex-1 text-xs py-2.5 px-3 bg-black border border-neutral-800 text-white rounded-none focus:border-white"
                />

                <button type="submit" className="btn-primary py-2.5 px-5 text-xs rounded-none font-mono uppercase font-semibold">
                  <Plus className="w-4 h-4 text-black" /> Add Rule
                </button>
              </form>
            </div>

            <div className="glass-panel p-6 border border-neutral-800 bg-neutral-950 font-mono space-y-4">
              <h3 className="text-sm font-bold text-white uppercase tracking-wider">Active Platform Guardrails</h3>
              <div className="space-y-2">
                {guardrails.map((g) => (
                  <div key={g.id} className="flex items-center justify-between p-4 bg-black border border-neutral-800 text-xs">
                    <div>
                      <span className="font-bold text-white uppercase tracking-wide mr-3">{g.rule_type}</span>
                      <span className="text-neutral-300 font-mono">"{g.value}"</span>
                    </div>
                    <button
                      onClick={() => handleDeleteGuardrail(g.id)}
                      className="text-neutral-500 hover:text-white p-1 transition-colors"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* TAB 4: User Roles */}
        {tab === 'users' && (
          <div className="glass-panel p-6 border border-neutral-800 bg-neutral-950 font-mono space-y-4">
            <h3 className="text-sm font-bold text-white uppercase tracking-wider">User Account Governance</h3>
            <div className="space-y-2">
              {usersList.map((u) => (
                <div key={u.id} className="flex items-center justify-between p-4 bg-black border border-neutral-800 text-xs">
                  <div>
                    <span className="font-semibold text-white mr-3">{u.email}</span>
                    <span className="text-neutral-500">• Registered: {new Date(u.created_at).toLocaleDateString()}</span>
                  </div>

                  <div className="flex items-center gap-3">
                    <span className={`badge badge-${u.role === 'admin' ? 'succeeded' : 'queued'}`}>
                      {u.role}
                    </span>
                    <button
                      onClick={() => handleToggleUserRole(u.id, u.role)}
                      className="btn-secondary py-1.5 px-3 text-xs rounded-none font-mono uppercase"
                    >
                      Toggle Role
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* TAB 5: Audit Logs */}
        {tab === 'audit' && (
          <div className="glass-panel p-6 border border-neutral-800 bg-neutral-950 font-mono space-y-4">
            <h3 className="text-sm font-bold text-white uppercase tracking-wider">Immutable Security Audit Trail</h3>
            <div className="space-y-2 font-mono text-[11px]">
              {auditLogs.map((log) => (
                <div key={log.id} className="p-4 bg-black border border-neutral-800 space-y-1">
                  <div className="flex items-center justify-between text-neutral-400">
                    <span>[{new Date(log.created_at).toLocaleString()}] Action: <strong className="text-white">{log.action}</strong></span>
                    <span>Agent: {log.agent_name}</span>
                  </div>
                  {log.user_email && <div className="text-neutral-400">User Email: {log.user_email}</div>}
                  {log.new_text && <div className="text-neutral-300 truncate pt-1">Text: "{log.new_text}"</div>}
                </div>
              ))}
            </div>
          </div>
        )}
      </main>

      <ChatWidget />
    </div>
  );
}
