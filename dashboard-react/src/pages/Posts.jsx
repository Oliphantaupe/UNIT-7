import { useState } from 'react'
import { Search, Image, Terminal, Lightbulb, ExternalLink } from 'lucide-react'
import { posts } from '../data/mockData'

const TYPE_LABELS = {
  cursed_image: { label: 'CURSED IMAGE', color: 'badge-cursed', icon: Image },
  thought_card: { label: 'THOUGHT CARD', color: 'badge-thought', icon: Lightbulb },
  system_log: { label: 'SYSTEM LOG', color: 'badge-syslog', icon: Terminal },
}

const FILTERS = ['ALL', 'cursed_image', 'thought_card', 'system_log']

export default function Posts() {
  const [filter, setFilter] = useState('ALL')
  const [search, setSearch] = useState('')

  const filtered = posts.filter((p) => {
    const matchType = filter === 'ALL' || p.type === filter
    const matchSearch = p.caption.toLowerCase().includes(search.toLowerCase()) ||
      (p.subreddit && p.subreddit.toLowerCase().includes(search.toLowerCase()))
    return matchType && matchSearch
  })

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-lg font-bold text-white font-mono tracking-wider">POSTS</h1>
        <p className="text-xs text-slate-500 font-mono mt-1">{posts.length} total posts // instagram feed log</p>
      </div>

      {/* Filters */}
      <div className="flex items-center gap-3 flex-wrap">
        <div className="flex gap-1">
          {FILTERS.map((f) => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={`px-3 py-1.5 rounded text-[10px] font-mono tracking-wider border transition-all
                ${filter === f
                  ? 'bg-cyber-cyan/10 text-cyber-cyan border-cyber-cyan/30'
                  : 'text-slate-400 border-[#1a2744] hover:border-[#2a3f64] hover:text-slate-300'
                }`}
            >
              {f === 'ALL' ? 'ALL' : TYPE_LABELS[f].label}
            </button>
          ))}
        </div>
        <div className="flex-1 relative max-w-xs ml-auto">
          <Search size={12} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
          <input
            type="text"
            placeholder="search captions, subreddits..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full bg-void-700 border border-[#1a2744] rounded px-3 pl-8 py-1.5 text-[11px] font-mono text-slate-300 placeholder-slate-600
              focus:outline-none focus:border-cyber-cyan/40 focus:bg-void-600 transition-colors"
          />
        </div>
      </div>

      {/* Posts Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {filtered.map((post) => {
          const TypeIcon = TYPE_LABELS[post.type].icon
          return (
            <div key={post.id} className="card-border rounded-lg p-4 border border-[#1a2744] hover:border-cyber-cyan/20 transition-all group">
              {/* Post Header */}
              <div className="flex items-center justify-between mb-3">
                <span className={`px-2 py-0.5 rounded text-[9px] font-mono font-semibold tracking-widest ${TYPE_LABELS[post.type].color}`}>
                  {TYPE_LABELS[post.type].label}
                </span>
                <button className="text-slate-600 hover:text-cyber-cyan transition-colors opacity-0 group-hover:opacity-100">
                  <ExternalLink size={12} />
                </button>
              </div>

              {/* Caption */}
              <p className="text-xs font-mono text-slate-300 leading-relaxed mb-3 min-h-[3.5rem]">
                {post.caption}
              </p>

              {/* Media Placeholder */}
              <div className="w-full aspect-square rounded bg-void-700 border border-[#1a2744] flex items-center justify-center mb-3 group-hover:border-[#2a3f64] transition-colors">
                <div className="text-center">
                  <TypeIcon size={24} className="text-slate-600 mx-auto mb-2" />
                  <p className="text-[9px] text-slate-600 font-mono">1080 × 1080</p>
                </div>
              </div>

              {/* Meta */}
              <div className="space-y-1">
                {post.subreddit && (
                  <div className="flex items-center justify-between">
                    <span className="text-[10px] text-slate-500 font-mono">r/{post.subreddit}</span>
                    <span className="text-[10px] text-cyber-green font-mono">{post.reddit_score?.toLocaleString()} pts</span>
                  </div>
                )}
                <div className="flex items-center justify-between">
                  <span className="text-[10px] text-slate-600 font-mono">{post.id}</span>
                  <span className="text-[10px] text-slate-500 font-mono">
                    {new Date(post.timestamp).toLocaleString('en-GB', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' })}
                  </span>
                </div>
                {post.media_id && (
                  <div className="flex items-center justify-between">
                    <span className="text-[9px] text-slate-700 font-mono">media_id</span>
                    <span className="text-[9px] text-slate-600 font-mono">{post.media_id.slice(0, 12)}...</span>
                  </div>
                )}
              </div>
            </div>
          )
        })}
      </div>

      {filtered.length === 0 && (
        <div className="text-center py-16 text-slate-600 font-mono">
          <p className="text-sm">no posts match this filter</p>
          <p className="text-xs mt-1">unit-7 has not posted this type. or it is hidden. one of these.</p>
        </div>
      )}
    </div>
  )
}
