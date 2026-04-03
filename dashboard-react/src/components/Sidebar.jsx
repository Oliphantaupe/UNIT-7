import { NavLink } from 'react-router-dom'
import {
  LayoutDashboard, FileText, Eye, Brain, User, MessageSquare, Cpu, Zap,
} from 'lucide-react'

const navItems = [
  { to: '/', icon: LayoutDashboard, label: 'OVERVIEW', end: true },
  { to: '/posts', icon: FileText, label: 'POSTS' },
  { to: '/observations', icon: Eye, label: 'OBSERVATIONS' },
  { to: '/entities', icon: Brain, label: 'ENTITY BRAIN' },
  { to: '/personality', icon: Cpu, label: 'PERSONALITY' },
  { to: '/profiles', icon: User, label: 'USER PROFILES' },
  { to: '/comments', icon: MessageSquare, label: 'REPLIES' },
]

export default function Sidebar() {
  return (
    <aside className="w-60 flex flex-col border-r border-[#1a2744] bg-void-800 shrink-0">
      {/* Logo */}
      <div className="h-12 flex items-center px-5 border-b border-[#1a2744]">
        <div className="flex items-center gap-2.5">
          <div className="w-7 h-7 rounded border border-cyber-cyan/40 flex items-center justify-center glow-cyan">
            <Zap size={14} className="text-cyber-cyan" />
          </div>
          <div>
            <p className="text-sm font-semibold text-white font-mono leading-none tracking-widest">UNIT-7</p>
            <p className="text-[9px] text-slate-500 tracking-[0.2em] mt-0.5">CONTROL PANEL</p>
          </div>
        </div>
      </div>

      {/* Nav */}
      <nav className="flex-1 py-4 px-3 space-y-0.5">
        {navItems.map(({ to, icon: Icon, label, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2.5 rounded text-xs font-mono tracking-wider transition-all duration-150 group
              ${isActive
                ? 'bg-cyber-cyan/10 text-cyber-cyan border border-cyber-cyan/25 glow-cyan'
                : 'text-slate-400 hover:text-slate-200 hover:bg-white/5 border border-transparent'
              }`
            }
          >
            {({ isActive }) => (
              <>
                <Icon size={14} className={isActive ? 'text-cyber-cyan' : 'text-slate-500 group-hover:text-slate-300'} />
                {label}
              </>
            )}
          </NavLink>
        ))}
      </nav>

      {/* Footer */}
      <div className="px-4 py-4 border-t border-[#1a2744]">
        <p className="text-[10px] text-slate-600 font-mono leading-relaxed">
          v4 // personality<br />
          <span className="text-slate-500">last evolved 2026-04-03</span>
        </p>
      </div>
    </aside>
  )
}
