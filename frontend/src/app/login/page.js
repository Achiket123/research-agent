'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { Sparkles, Mail, Lock, ArrowRight, CheckCircle, Shield } from 'lucide-react';

export default function LoginPage() {
  const [step, setStep] = useState(1);
  const [email, setEmail] = useState('');
  const [code, setCode] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [info, setInfo] = useState('');
  const router = useRouter();

  const handleRequestOtp = async (e) => {
    e.preventDefault();
    setError('');
    setInfo('');
    setLoading(true);

    try {
      const res = await fetch(`/api/auth/request-otp`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email }),
      });
      const data = await res.json();
      if (res.ok) {
        setInfo(`Single-use OTP sent to ${email}. Check your inbox or server logs.`);
        setStep(2);
      } else {
        setError(data.detail || 'Failed to send OTP code');
      }
    } catch (err) {
      setError('Network error requesting security OTP');
    }
    setLoading(false);
  };

  const handleVerifyOtp = async (e) => {
    e.preventDefault();
    setError('');
    setInfo('');
    setLoading(true);

    try {
      const res = await fetch(`/api/auth/verify-otp`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, code }),
      });
      const data = await res.json();
      if (res.ok) {
        router.push('/dashboard');
      } else {
        setError(data.detail || 'Invalid security code');
      }
    } catch (err) {
      setError('Network error verifying OTP');
    }
    setLoading(false);
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-6 bg-black text-white selection:bg-white selection:text-black">
      <div className="w-full max-w-md bg-neutral-950 border border-neutral-800 p-8 space-y-8 shadow-2xl">
        <div className="text-center space-y-3">
          <div className="w-12 h-12 bg-neutral-900 border border-neutral-700 flex items-center justify-center text-white mx-auto">
            <Sparkles className="w-6 h-6" />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-white uppercase tracking-tight font-mono">
              Research Agent Studio
            </h1>
            <p className="text-xs text-neutral-400 font-mono mt-1">
              Multi-Tenant Commodity Intelligence Platform
            </p>
          </div>
        </div>

        {error && (
          <div className="p-4 bg-black border border-white text-white text-xs font-mono text-center">
            {error}
          </div>
        )}

        {info && (
          <div className="p-4 bg-neutral-900 border border-neutral-700 text-neutral-200 text-xs font-mono flex items-center gap-2">
            <CheckCircle className="w-4 h-4 flex-shrink-0 text-white" />
            <span>{info}</span>
          </div>
        )}

        {step === 1 ? (
          <form onSubmit={handleRequestOtp} className="space-y-5">
            <div className="space-y-2 font-mono">
              <label className="block text-xs font-semibold text-neutral-300 uppercase tracking-wider">
                Work Email Address
              </label>
              <div className="relative">
                <Mail className="w-4 h-4 text-neutral-500 absolute left-4 top-3.5" />
                <input
                  type="email"
                  required
                  placeholder="analyst@company.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full pl-11 pr-4 py-3 bg-black border border-neutral-800 text-white rounded-none focus:border-white font-mono text-sm"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full btn-primary justify-center py-3.5 rounded-none font-mono text-xs uppercase tracking-wider font-semibold"
            >
              {loading ? 'Sending Security OTP...' : 'Continue with Email OTP'}
              <ArrowRight className="w-4 h-4" />
            </button>
          </form>
        ) : (
          <form onSubmit={handleVerifyOtp} className="space-y-5">
            <div className="space-y-2 font-mono">
              <label className="block text-xs font-semibold text-neutral-300 uppercase tracking-wider">
                6-Digit Security Code
              </label>
              <div className="relative">
                <Lock className="w-4 h-4 text-neutral-500 absolute left-4 top-3.5" />
                <input
                  type="text"
                  required
                  maxLength={6}
                  placeholder="123456"
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                  className="w-full pl-11 pr-4 py-3 text-center tracking-widest text-lg font-mono bg-black border border-neutral-800 text-white rounded-none focus:border-white"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full btn-primary justify-center py-3.5 rounded-none font-mono text-xs uppercase tracking-wider font-semibold"
            >
              {loading ? 'Verifying Code...' : 'Verify & Sign In'}
              <ArrowRight className="w-4 h-4" />
            </button>

            <button
              type="button"
              onClick={() => setStep(1)}
              className="w-full text-xs font-mono text-neutral-400 hover:text-white text-center pt-2"
            >
              Use a different email address
            </button>
          </form>
        )}

        <div className="pt-6 border-t border-neutral-800 text-center text-[11px] font-mono text-neutral-500 flex items-center justify-center gap-2">
          <Shield className="w-3.5 h-3.5" />
          <span>Multi-tenant row security & S3 report encryption</span>
        </div>
      </div>
    </div>
  );
}
