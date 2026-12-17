'use client';

import { X, ExternalLink, FileText, Globe, Copy, Check } from 'lucide-react';
import { useState } from 'react';

export default function CitationModal({ citation, onClose, onViewReport }) {
  const [copied, setCopied] = useState(false);

  if (!citation) return null;

  const handleCopy = () => {
    if (citation.snippet) {
      navigator.clipboard.writeText(citation.snippet);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  const isOnline = citation.type === 'online';

  return (
    <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4 font-mono">
      <div className="bg-neutral-950 border border-neutral-700 max-w-xl w-full p-6 shadow-2xl space-y-5 animate-in fade-in zoom-in duration-150">
        {/* Header */}
        <div className="flex items-start justify-between border-b border-neutral-800 pb-4">
          <div className="space-y-1 pr-4">
            <div className="flex items-center gap-2">
              <span className={`px-2 py-0.5 text-[10px] uppercase font-bold border ${
                isOnline 
                  ? 'bg-neutral-900 text-neutral-300 border-neutral-700' 
                  : 'bg-white text-black border-white'
              }`}>
                {isOnline ? '🌐 Online Scraped Source' : '📄 Generated Report Evidence'}
              </span>
              <span className="text-xs text-neutral-500 font-bold">[{citation.id}]</span>
            </div>
            <h3 className="text-sm md:text-base font-bold text-white font-sans mt-1">
              {citation.title || (isOnline ? citation.url : `Report #${citation.run_id}`)}
            </h3>
          </div>

          <button
            onClick={onClose}
            className="text-neutral-400 hover:text-white p-1 border border-neutral-800 hover:border-neutral-700 bg-neutral-900"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Source URL or Report Details */}
        {isOnline && citation.url && (
          <div className="p-3 bg-black border border-neutral-800 flex items-center justify-between text-xs text-neutral-400">
            <div className="flex items-center gap-2 truncate">
              <Globe className="w-3.5 h-3.5 text-neutral-500 flex-shrink-0" />
              <span className="truncate">{citation.url}</span>
            </div>
            <a
              href={citation.url}
              target="_blank"
              rel="noreferrer"
              className="text-white hover:underline flex items-center gap-1 text-[11px] font-bold flex-shrink-0 ml-2"
            >
              <span>Visit Source</span>
              <ExternalLink className="w-3 h-3" />
            </a>
          </div>
        )}

        {/* Snippet / Content Excerpt */}
        <div className="space-y-2">
          <div className="flex items-center justify-between text-xs text-neutral-400">
            <span className="uppercase tracking-wider font-bold">Retrieved Content Snippet:</span>
            <button
              onClick={handleCopy}
              className="text-[10px] text-neutral-400 hover:text-white flex items-center gap-1 border border-neutral-800 px-2 py-0.5 bg-neutral-900"
            >
              {copied ? (
                <>
                  <Check className="w-3 h-3 text-white" />
                  <span>Copied</span>
                </>
              ) : (
                <>
                  <Copy className="w-3 h-3" />
                  <span>Copy Text</span>
                </>
              )}
            </button>
          </div>

          <div className="p-4 bg-black border border-neutral-800 text-xs text-neutral-300 font-sans leading-relaxed max-h-60 overflow-y-auto whitespace-pre-wrap selection:bg-white selection:text-black">
            {citation.snippet || 'No text snippet available.'}
          </div>
        </div>

        {/* Action Buttons */}
        <div className="flex items-center justify-end gap-3 border-t border-neutral-800 pt-4">
          {!isOnline && citation.run_id && onViewReport && (
            <button
              onClick={() => {
                onClose();
                onViewReport(citation.run_id);
              }}
              className="btn-primary py-2 px-4 text-xs uppercase tracking-wider font-bold flex items-center gap-2"
            >
              <FileText className="w-3.5 h-3.5 text-black" />
              <span>Open Full Report #{citation.run_id}</span>
            </button>
          )}

          <button
            onClick={onClose}
            className="btn-secondary py-2 px-4 text-xs uppercase tracking-wider"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
