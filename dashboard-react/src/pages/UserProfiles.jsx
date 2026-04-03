import { useState } from 'react'
import { User, MessageSquare, Clock, Search, ChevronDown } from 'lucide-react'
import { userProfiles, repliedComments } from '../data/mockData'

function InteractionBadge({ count }) {
  if (count >= 10) return <span className="px-1.5 py-0.5 rounded text-[8px] font-mono bg-cyber-green/10 text-cyber-green border border-cyber-green/25">power user</span>
  if (count >= 5) return <span className="px-1.5 py-0.5 rounded text-[8px] font-mono badge-cursed">regular</span>
  return <span className="px-1.5 py-0.5 rounded text-[8px] font-mono bg-slate-700/50 text-slate-500 border border-slate-700">occasional</span>
}

export default function UserProfiles() {
  const [search, setSearch] = useState('')
  const [selected, setSelected] = useState(null)

  const filtered = userProfiles.filter((u) =>
    u.username.toLowerCase().includes(search.toLowerCase()) ||
    u.notes.toLowerCase().includes(search.toLowerCase())
  )

  const selectedProfile = selected ? userProfiles.find((u) => u.username === selected) : null
  const userComments = selected ? repliedComments.filter((c) => c.username === selected) : []

  return (
    <div className="space-y-6">
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-lg font-bold text-white font-mono tracking-wider">USER PROFILES</h1>
          <p className="text-xs text-slate-500 font-mono mt-1">
            {userProfiles.length} tracked commenters // {repliedComments.length} total replies sent
          </p>
        </div>
        <div className="relative">
          <Search size={12} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-500" />
          <input
            type="text"
            placeholder="search users..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="bg-void-700 border border-[#1a2744] rounded px-3 pl-7 py-1.5 text-[11px] font-mono text-slate-300 placeholder-slate-600
              focus:outline-none focus:border-cyber-cyan/40 transition-colors w-44"
          />
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-5 gap-4">
        {/* User List */}
        <div className="lg:col-span-2 space-y-2">
          {filtered.map((user) => (
            <div
              key={user.username}
              onClick={() => setSelected(selected === user.username ? null : user.username)}
              className={`card-border rounded-lg border p-4 cursor-pointer transition-all
                ${selected === user.username
                  ? 'border-cyber-cyan/30 bg-cyber-cyan/5'
                  : 'border-[#1a2744] hover:border-[#2a3f64]'
                }`}
            >
              <div className="flex items-start gap-3">
                {/* Avatar placeholder */}
                <div className={`w-9 h-9 rounded-full border flex items-center justify-center shrink-0 font-mono text-sm font-bold
                  ${selected === user.username ? 'border-cyber-cyan/40 bg-cyber-cyan/10 text-cyber-cyan' : 'border-[#1a2744] bg-void-700 text-slate-500'}`}>
                  {user.username[0].toUpperCase()}
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between mb-1">
                    <p className={`text-xs font-mono font-semibold truncate ${selected === user.username ? 'text-cyber-cyan' : 'text-slate-200'}`}>
                      @{user.username}
                    </p>
                    <InteractionBadge count={user.interaction_count} />
                  </div>
                  <p className="text-[10px] text-slate-500 font-mono line-clamp-2 leading-snug">
                    {user.notes}
                  </p>
                  <div className="flex items-center gap-3 mt-2">
                    <span className="flex items-center gap-1 text-[9px] text-slate-600 font-mono">
                      <MessageSquare size={9} />
                      {user.interaction_count} replies
                    </span>
                    <span className="flex items-center gap-1 text-[9px] text-slate-600 font-mono">
                      <Clock size={9} />
                      {new Date(user.last_reply).toLocaleDateString('en-GB', { day: '2-digit', month: 'short' })}
                    </span>
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>

        {/* Profile Detail Panel */}
        <div className="lg:col-span-3">
          {selectedProfile ? (
            <div className="card-border rounded-lg border border-cyber-cyan/25 p-5 space-y-5 sticky top-0">
              {/* Header */}
              <div className="flex items-start gap-4">
                <div className="w-14 h-14 rounded-full border-2 border-cyber-cyan/40 bg-cyber-cyan/10 flex items-center justify-center text-2xl font-bold font-mono text-cyber-cyan">
                  {selectedProfile.username[0].toUpperCase()}
                </div>
                <div>
                  <p className="text-sm font-mono font-semibold text-white">@{selectedProfile.username}</p>
                  <InteractionBadge count={selectedProfile.interaction_count} />
                  <div className="flex items-center gap-4 mt-2 text-[10px] font-mono text-slate-500">
                    <span>{selectedProfile.interaction_count} interactions</span>
                    <span>last: {new Date(selectedProfile.last_reply).toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' })}</span>
                  </div>
                </div>
              </div>

              {/* Notes */}
              <div className="bg-void-900/60 rounded border border-[#1a2744] p-3">
                <p className="text-[9px] text-slate-600 font-mono mb-2">// unit7_assessment</p>
                <p className="text-xs font-mono text-slate-300 leading-relaxed italic">"{selectedProfile.notes}"</p>
              </div>

              {/* Interaction History */}
              {userComments.length > 0 && (
                <div>
                  <p className="text-[10px] font-mono text-slate-500 tracking-wider mb-3">INTERACTION HISTORY</p>
                  <div className="space-y-3">
                    {userComments.map((c) => (
                      <div key={c.comment_id} className="bg-void-900/60 rounded border border-[#1a2744] p-3 space-y-2">
                        <div className="flex items-start gap-2">
                          <span className="text-[9px] text-slate-600 font-mono mt-0.5 shrink-0">USER</span>
                          <p className="text-[11px] font-mono text-slate-400">"{c.comment_text}"</p>
                        </div>
                        <div className="flex items-start gap-2 pl-3 border-l border-cyber-cyan/20">
                          <span className="text-[9px] text-cyber-cyan font-mono mt-0.5 shrink-0">U-7</span>
                          <p className="text-[11px] font-mono text-slate-300 italic">"{c.reply_text}"</p>
                        </div>
                        <p className="text-[9px] text-slate-700 font-mono text-right">
                          {new Date(c.timestamp).toLocaleString('en-GB', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' })}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div className="card-border rounded-lg border border-[#1a2744] h-48 flex items-center justify-center">
              <div className="text-center">
                <User size={24} className="text-slate-700 mx-auto mb-2" />
                <p className="text-xs text-slate-600 font-mono">select a profile to view details</p>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
