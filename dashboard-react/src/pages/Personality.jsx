import { personality } from '../data/mockData'
import { Cpu, TrendingUp } from 'lucide-react'

export default function PersonalityPage() {
  const current = personality[personality.length - 1]
  const previous = personality.slice(0, -1).reverse()

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-lg font-bold text-white font-mono tracking-wider">PERSONALITY ENGINE</h1>
        <p className="text-xs text-slate-500 font-mono mt-1">
          evolves every 14 posts // current version: v{current.version}
        </p>
      </div>

      {/* Current Personality */}
      <div className="card-border rounded-lg border border-cyber-cyan/30 p-6 glow-cyan relative overflow-hidden">
        <div className="absolute inset-0 scanline pointer-events-none" />
        <div className="relative">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded bg-cyber-cyan/15 border border-cyber-cyan/30 flex items-center justify-center">
                <Cpu size={15} className="text-cyber-cyan" />
              </div>
              <div>
                <p className="text-xs font-mono text-cyber-cyan tracking-wider font-semibold">ACTIVE PERSONALITY STATE</p>
                <p className="text-[10px] text-slate-500 font-mono">version {current.version} // {current.post_count} posts at evolution time</p>
              </div>
            </div>
            <div className="text-right">
              <span className="inline-flex items-center gap-1.5 px-2 py-1 rounded bg-cyber-green/10 border border-cyber-green/25 text-cyber-green text-[10px] font-mono">
                <span className="w-1.5 h-1.5 rounded-full bg-cyber-green animate-pulse-slow" />
                ACTIVE
              </span>
              <p className="text-[9px] text-slate-600 font-mono mt-1">
                {new Date(current.updated_at).toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' })}
              </p>
            </div>
          </div>

          {/* Personality Text */}
          <div className="bg-void-900/80 rounded border border-[#1a2744] p-4">
            <p className="text-[10px] text-slate-500 font-mono mb-2">// personality.text</p>
            <p className="text-sm font-mono text-slate-200 leading-relaxed">
              {current.text}
            </p>
          </div>

          {/* Stats */}
          <div className="grid grid-cols-3 gap-3 mt-4">
            <div className="bg-void-900/60 rounded border border-[#1a2744] p-3 text-center">
              <p className="text-lg font-bold font-mono text-cyber-cyan">v{current.version}</p>
              <p className="text-[9px] text-slate-500 font-mono">version</p>
            </div>
            <div className="bg-void-900/60 rounded border border-[#1a2744] p-3 text-center">
              <p className="text-lg font-bold font-mono text-cyber-green">{current.post_count}</p>
              <p className="text-[9px] text-slate-500 font-mono">posts at evolution</p>
            </div>
            <div className="bg-void-900/60 rounded border border-[#1a2744] p-3 text-center">
              <p className="text-lg font-bold font-mono text-[#bf5fff]">14</p>
              <p className="text-[9px] text-slate-500 font-mono">posts per cycle</p>
            </div>
          </div>
        </div>
      </div>

      {/* Next Evolution */}
      <div className="card-border rounded-lg border border-[#1a2744] p-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <TrendingUp size={14} className="text-[#bf5fff]" />
            <div>
              <p className="text-xs font-mono text-slate-300">next evolution</p>
              <p className="text-[10px] text-slate-500 font-mono">triggers at 56 posts // 14 remaining</p>
            </div>
          </div>
          <div className="flex flex-col items-end gap-1">
            <div className="w-40 h-1.5 bg-void-600 rounded-full overflow-hidden">
              <div className="h-full w-[0%] bg-gradient-to-r from-[#bf5fff] to-cyber-cyan rounded-full" style={{ width: '0%' }}>
                {/* 42/56 = ~75% of way to v5 */}
              </div>
            </div>
            <div className="w-40 h-1.5 bg-void-600 rounded-full overflow-hidden">
              <div className="h-full bg-gradient-to-r from-[#bf5fff] to-cyber-cyan rounded-full" style={{ width: '75%' }} />
            </div>
            <p className="text-[9px] text-slate-600 font-mono">42 / 56 posts</p>
          </div>
        </div>
      </div>

      {/* Evolution History */}
      <div>
        <p className="text-xs font-mono text-white tracking-wider mb-4">EVOLUTION HISTORY</p>
        <div className="relative">
          <div className="absolute left-[7px] top-0 bottom-0 w-px bg-gradient-to-b from-[#bf5fff]/40 via-[#1a2744] to-transparent" />
          <div className="space-y-4 pl-8">
            {previous.map((p) => (
              <div key={p.id} className="relative">
                <div className="absolute -left-8 mt-1.5 w-3.5 h-3.5 rounded-full border-2 border-[#bf5fff]/40 bg-[#bf5fff]/10" />
                <div className="card-border rounded-lg border border-[#1a2744] hover:border-[#bf5fff]/20 p-4 transition-all group">
                  <div className="flex items-center justify-between mb-2">
                    <div className="flex items-center gap-2">
                      <span className="px-2 py-0.5 rounded text-[10px] font-mono font-bold text-[#bf5fff] bg-[#bf5fff]/10 border border-[#bf5fff]/20">
                        v{p.version}
                      </span>
                      <span className="text-[10px] text-slate-500 font-mono">
                        {p.post_count} posts
                      </span>
                    </div>
                    <span className="text-[10px] text-slate-600 font-mono">
                      {new Date(p.updated_at).toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' })}
                    </span>
                  </div>
                  <p className="text-xs font-mono text-slate-400 leading-relaxed line-clamp-3 group-hover:line-clamp-none transition-all">
                    {p.text}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
