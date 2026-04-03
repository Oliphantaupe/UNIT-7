import { Outlet } from 'react-router-dom'
import Sidebar from './Sidebar'

export default function Layout() {
  return (
    <div className="flex h-screen bg-void-900 overflow-hidden">
      <Sidebar />
      <main className="flex-1 flex flex-col overflow-hidden">
        {/* Top Bar */}
        <header className="h-12 border-b border-[#1a2744] flex items-center justify-between px-6 shrink-0 bg-void-800">
          <div className="flex items-center gap-3">
            <span className="text-xs text-slate-500 font-mono">SYSTEM STATUS</span>
            <span className="inline-flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-cyber-green animate-pulse-slow" />
              <span className="text-xs text-cyber-green font-mono glow-text-green">OPERATIONAL</span>
            </span>
          </div>
          <div className="flex items-center gap-6 text-xs text-slate-500 font-mono">
            <span>UPTIME: <span className="text-slate-300">19d 04h 32m</span></span>
            <span>POSTS: <span className="text-slate-300">42</span></span>
            <span>NEXT RUN: <span className="text-cyber-cyan">19:00 UTC</span></span>
          </div>
        </header>

        {/* Page Content */}
        <div className="flex-1 overflow-y-auto p-6">
          <Outlet />
        </div>
      </main>
    </div>
  )
}
