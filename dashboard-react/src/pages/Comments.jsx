import { useState } from 'react'
import { Search, MessageSquare } from 'lucide-react'
import { repliedComments, userProfiles } from '../data/mockData'

export default function Comments() {
  const [search, setSearch] = useState('')

  const filtered = repliedComments.filter((c) =>
    c.username.toLowerCase().includes(search.toLowerCase()) ||
    c.comment_text.toLowerCase().includes(search.toLowerCase()) ||
    c.reply_text.toLowerCase().includes(search.toLowerCase())
  )

  return (
    <div className="space-y-6">
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-lg font-bold text-white font-mono tracking-wider">REPLY LOG</h1>
          <p className="text-xs text-slate-500 font-mono mt-1">
            {repliedComments.length} replied comments // {userProfiles.length} unique users
          </p>
        </div>
        <div className="relative">
          <Search size={12} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-500" />
          <input
            type="text"
            placeholder="search comments..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="bg-void-700 border border-[#1a2744] rounded px-3 pl-7 py-1.5 text-[11px] font-mono text-slate-300 placeholder-slate-600
              focus:outline-none focus:border-cyber-cyan/40 transition-colors w-48"
          />
        </div>
      </div>

      {/* Stats Bar */}
      <div className="grid grid-cols-4 gap-3">
        {[
          { label: 'total replies', value: repliedComments.length, color: 'text-cyber-cyan' },
          { label: 'unique users', value: userProfiles.length, color: 'text-cyber-green' },
          { label: 'avg per user', value: (repliedComments.length / userProfiles.length).toFixed(1), color: 'text-[#bf5fff]' },
          { label: 'deduplication', value: '100%', color: 'text-[#ff8c42]' },
        ].map(({ label, value, color }) => (
          <div key={label} className="card-border rounded-lg border border-[#1a2744] p-3 text-center">
            <p className={`text-xl font-bold font-mono ${color}`}>{value}</p>
            <p className="text-[9px] text-slate-500 font-mono mt-0.5">{label}</p>
          </div>
        ))}
      </div>

      {/* Comment Thread Cards */}
      <div className="space-y-3">
        {filtered.map((c) => {
          const profile = userProfiles.find((u) => u.username === c.username)
          return (
            <div key={c.comment_id} className="card-border rounded-lg border border-[#1a2744] hover:border-[#2a3f64] p-4 transition-all">
              {/* Header */}
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center gap-2">
                  <div className="w-7 h-7 rounded-full border border-[#1a2744] bg-void-700 flex items-center justify-center text-xs font-bold font-mono text-slate-400">
                    {c.username[0].toUpperCase()}
                  </div>
                  <span className="text-xs font-mono text-slate-300 font-semibold">@{c.username}</span>
                  {profile && (
                    <span className="text-[9px] text-slate-600 font-mono">
                      ({profile.interaction_count} total interactions)
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-3 text-[9px] text-slate-600 font-mono">
                  <span>post/{c.post_id.slice(-6)}</span>
                  <span>{new Date(c.timestamp).toLocaleString('en-GB', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' })}</span>
                </div>
              </div>

              {/* Thread */}
              <div className="space-y-2">
                {/* User comment */}
                <div className="flex items-start gap-3">
                  <div className="flex items-center gap-1.5 shrink-0 mt-0.5">
                    <MessageSquare size={10} className="text-slate-500" />
                    <span className="text-[9px] font-mono text-slate-500 w-10">USER</span>
                  </div>
                  <div className="flex-1 bg-void-700 rounded border border-[#1a2744] px-3 py-2">
                    <p className="text-xs font-mono text-slate-300">"{c.comment_text}"</p>
                  </div>
                </div>

                {/* Connector */}
                <div className="ml-[52px] w-px h-3 bg-cyber-cyan/20" />

                {/* Unit-7 reply */}
                <div className="flex items-start gap-3">
                  <div className="flex items-center gap-1.5 shrink-0 mt-0.5">
                    <div className="w-2.5 h-2.5 rounded-full border border-cyber-cyan/60 bg-cyber-cyan/20" />
                    <span className="text-[9px] font-mono text-cyber-cyan w-10">U-7</span>
                  </div>
                  <div className="flex-1 bg-cyber-cyan/5 rounded border border-cyber-cyan/20 px-3 py-2">
                    <p className="text-xs font-mono text-slate-200 italic">"{c.reply_text}"</p>
                  </div>
                </div>
              </div>

              {/* ID Footer */}
              <div className="mt-3 pt-2 border-t border-[#1a2744] flex justify-between">
                <span className="text-[9px] text-slate-700 font-mono">comment_id: {c.comment_id}</span>
                <span className="text-[9px] text-slate-700 font-mono">deduplication: ✓ logged</span>
              </div>
            </div>
          )
        })}
      </div>

      {filtered.length === 0 && (
        <div className="text-center py-16 text-slate-600 font-mono">
          <MessageSquare size={24} className="mx-auto mb-3 text-slate-700" />
          <p className="text-sm">no comments match your search</p>
          <p className="text-xs mt-1">unit-7 awaits engagement.</p>
        </div>
      )}
    </div>
  )
}
