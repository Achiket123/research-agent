'use client';

import { useState, useEffect } from 'react';
import { useParams, useRouter } from 'next/navigation';
import Link from 'next/link';
import Navbar from '../../../components/Navbar';
import StageStepper from '../../../components/StageStepper';
import ChatWidget from '../../../components/ChatWidget';
import { ArrowLeft, Download, RefreshCw, FileText, AlertTriangle } from 'lucide-react';

import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import rehypeRaw from 'rehype-raw';

export default function RunDetailsPage() {
  const params = useParams();
  const router = useRouter();
  const runId = params.id;

  const [user, setUser] = useState(null);
  const [runData, setRunData] = useState(null);
  const [statusData, setStatusData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const fetchUser = async () => {
    try {
      const res = await fetch(`/api/auth/me`);
      if (!res.ok) {
        router.push('/login');
        return;
      }
      const data = await res.json();
      setUser(data.user);
      fetchRunDetails();
    } catch (err) {
      router.push('/login');
    }
  };

  const fetchRunDetails = async () => {
    try {
      const res = await fetch(`/api/runs/${runId}`);
      if (res.ok) {
        const data = await res.json();
        setRunData(data);
      } else {
        setError('Failed to fetch research run details or access denied.');
      }
    } catch (err) {
      setError('Network error loading research run.');
    }
    setLoading(false);
  };

  const fetchStatus = async () => {
    try {
      const res = await fetch(`/api/runs/${runId}/status`);
      if (res.ok) {
        const data = await res.json();
        setStatusData(data);
        if (data.status === 'succeeded' && runData?.run?.status !== 'succeeded') {
          fetchRunDetails();
        }
      }
    } catch (err) {
      console.error(err);
    }
  };

  useEffect(() => {
    fetchUser();
  }, [runId]);

  useEffect(() => {
    fetchStatus();
    const interval = setInterval(fetchStatus, 3000);
    return () => clearInterval(interval);
  }, [runId]);

  const currentStatus = statusData?.status || runData?.run?.status || 'queued';
  const currentStage = statusData?.current_stage || runData?.job?.current_stage || 'select_skill';

  return (
    <div className="min-h-screen flex flex-col bg-black text-white selection:bg-white selection:text-black font-sans">
      <Navbar user={user} />

      <main className="flex-1 max-w-6xl w-full mx-auto px-6 py-10 space-y-6">
        <Link href="/dashboard" className="inline-flex items-center gap-2 text-xs font-mono uppercase tracking-wider text-neutral-400 hover:text-white transition-colors">
          <ArrowLeft className="w-4 h-4" /> Back to Research Studio
        </Link>

        {loading ? (
          <div className="glass-panel p-12 text-center text-neutral-400 font-mono text-xs border border-neutral-800 bg-neutral-950">
            Loading research run #{runId}...
          </div>
        ) : error ? (
          <div className="glass-panel p-8 text-center text-white border border-neutral-800 bg-neutral-950 font-mono space-y-2">
            <AlertTriangle className="w-8 h-8 mx-auto text-white" />
            <p className="font-semibold text-xs">{error}</p>
          </div>
        ) : (
          <div className="space-y-6">
            {/* Header info card */}
            <div className="glass-panel p-8 flex flex-col md:flex-row md:items-center justify-between gap-6 border border-neutral-800 bg-neutral-950">
              <div className="space-y-2">
                <div className="flex items-center gap-3 text-xs text-neutral-400 font-mono">
                  <span className="font-bold text-white">RUN #{runId}</span>
                  <span>•</span>
                  <span>{new Date(runData.run.created_at).toLocaleString()}</span>
                </div>
                <h1 className="text-2xl md:text-3xl font-bold text-white tracking-tight">{runData.run.topic}</h1>
                <p className="text-xs text-neutral-400 font-mono">
                  Core Commodity Subject: <strong className="text-neutral-200">{runData.run.core_subject || 'Determining...'}</strong>
                </p>
              </div>

              <div className="flex items-center gap-3 flex-shrink-0">
                {runData.download_url ? (
                  <a
                    href={runData.download_url}
                    target="_blank"
                    rel="noreferrer"
                    className="btn-primary py-3 px-5 text-xs font-mono uppercase tracking-wider rounded-none font-semibold"
                  >
                    <Download className="w-4 h-4 text-black" /> Download PDF Report
                  </a>
                ) : (
                  <button
                    disabled
                    className="btn-secondary py-3 px-5 text-xs font-mono uppercase tracking-wider rounded-none opacity-50 cursor-not-allowed"
                  >
                    <Download className="w-4 h-4" /> PDF Generating...
                  </button>
                )}
              </div>
            </div>

            {/* Stage Stepper */}
            <StageStepper currentStage={currentStage} status={currentStatus} />

            {/* Worker Error Warning if failed */}
            {statusData?.error && (
              <div className="p-4 bg-black border border-white text-neutral-300 text-xs font-mono space-y-1">
                <strong className="block text-white font-bold uppercase">Worker Error Notice:</strong>
                <p>{statusData.error}</p>
              </div>
            )}

            {/* Report Content */}
            <div className="glass-panel p-8 md:p-10 border border-neutral-800 bg-neutral-950 space-y-6">
              <div className="flex items-center justify-between pb-4 border-b border-neutral-800">
                <h2 className="text-base font-bold text-white uppercase tracking-tight flex items-center gap-2.5 font-mono">
                  <FileText className="w-5 h-5 text-white" />
                  Generated Market Research Report
                </h2>
                <span className="text-xs font-mono text-neutral-500">
                  MARKDOWN & STRUCTURED FIGURES
                </span>
              </div>

              {runData.run.report_markdown ? (
                <div className="markdown-body">
                  <ReactMarkdown
                    remarkPlugins={[remarkGfm]}
                    rehypePlugins={[rehypeRaw]}
                    components={{
                      h1: ({ node, ...props }) => (
                        <h1 className="text-2xl font-bold text-white my-4 uppercase tracking-tight font-mono border-b border-neutral-800 pb-2" {...props} />
                      ),
                      h2: ({ node, ...props }) => (
                        <h2 className="text-xl font-semibold text-neutral-200 my-4 font-mono border-b border-neutral-800 pb-1" {...props} />
                      ),
                      h3: ({ node, ...props }) => (
                        <h3 className="text-lg font-medium text-neutral-300 my-3 font-mono" {...props} />
                      ),
                      p: ({ node, ...props }) => (
                        <p className="text-neutral-300 my-3 leading-relaxed" {...props} />
                      ),
                      ul: ({ node, ...props }) => (
                        <ul className="list-disc pl-6 my-3 space-y-1 text-neutral-300" {...props} />
                      ),
                      ol: ({ node, ...props }) => (
                        <ol className="list-decimal pl-6 my-3 space-y-1 text-neutral-300" {...props} />
                      ),
                      li: ({ node, ...props }) => (
                        <li className="my-0.5" {...props} />
                      ),
                      strong: ({ node, ...props }) => (
                        <strong className="text-white font-semibold" {...props} />
                      ),
                      table: ({ node, ...props }) => (
                        <div className="overflow-x-auto my-6 border border-neutral-800 bg-neutral-950">
                          <table className="w-full text-left border-collapse text-xs md:text-sm" {...props} />
                        </div>
                      ),
                      th: ({ node, ...props }) => (
                        <th className="bg-neutral-900 text-white font-bold font-mono px-4 py-3 border border-neutral-800" {...props} />
                      ),
                      td: ({ node, ...props }) => (
                        <td className="px-4 py-3 border border-neutral-800 text-neutral-300" {...props} />
                      ),
                      tr: ({ node, ...props }) => (
                        <tr className="hover:bg-neutral-900/50 transition-colors" {...props} />
                      ),
                      img: ({ node, ...props }) => (
                        <img className="max-w-full h-auto mx-auto my-4 border border-neutral-800 rounded bg-white p-2" {...props} />
                      ),
                      figure: ({ node, ...props }) => (
                        <figure className="my-6 text-center bg-neutral-950 p-4 border border-neutral-800" {...props} />
                      ),
                      figcaption: ({ node, ...props }) => (
                        <figcaption className="text-xs font-mono text-neutral-400 mt-2" {...props} />
                      ),
                    }}
                  >
                    {runData.run.report_markdown}
                  </ReactMarkdown>
                </div>
              ) : (
                <div className="py-20 text-center text-neutral-400 text-xs font-mono space-y-3">
                  <RefreshCw className="w-8 h-8 animate-spin mx-auto text-white" />
                  <p className="text-white font-bold text-sm">Agent is conducting market research & synthesizing analysis...</p>
                  <p className="text-neutral-500">Report content will automatically stream here upon stage completion.</p>
                </div>
              )}
            </div>
          </div>
        )}
      </main>

      <ChatWidget />
    </div>
  );
}
