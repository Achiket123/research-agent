'use client';

import { useState, useRef, useEffect } from 'react';
import { MessageSquare, Send, Bot, User, X, Sparkles } from 'lucide-react';

export default function ChatWidget() {
  const [isOpen, setIsOpen] = useState(false);
  const [messages, setMessages] = useState([
    { role: 'assistant', content: 'Hello! I am your AI Market Research Assistant. Ask me anything about past reports, pricing, or suppliers, or run commands like /reports.' }
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);

  const messagesEndRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    if (isOpen) {
      scrollToBottom();
    }
  }, [messages, loading, isOpen]);

  const handleSend = async (e) => {
    e.preventDefault();
    if (!input.trim() || loading) return;

    const userMsg = input.trim();
    setInput('');
    setMessages((prev) => [...prev, { role: 'user', content: userMsg }]);
    setLoading(true);

    try {
      const res = await fetch(`/api/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: userMsg }),
      });
      const data = await res.json();
      if (res.ok) {
        setMessages((prev) => [...prev, { role: 'assistant', content: data.response }]);
      } else {
        setMessages((prev) => [...prev, { role: 'assistant', content: `Error: ${data.detail || 'Failed to answer'}` }]);
      }
    } catch (err) {
      setMessages((prev) => [...prev, { role: 'assistant', content: 'Network error connecting to assistant.' }]);
    }
    setLoading(false);
  };

  return (
    <>
      {/* Floating Toggle Button */}
      {!isOpen && (
        <button
          onClick={() => setIsOpen(true)}
          className="fixed bottom-6 right-6 z-40 btn-primary rounded-none p-4 shadow-2xl flex items-center gap-2 font-mono text-xs uppercase tracking-wider border border-white"
        >
          <MessageSquare className="w-4 h-4" />
          <span>Research Assistant</span>
        </button>
      )}

      {/* Slide-out Drawer */}
      {isOpen && (
        <div className="fixed bottom-6 right-6 w-96 h-[540px] z-50 glass-panel shadow-2xl flex flex-col overflow-hidden border border-neutral-700 bg-neutral-950 rounded-none">
          {/* Header - Standardized p-4 */}
          <div className="p-4 bg-black border-b border-neutral-800 flex items-center justify-between font-mono">
            <div className="flex items-center gap-2.5">
              <div className="w-7 h-7 bg-neutral-900 border border-neutral-700 flex items-center justify-center text-white">
                <Sparkles className="w-4 h-4" />
              </div>
              <div>
                <h4 className="text-xs font-bold text-white uppercase tracking-wider">AI Assistant</h4>
                <p className="text-[10px] text-neutral-400">Scoped to database evidence</p>
              </div>
            </div>
            <button onClick={() => setIsOpen(false)} className="text-neutral-400 hover:text-white p-1">
              <X className="w-4 h-4" />
            </button>
          </div>

          {/* Messages Thread - Standardized p-4 */}
          <div className="flex-1 p-4 overflow-y-auto space-y-4">
            {messages.map((m, idx) => (
              <div
                key={idx}
                className={`flex gap-2.5 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}
              >
                {m.role === 'assistant' && (
                  <div className="w-6 h-6 bg-neutral-900 border border-neutral-700 text-white flex items-center justify-center text-xs flex-shrink-0 mt-0.5">
                    <Bot className="w-3.5 h-3.5" />
                  </div>
                )}

                <div
                  className={`p-3 text-xs leading-relaxed max-w-[85%] whitespace-pre-wrap rounded-none ${
                    m.role === 'user'
                      ? 'bg-white text-black font-medium'
                      : 'bg-neutral-900 border border-neutral-700 text-neutral-200'
                  }`}
                >
                  {m.content}
                </div>

                {m.role === 'user' && (
                  <div className="w-6 h-6 bg-white text-black flex items-center justify-center text-xs flex-shrink-0 mt-0.5 font-bold">
                    <User className="w-3.5 h-3.5" />
                  </div>
                )}
              </div>
            ))}

            {loading && (
              <div className="flex items-center gap-2 text-xs font-mono text-neutral-400">
                <Bot className="w-4 h-4 animate-spin text-white" /> Analyzing evidence base...
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>

          {/* Input Form - Standardized p-4 */}
          <form onSubmit={handleSend} className="p-4 bg-black border-t border-neutral-800 flex gap-2 font-mono">
            <input
              type="text"
              placeholder="Ask a question or /reports..."
              value={input}
              onChange={(e) => setInput(e.target.value)}
              disabled={loading}
              className="flex-1 text-xs py-2 px-3 bg-neutral-950 border border-neutral-800 text-white rounded-none focus:border-white disabled:opacity-50 disabled:cursor-not-allowed"
            />
            <button type="submit" disabled={loading} className="btn-primary py-2 px-3 rounded-none">
              <Send className="w-3.5 h-3.5" />
            </button>
          </form>
        </div>
      )}
    </>
  );
}
