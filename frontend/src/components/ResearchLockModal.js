'use client';

import { useState } from 'react';
import { X, Lock, RefreshCw, ArrowRight, AlertTriangle, Ban } from 'lucide-react';

export default function ResearchLockModal({ activeRun, onClose, onViewPipeline, onCancelRun }) {
  const [confirmCancel, setConfirmCancel] = useState(false);
  const [cancelling, setCancelling] = useState(false);

  if (!activeRun) return null;

  const handleCancelConfirm = async () => {
    setCancelling(true);
    try {
      const res = await fetch(`/api/runs/${activeRun.id}`, { method: 'DELETE' });
      if (res.ok) {
        onClose();
        if (onCancelRun) onCancelRun(activeRun.id);
      } else {
        const data = await res.json();
        console.error('Cancel failed:', data.detail);
      }
    } catch (err) {
      console.error('Cancel error:', err);
    }
    setCancelling(false);
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/85 backdrop-blur-md flex items-center justify-center p-4 font-mono select-none">
      <div className="bg-neutral-950 border border-neutral-700 max-w-md w-full p-6 shadow-2xl space-y-6 relative overflow-hidden">
        {/* Top accent stripe */}
        <div className="absolute top-0 left-0 right-0 h-1 bg-white animate-pulse" />

        {/* Header */}
        <div className="flex items-center justify-between border-b border-neutral-800 pb-4">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 bg-neutral-900 border border-neutral-700 flex items-center justify-center text-white font-bold">
              <Lock className="w-4 h-4 text-white" />
            </div>
            <div>
              <h3 className="text-xs font-bold text-white uppercase tracking-wider">Research In Progress</h3>
              <p className="text-[10px] text-neutral-400">Conversational Input Locked</p>
            </div>
          </div>

          <button
            onClick={onClose}
            className="text-neutral-400 hover:text-white p-1 border border-neutral-800 hover:border-neutral-700 bg-neutral-900"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Status Box */}
        <div className="p-4 bg-black border border-neutral-800 space-y-3">
          <div className="flex items-center gap-2 text-xs text-neutral-400">
            <RefreshCw className="w-3.5 h-3.5 animate-spin text-white flex-shrink-0" />
            <span>Active Run <strong className="text-white font-mono">#{activeRun.id}</strong>:</span>
          </div>

          <p className="text-sm font-bold text-white font-sans line-clamp-2">
            &ldquo;{activeRun.topic}&rdquo;
          </p>

          <div className="flex items-center justify-between text-[10px] text-neutral-400 pt-1 border-t border-neutral-900 font-mono">
            <span>STATUS: <strong className="text-white uppercase">{activeRun.status}</strong></span>
            {activeRun.core_subject && (
              <span>SUBJECT: <strong className="text-neutral-300">{activeRun.core_subject}</strong></span>
            )}
          </div>
        </div>

        {/* Lock Explanation */}
        {!confirmCancel && (
          <div className="text-xs text-neutral-300 font-sans leading-relaxed space-y-2">
            <p>
              The autonomous research agent is currently executing its multi-stage scraping, extraction, and fact verification pipeline.
            </p>
            <p className="text-neutral-400 text-[11px] font-mono">
              Conversational input is paused during active research runs to ensure contextual consistency. Please wait for the research run to finish or view live progress.
            </p>
          </div>
        )}

        {/* ── Cancellation Confirmation Panel ── */}
        {confirmCancel && (
          <div className="border border-neutral-700 bg-neutral-900/60 p-4 space-y-3 animate-in fade-in duration-150">
            <div className="flex items-start gap-2.5">
              <AlertTriangle className="w-4 h-4 text-white flex-shrink-0 mt-0.5" />
              <div className="space-y-1">
                <p className="text-xs font-bold text-white uppercase tracking-wider">Confirm Cancellation</p>
                <p className="text-[11px] text-neutral-400 font-sans leading-relaxed">
                  This will immediately stop the research pipeline. Any work already completed (scraped pages, extracted data) will be discarded. This action <strong className="text-white">cannot be undone</strong>.
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2 pt-1">
              <button
                onClick={handleCancelConfirm}
                disabled={cancelling}
                className="flex-1 flex items-center justify-center gap-1.5 py-2 px-3 bg-white text-black text-xs font-bold uppercase tracking-wider hover:bg-neutral-200 disabled:opacity-50 transition-colors"
              >
                {cancelling ? (
                  <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <Ban className="w-3.5 h-3.5" />
                )}
                <span>{cancelling ? 'Cancelling...' : 'Yes, Cancel Research'}</span>
              </button>

              <button
                onClick={() => setConfirmCancel(false)}
                disabled={cancelling}
                className="flex-1 py-2 px-3 bg-neutral-800 border border-neutral-700 hover:border-white text-white text-xs font-bold uppercase tracking-wider transition-colors disabled:opacity-50"
              >
                Keep Running
              </button>
            </div>
          </div>
        )}

        {/* Action Buttons */}
        {!confirmCancel && (
          <div className="flex flex-col sm:flex-row items-center justify-between gap-3 border-t border-neutral-800 pt-4 font-mono">
            {/* Cancel Research — danger action on the left */}
            <button
              onClick={() => setConfirmCancel(true)}
              className="w-full sm:w-auto flex items-center justify-center gap-1.5 py-2.5 px-4 text-xs uppercase tracking-wider text-neutral-400 hover:text-white border border-neutral-800 hover:border-neutral-600 transition-colors"
            >
              <Ban className="w-3.5 h-3.5" />
              Cancel Research
            </button>

            <div className="flex items-center gap-2 w-full sm:w-auto">
              <button
                onClick={onClose}
                className="flex-1 sm:flex-initial btn-secondary py-2.5 px-4 text-xs uppercase tracking-wider"
              >
                Got It
              </button>

              {onViewPipeline && (
                <button
                  onClick={() => {
                    onClose();
                    onViewPipeline(activeRun.id);
                  }}
                  className="flex-1 sm:flex-initial btn-primary py-2.5 px-4 text-xs uppercase tracking-wider font-bold flex items-center justify-center gap-2"
                >
                  <span>View Pipeline</span>
                  <ArrowRight className="w-3.5 h-3.5 text-black" />
                </button>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
