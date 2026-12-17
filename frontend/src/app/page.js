'use client';

import { useState, useEffect } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { Sparkles, ArrowRight, ShieldCheck, Database, FileText, CheckCircle2, Lock, Cpu, Server, ExternalLink } from 'lucide-react';

const STAGES_OVERVIEW = [
  { stage: '01', title: 'Skill Selection', desc: 'Auto-detects procurement, pricing, or discovery agent skills based on prompt intent.' },
  { stage: '02', title: 'Query Planning', desc: 'Generates targeted B2B supplier, trade directory, and pricing queries.' },
  { stage: '03', title: 'Web Search', desc: 'Executes parallel searches across specialized industrial chemical sources.' },
  { stage: '04', title: 'Page Scraping', desc: 'Headless Playwright fetching and Tika PDF parsing with proxy rotation.' },
  { stage: '05', title: 'Fact Extraction', desc: 'Schema-enforced JSON extraction of MOQs, bulk pricing, and supplier locations.' },
  { stage: '06', title: 'Market Analysis', desc: 'Reconciles lab vs bulk pricing and computes realistic market benchmark ranges.' },
  { stage: '07', title: 'Vector Fact Check', desc: 'Verifies numeric pricing claims against vectorized evidence embeddings.' },
  { stage: '08', title: 'Report Generation', desc: 'Synthesizes executive summary, tables, and structured figures into Markdown.' },
  { stage: '09', title: 'PDF Storage', desc: 'Compiles custom styled HTML/CSS into downloadable signed S3 PDF reports.' },
];

