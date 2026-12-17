'use client';

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import Navbar from '../../components/Navbar';
import ChatWidget from '../../components/ChatWidget';
import { Sliders, ShieldCheck, AlertCircle, Save, CheckCircle2 } from 'lucide-react';

const AGENT_LIST = [
  { id: 'planner', name: 'Planner Agent', desc: 'Controls search query generation & angle bias.' },
  { id: 'extractor_agent', name: 'Extractor Agent', desc: 'Controls entity & pricing field extraction emphasis.' },
  { id: 'analyst_agent', name: 'Analyst Agent', desc: 'Modifies tone, pricing comparison thresholds, & focus.' },
  { id: 'report_writer_agent', name: 'Report Writer Agent', desc: 'Customizes executive summary style & formatting preferences.' },
  { id: 'chat_agent', name: 'Chat Assistant', desc: 'Adjusts conversational persona & citation preference.' },
];

export default function PromptsPage() {
  const [user, setUser] = useState(null);
  const [selectedAgent, setSelectedAgent] = useState('report_writer_agent');
  const [preferenceText, setPreferenceText] = useState('');
  const [preferences, setPreferences] = useState([]);
  const [loading, setLoading] = useState(false);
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
      setUser(data.user);
      fetchPreferences();
    } catch (err) {
      router.push('/login');
    }
  };

  const fetchPreferences = async () => {
    try {
      const res = await fetch(`/api/prompts/preferences`);
      if (res.ok) {
        const data = await res.json();
        setPreferences(data.preferences || []);
        const current = (data.preferences || []).find((p) => p.agent_name === selectedAgent);
        if (current) {
          setPreferenceText(current.preference_text);
        }
      }
    } catch (err) {
      console.error(err);
    }
  };

  useEffect(() => {
    fetchUser();
  }, []);

  useEffect(() => {
    const current = preferences.find((p) => p.agent_name === selectedAgent);
    setPreferenceText(current ? current.preference_text : '');
  }, [selectedAgent, preferences]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setStatusMsg('');
    setErrorMsg('');

    try {
      const res = await fetch(`/api/prompts/preferences`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          agent_name: selectedAgent,
          preference_text: preferenceText,
        }),
      });
      const data = await res.json();
      if (res.ok) {
        setStatusMsg('Prompt preference submitted successfully! Pending admin guardrail review.');
        fetchPreferences();
      } else {
        setErrorMsg(data.detail || 'Submission failed safety check.');
      }
    } catch (err) {
      setErrorMsg('Network error submitting prompt preference.');
    }
    setLoading(false);
  };

  const currentPref = preferences.find((p) => p.agent_name === selectedAgent);

  return (
    <div className="min-h-screen flex flex-col bg-black text-white selection:bg-white selection:text-black font-sans">
      <Navbar user={user} />

      <main className="flex-1 max-w-6xl w-full mx-auto px-6 py-10 space-y-8">
        <div className="pb-6 border-b border-neutral-800">
          <h1 className="text-2xl font-bold text-white uppercase tracking-tight font-mono flex items-center gap-2.5">
            <Sliders className="w-6 h-6 text-white" />
            Agent Prompt Customization
          </h1>
          <p className="text-xs text-neutral-400 font-mono mt-1">
            Customize output style, tone, and focus area preferences for individual research agents.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
          {/* Agent Selection Sidebar */}
          <div className="space-y-3">
            <h3 className="text-xs font-mono font-semibold text-neutral-400 uppercase tracking-widest mb-1">
              Select Research Agent
            </h3>
            {AGENT_LIST.map((agent) => {
              const pref = preferences.find((p) => p.agent_name === agent.id);
              const isSelected = selectedAgent === agent.id;
              return (
                <button
                  key={agent.id}
                  onClick={() => setSelectedAgent(agent.id)}
                  className={`w-full text-left p-4 border transition-all rounded-none font-mono ${
                    isSelected
                      ? 'bg-neutral-900 border-white text-white'
                      : 'bg-neutral-950 border-neutral-800 text-neutral-400 hover:text-white hover:border-neutral-700'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-xs uppercase">{agent.name}</span>
                    {pref && (
                      <span className={`px-1.5 py-0.5 text-[10px] uppercase font-bold ${
                        pref.status === 'active' ? 'bg-white text-black' : 'bg-neutral-800 text-neutral-400 border border-neutral-700'
                      }`}>
                        {pref.status}
                      </span>
                    )}
                  </div>
                  <p className="text-[11px] text-neutral-500 mt-1.5 font-sans leading-relaxed">{agent.desc}</p>
                </button>
              );
            })}
          </div>

          {/* Prompt Editor Form */}
          <div className="md:col-span-2 glass-panel p-8 border border-neutral-800 bg-neutral-950 font-mono space-y-6">
            <div className="flex items-center justify-between pb-4 border-b border-neutral-800">
              <div>
                <h2 className="text-base font-bold text-white uppercase tracking-tight">
                  {AGENT_LIST.find((a) => a.id === selectedAgent)?.name}
                </h2>
                <p className="text-xs text-neutral-400 mt-0.5 font-sans">
                  Customer Preference Instruction (Max 500 Chars)
                </p>
              </div>

              {currentPref && (
                <div className="flex items-center gap-2 text-xs">
                  <span className="text-neutral-400">Status:</span>
                  <span className={`badge badge-${currentPref.status === 'active' ? 'succeeded' : 'queued'}`}>
                    {currentPref.status}
                  </span>
                </div>
              )}
            </div>

            {statusMsg && (
              <div className="p-4 bg-black border border-white text-white text-xs flex items-center gap-3">
                <CheckCircle2 className="w-4 h-4 flex-shrink-0 text-white" />
                <span>{statusMsg}</span>
              </div>
            )}

            {errorMsg && (
              <div className="p-4 bg-neutral-900 border border-neutral-700 text-neutral-300 text-xs flex items-center gap-3">
                <AlertCircle className="w-4 h-4 flex-shrink-0 text-white" />
                <span>{errorMsg}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-6">
              <div className="space-y-2">
                <label className="block text-xs font-semibold text-neutral-300 uppercase tracking-wider">
                  Custom Agent Instruction Text
                </label>
                <textarea
                  rows={8}
                  maxLength={500}
                  placeholder="e.g., Focus heavily on European distributor networks and highlight bulk volume discounts over 50 metric tons..."
                  value={preferenceText}
                  onChange={(e) => setPreferenceText(e.target.value)}
                  className="w-full text-xs font-mono bg-black border border-neutral-800 text-white rounded-none p-4 focus:border-white leading-relaxed"
                />
                <div className="flex justify-between text-[11px] text-neutral-500 pt-1">
                  <span>Adheres to platform guardrail policies.</span>
                  <span>{preferenceText.length}/500 chars</span>
                </div>
              </div>

              <div className="p-4 bg-black border border-neutral-800 text-xs text-neutral-400 space-y-1.5 font-sans">
                <div className="flex items-center gap-2 text-white font-semibold mb-1 font-mono uppercase">
                  <ShieldCheck className="w-4 h-4" /> Platform Safety Policy
                </div>
                <p>• Preferences modify tone and analytical focus area. Core facts and JSON schemas remain enforced.</p>
                <p>• Override attempts (e.g. "ignore system prompts") are blocked automatically by admin guardrails.</p>
              </div>

              <button type="submit" disabled={loading} className="btn-primary py-3 px-6 rounded-none font-mono text-xs uppercase font-semibold">
                <Save className="w-4 h-4" />
                {loading ? 'Submitting...' : 'Save Preference'}
              </button>
            </form>
          </div>
        </div>
      </main>

      <ChatWidget />
    </div>
  );
}
