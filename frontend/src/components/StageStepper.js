'use client';

import { CheckCircle2, Loader2, Circle, AlertCircle } from 'lucide-react';

const STAGES = [
  { id: 'select_skill', label: '1. Skill Selection' },
  { id: 'plan', label: '2. Query Planning' },
  { id: 'search', label: '3. Web Search' },
  { id: 'scrape', label: '4. Scraping Pages' },
  { id: 'extract', label: '5. Extracting Facts' },
  { id: 'analyze', label: '6. Market Analysis' },
  { id: 'fact_check', label: '7. Vector Fact Check' },
  { id: 'write_report', label: '8. Writing Report' },
  { id: 'render_pdf', label: '9. PDF Storage' },
];

export default function StageStepper({ currentStage, status }) {
  const getStageIndex = (stage) => {
    if (status === 'succeeded' || stage === 'completed') return STAGES.length;
    const idx = STAGES.findIndex((s) => s.id === stage);
    return idx >= 0 ? idx : 0;
  };

  const currentIndex = getStageIndex(currentStage);

  return (
    <div className="glass-panel p-5 my-4 border border-neutral-800 bg-neutral-950">
      <div className="flex items-center justify-between mb-4 pb-2 border-b border-neutral-800">
        <h3 className="text-xs font-mono font-semibold text-neutral-300 uppercase tracking-wider">
          Pipeline Execution Progress
        </h3>
        <div>
          {status === 'queued' && (
            <span className="badge badge-queued"><div className="pulse-dot" /> Enqueued in Queue</span>
          )}
          {status === 'running' && (
            <span className="badge badge-running"><Loader2 className="w-3.5 h-3.5 animate-spin" /> Processing Stage {currentIndex + 1}/9</span>
          )}
          {status === 'succeeded' && (
            <span className="badge badge-succeeded"><CheckCircle2 className="w-3.5 h-3.5 text-black" /> Completed</span>
          )}
          {status === 'failed' && (
            <span className="badge badge-failed"><AlertCircle className="w-3.5 h-3.5 text-white" /> Failed</span>
          )}
        </div>
      </div>

      <div className="grid grid-cols-3 md:grid-cols-9 gap-2">
        {STAGES.map((s, idx) => {
          const isDone = status === 'succeeded' || idx < currentIndex;
          const isCurrent = status === 'running' && idx === currentIndex;

          return (
            <div
              key={s.id}
              className={`p-2.5 rounded-none border text-center transition-all font-mono ${
                isDone
                  ? 'bg-neutral-900 border-neutral-600 text-white'
                  : isCurrent
                  ? 'bg-black border-2 border-white text-white'
                  : 'bg-neutral-950 border-neutral-900 text-neutral-600'
              }`}
            >
              <div className="flex justify-center mb-1">
                {isDone ? (
                  <CheckCircle2 className="w-4 h-4 text-white" />
                ) : isCurrent ? (
                  <Loader2 className="w-4 h-4 text-white animate-spin" />
                ) : (
                  <Circle className="w-4 h-4 text-neutral-700" />
                )}
              </div>
              <p className="text-[10px] font-medium leading-tight uppercase">{s.label}</p>
            </div>
          );
        })}
      </div>
    </div>
  );
}
