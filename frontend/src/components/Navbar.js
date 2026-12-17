'use client';

import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { Sparkles, Sliders, Shield, LogOut, User, Search } from 'lucide-react';

export default function Navbar({ user }) {
  const pathname = usePathname();
  const router = useRouter();

  const handleLogout = async () => {
    try {
      await fetch(`/api/auth/logout`, { method: 'POST' });
    } catch (err) {
      console.error(err);
    }
    router.push('/login');
  };

  return (
    <header className="sticky top-0 z-50 bg-black/90 backdrop-blur-sm border-b border-neutral-800">
      <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
        <div className="flex items-center gap-8">
          <Link href={user ? "/dashboard" : "/"} className="flex items-center gap-3 group">
            <div className="w-8 h-8 bg-neutral-900 border border-neutral-700 flex items-center justify-center text-white group-hover:border-white transition-colors">
              <Sparkles className="w-4 h-4" />
            </div>
            <span className="font-mono uppercase tracking-wider text-sm font-bold text-white">
              Research<span className="text-neutral-500 font-normal">Agent</span>
            </span>
          </Link>

          {user && (
            <nav className="flex items-center gap-2 font-mono text-xs">
              <Link
                href="/dashboard"
                className={`px-3.5 py-2 rounded-none font-medium transition-all flex items-center gap-2 uppercase tracking-wider ${
                  pathname === '/dashboard'
                    ? 'bg-neutral-900 text-white border border-neutral-700'
                    : 'text-neutral-400 hover:text-white hover:bg-neutral-900/60 border border-transparent'
                }`}
              >
                <Search className="w-3.5 h-3.5" />
                Studio & Runs
              </Link>

              <Link
                href="/prompts"
                className={`px-3.5 py-2 rounded-none font-medium transition-all flex items-center gap-2 uppercase tracking-wider ${
                  pathname === '/prompts'
                    ? 'bg-neutral-900 text-white border border-neutral-700'
                    : 'text-neutral-400 hover:text-white hover:bg-neutral-900/60 border border-transparent'
                }`}
              >
                <Sliders className="w-3.5 h-3.5" />
                Prompt Preferences
              </Link>

              {user.role === 'admin' && (
                <Link
                  href="/admin"
                  className={`px-3.5 py-2 rounded-none font-medium transition-all flex items-center gap-2 uppercase tracking-wider ${
                    pathname === '/admin'
                      ? 'bg-neutral-900 text-white border border-neutral-700'
                      : 'text-neutral-400 hover:text-white hover:bg-neutral-900/60 border border-transparent'
                  }`}
                >
                  <Shield className="w-3.5 h-3.5 text-white" />
                  Admin Console
                </Link>
              )}
            </nav>
          )}
        </div>

        {user && (
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2.5 px-3 py-1.5 bg-neutral-950 border border-neutral-800 text-xs font-mono">
              <User className="w-3.5 h-3.5 text-neutral-400" />
              <span className="text-neutral-200">{user.email}</span>
              <span className={`px-1.5 py-0.5 uppercase font-bold text-[10px] ${
                user.role === 'admin' ? 'bg-white text-black' : 'bg-neutral-800 text-neutral-400 border border-neutral-700'
              }`}>
                {user.role}
              </span>
            </div>

            <button
              onClick={handleLogout}
              className="p-2 text-neutral-400 hover:text-white hover:bg-neutral-900 border border-transparent hover:border-neutral-800 transition-all"
              title="Log Out"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        )}
      </div>
    </header>
  );
}
