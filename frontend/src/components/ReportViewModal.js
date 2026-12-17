'use client';

import { useState, useEffect } from 'react';
import { X, Download, FileText, RefreshCw, AlertTriangle, ExternalLink } from 'lucide-react';
import StageStepper from './StageStepper';

import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import rehypeRaw from 'rehype-raw';

export default function ReportViewModal({ runId, onClose }) {
  const [runData, setRunData] = useState(null);
  const [statusData, setStatusData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const fetchDetails = async () => {
    if (!runId) return;
    try {
      const res = await fetch(`/api/runs/${runId}`);
      if (res.ok) {
        const data = await res.json();
        setRunData(data);
      } else {
        setError('Failed to load report details.');
      }
    } catch (err) {
      setError('Network error loading report.');
    }
    setLoading(false);
  };

  const fetchStatus = async () => {
    if (!runId) return;
    try {
      const res = await fetch(`/api/runs/${runId}/status`);
      if (res.ok) {
        const data = await res.json();
        setStatusData(data);
        if (data.status === 'succeeded' && runData?.run?.status !== 'succeeded') {
          fetchDetails();
        }
      }
    } catch (err) {
      console.error(err);
    }
  };

  useEffect(() => {
    fetchDetails();
    fetchStatus();
    const interval = setInterval(fetchStatus, 3000);
    return () => clearInterval(interval);
  }, [runId]);

  if (!runId) return null;

  const currentStatus = statusData?.status || runData?.run?.status || 'queued';
  const currentStage = statusData?.current_stage || runData?.job?.current_stage || 'select_skill';

  return (
    <div className="fixed inset-0 z-50 bg-black/85 backdrop-blur-md flex items-center justify-center p-4 md:p-8 font-sans selection:bg-white selection:text-black">
      <div className="bg-neutral-950 border border-neutral-700 max-w-5xl w-full h-[90vh] flex flex-col shadow-2xl overflow-hidden rounded-none animate-in fade-in zoom-in duration-150">
        {/* Header */}
        <div className="p-4 md:p-6 bg-black border-b border-neutral-800 flex items-center justify-between font-mono">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-8 h-8 bg-neutral-900 border border-neutral-700 flex items-center justify-center text-white flex-shrink-0">
              <FileText className="w-4 h-4" />
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2 text-xs text-neutral-400">
                <span className="font-bold text-white">REPORT #{runId}</span>
                <span>•</span>
                <span className={`px-1.5 py-0.2 text-[10px] uppercase font-bold border ${
                  currentStatus === 'succeeded'
                    ? 'bg-neutral-900 text-neutral-300 border-neutral-700'
                    : currentStatus === 'running'
                    ? 'bg-white text-black border-white animate-pulse'
                    : 'bg-black text-neutral-500 border-neutral-800'
                }`}>
                  {currentStatus}
                </span>
              </div>
              <h2 className="text-sm md:text-base font-bold text-white truncate font-sans">
                {runData?.run?.topic || `Research Run #${runId}`}
              </h2>
            </div>
          </div>

          <div className="flex items-center gap-3 flex-shrink-0 font-mono text-xs">
            {runData?.download_url ? (
              <a
                href={runData.download_url}
                target="_blank"
                rel="noreferrer"
                className="btn-primary py-2 px-3 text-xs uppercase tracking-wider font-bold flex items-center gap-1.5"
              >
                <Download className="w-3.5 h-3.5 text-black" />
                <span className="hidden sm:inline">PDF Report</span>
              </a>
            ) : (
              <button
                disabled
                className="btn-secondary py-2 px-3 text-xs uppercase tracking-wider opacity-50 cursor-not-allowed flex items-center gap-1.5"
              >
                <Download className="w-3.5 h-3.5" />
                <span className="hidden sm:inline">Generating PDF...</span>
              </button>
            )}

            <button
              onClick={onClose}
              className="p-1.5 text-neutral-400 hover:text-white border border-neutral-800 hover:border-neutral-700 bg-neutral-900"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* Modal Body */}
        <div className="flex-1 overflow-y-auto p-6 md:p-8 space-y-6">
          {loading ? (
            <div className="py-20 text-center text-neutral-400 font-mono text-xs space-y-3">
              <RefreshCw className="w-6 h-6 animate-spin mx-auto text-white" />
              <span>Fetching report markdown and metadata...</span>
            </div>
          ) : error ? (
            <div className="p-8 text-center text-white border border-neutral-800 bg-neutral-950 font-mono space-y-2">
              <AlertTriangle className="w-8 h-8 mx-auto text-white" />
              <p className="text-xs">{error}</p>
            </div>
          ) : (
            <>
              {/* Stage Stepper */}
              <StageStepper currentStage={currentStage} status={currentStatus} />

              {/* Report Markdown Content */}
              {runData?.run?.report_markdown ? (
                <div className="markdown-body bg-black/40 p-6 md:p-8 border border-neutral-900">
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
                <div className="py-20 text-center text-neutral-400 font-mono text-xs space-y-3 bg-neutral-950 border border-neutral-900">
                  <RefreshCw className="w-8 h-8 animate-spin mx-auto text-white" />
                  <p className="text-white font-bold text-sm">Agent is conducting market research...</p>
                  <p className="text-neutral-500">Report markdown content will automatically render here upon stage completion.</p>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