export default function LandingPage() {
  const router = useRouter();
  const [checkingAuth, setCheckingAuth] = useState(true);

  useEffect(() => {
    async function checkAuth() {
      try {
        const res = await fetch(`/api/auth/me`);
        if (res.ok) {
          router.push('/dashboard');
          return;
        }
      } catch (err) {
        // Not authenticated
      }
      setCheckingAuth(false);
    }
    checkAuth();
  }, [router]);

  if (checkingAuth) {
    return (
      <div className="min-h-screen bg-black text-white flex items-center justify-center font-mono text-xs">
        <div className="p-4 border border-neutral-800 bg-neutral-950">
          <span>Initializing Research Platform...</span>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col bg-black text-white font-sans selection:bg-white selection:text-black">
      {/* Header Navigation */}
      <header className="sticky top-0 z-50 bg-black/90 backdrop-blur-sm border-b border-neutral-800">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 bg-neutral-900 border border-neutral-700 flex items-center justify-center text-white">
              <Sparkles className="w-4 h-4" />
            </div>
            <span className="font-mono uppercase tracking-wider text-sm font-bold text-white">
              Research<span className="text-neutral-500 font-normal">Agent</span>
            </span>
          </div>

          <div className="flex items-center gap-4 font-mono text-xs">
            <Link href="/login" className="btn-secondary py-2 px-4 rounded-none uppercase tracking-wider">
              Log In
            </Link>
            <Link href="/login" className="btn-primary py-2 px-4 rounded-none uppercase tracking-wider">
              Get Started <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>
        </div>
      </header>

      <main className="flex-1">
        {/* Hero Section */}
        <section className="max-w-5xl mx-auto px-6 py-24 text-center space-y-8">
          <div className="inline-flex items-center gap-2 px-3 py-1 bg-neutral-950 border border-neutral-800 text-xs font-mono text-neutral-300">
            <Cpu className="w-3.5 h-3.5 text-white" />
            <span>Decoupled Multi-Agent Market Research Architecture</span>
          </div>

          <h1 className="text-4xl sm:text-5xl md:text-6xl font-extrabold text-white tracking-tight uppercase font-mono max-w-4xl mx-auto leading-tight">
            Enter a Commodity.<br />
            Get a Sourced Report.
          </h1>

          <p className="text-base sm:text-lg text-neutral-400 font-mono max-w-2xl mx-auto leading-relaxed">
            Automated deep-dive industrial research powered by multi-agent web scraping, vector fact checking, and schema-enforced pricing reconciliation.
          </p>

          <div className="flex flex-col sm:flex-row items-center justify-center gap-4 pt-4 font-mono text-xs">
            <Link href="/login" className="btn-primary px-8 py-4 rounded-none text-sm uppercase tracking-wider font-semibold w-full sm:w-auto">
              Launch Studio Workspace <ArrowRight className="w-4 h-4" />
            </Link>
            <a href="#pipeline" className="btn-secondary px-8 py-4 rounded-none text-sm uppercase tracking-wider w-full sm:w-auto">
              Explore 9-Stage Pipeline
            </a>
          </div>
        </section>

        {/* 9-Stage Pipeline Section */}
        <section id="pipeline" className="border-t border-neutral-800 bg-neutral-950/60 py-20 px-6">
          <div className="max-w-6xl mx-auto space-y-12">
            <div className="text-center space-y-3">
              <h2 className="text-xs font-mono font-bold text-neutral-400 uppercase tracking-widest">
                System Architecture
              </h2>
              <p className="text-2xl sm:text-3xl font-bold text-white uppercase tracking-tight font-mono">
                9-Stage Autonomous Pipeline
              </p>
              <p className="text-xs font-mono text-neutral-400 max-w-xl mx-auto">
                Every prompt is decomposed into structured workflows with vector verification at every step.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6 font-mono">
              {STAGES_OVERVIEW.map((item) => (
                <div
                  key={item.stage}
                  className="p-6 bg-black border border-neutral-800 hover:border-white transition-all space-y-3 group"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-2xl font-bold text-neutral-600 group-hover:text-white transition-colors">
                      {item.stage}
                    </span>
                    <CheckCircle2 className="w-4 h-4 text-neutral-700 group-hover:text-white transition-colors" />
                  </div>
                  <h3 className="text-sm font-bold text-white uppercase tracking-wider">
                    {item.title}
                  </h3>
                  <p className="text-xs text-neutral-400 font-sans leading-relaxed">
                    {item.desc}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Enterprise Trust Grid */}
        <section className="py-20 px-6 max-w-6xl mx-auto space-y-12">
          <div className="text-center space-y-3">
            <h2 className="text-xs font-mono font-bold text-neutral-400 uppercase tracking-widest">
              Enterprise Governance
            </h2>
            <p className="text-2xl sm:text-3xl font-bold text-white uppercase tracking-tight font-mono">
              Built for Security & Isolation
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6 font-mono">
            <div className="p-8 bg-neutral-950 border border-neutral-800 space-y-4">
              <div className="w-10 h-10 bg-neutral-900 border border-neutral-700 flex items-center justify-center text-white">
                <Lock className="w-5 h-5" />
              </div>
              <h3 className="text-base font-bold text-white uppercase">Multi-Tenant Data Isolation</h3>
              <p className="text-xs text-neutral-400 font-sans leading-relaxed">
                Strict database row-level tenant security isolates custom prompts, saved preferences, and research histories between distinct organizations.
              </p>
            </div>

            <div className="p-8 bg-neutral-950 border border-neutral-800 space-y-4">
              <div className="w-10 h-10 bg-neutral-900 border border-neutral-700 flex items-center justify-center text-white">
                <ShieldCheck className="w-5 h-5" />
              </div>
              <h3 className="text-base font-bold text-white uppercase">Admin Guardrails & Audit Trails</h3>
              <p className="text-xs text-neutral-400 font-sans leading-relaxed">
                Review and approve custom agent prompt submissions. Enforce blocked keywords and inspect immutable action audit logs.
              </p>
            </div>

            <div className="p-8 bg-neutral-950 border border-neutral-800 space-y-4">
              <div className="w-10 h-10 bg-neutral-900 border border-neutral-700 flex items-center justify-center text-white">
                <Database className="w-5 h-5" />
              </div>
              <h3 className="text-base font-bold text-white uppercase">Vector DB Fact Verification</h3>
              <p className="text-xs text-neutral-400 font-sans leading-relaxed">
                Extracted numerical supplier metrics and pricing data are embedded and cross-referenced against vector stores to prevent hallucinated market figures.
              </p>
            </div>

            <div className="p-8 bg-neutral-950 border border-neutral-800 space-y-4">
              <div className="w-10 h-10 bg-neutral-900 border border-neutral-700 flex items-center justify-center text-white">
                <Server className="w-5 h-5" />
              </div>
              <h3 className="text-base font-bold text-white uppercase">Signed S3 Report Storage</h3>
              <p className="text-xs text-neutral-400 font-sans leading-relaxed">
                Generated research papers and structured charts are rendered to high-density PDF formats and securely delivered via temporary signed S3 URL credentials.
              </p>
            </div>
          </div>
        </section>

        {/* Bottom CTA */}
        <section className="border-t border-neutral-800 bg-neutral-950 py-20 px-6 text-center font-mono">
          <div className="max-w-3xl mx-auto space-y-6">
            <h2 className="text-2xl sm:text-4xl font-bold text-white uppercase tracking-tight">
              Ready to Accelerate Commodity Research?
            </h2>
            <p className="text-xs text-neutral-400 max-w-xl mx-auto font-sans leading-relaxed">
              Sign in with your enterprise email address to launch automated multi-agent research runs.
            </p>
            <Link href="/login" className="btn-primary px-8 py-4 rounded-none text-xs uppercase tracking-wider font-bold inline-flex items-center gap-2">
              Sign In to Research Studio <ArrowRight className="w-4 h-4" />
            </Link>
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="border-t border-neutral-800 bg-black py-8 px-6 text-center font-mono text-xs text-neutral-500">
        <div className="max-w-6xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-4">
          <span>© 2026 Market Research Agent Platform. Decoupled Multi-User Architecture.</span>
          <div className="flex items-center gap-6 text-neutral-400">
            <Link href="/login" className="hover:text-white">Studio Sign In</Link>
            <a href="#pipeline" className="hover:text-white">Pipeline Spec</a>
          </div>
        </div>
      </footer>
    </div>
  );
}
