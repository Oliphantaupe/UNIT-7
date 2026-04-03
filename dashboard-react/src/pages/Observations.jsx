import { observations, posts } from '../data/mockData'

function getPost(postId) {
  return posts.find((p) => p.id === postId)
}

export default function Observations() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-lg font-bold text-white font-mono tracking-wider">OBSERVATIONS</h1>
        <p className="text-xs text-slate-500 font-mono mt-1">
          {observations.length} logged // last 12 injected into every caption prompt
        </p>
      </div>

      {/* Info Banner */}
      <div className="border border-cyber-cyan/20 bg-cyber-cyan/5 rounded-lg px-4 py-3 flex items-start gap-3">
        <div className="w-1.5 h-1.5 rounded-full bg-cyber-cyan mt-1.5 shrink-0 animate-pulse-slow" />
        <p className="text-[11px] font-mono text-slate-400 leading-relaxed">
          each post triggers an observation — a single-sentence assessment of what unit-7 noticed. the 12 most recent are injected into every future gemini prompt, building an accumulated memory layer.
        </p>
      </div>

      {/* Timeline */}
      <div className="relative">
        {/* Vertical line */}
        <div className="absolute left-[7px] top-0 bottom-0 w-px bg-gradient-to-b from-cyber-cyan/40 via-[#1a2744] to-transparent" />

        <div className="space-y-4 pl-8">
          {observations.map((obs, i) => {
            const post = getPost(obs.post_id)
            const isRecent = i < 12
            return (
              <div key={obs.id} className="relative group">
                {/* Dot */}
                <div className={`absolute -left-8 mt-1.5 w-3.5 h-3.5 rounded-full border-2 flex items-center justify-center transition-all
                  ${isRecent
                    ? 'border-cyber-cyan bg-cyber-cyan/20 group-hover:bg-cyber-cyan/40'
                    : 'border-[#1a2744] bg-void-800 group-hover:border-[#2a3f64]'
                  }`}>
                  {isRecent && <div className="w-1.5 h-1.5 rounded-full bg-cyber-cyan" />}
                </div>

                {/* Card */}
                <div className={`card-border rounded-lg p-4 border transition-all
                  ${isRecent ? 'border-cyber-cyan/15 hover:border-cyber-cyan/30' : 'border-[#1a2744] hover:border-[#2a3f64]'}`}>
                  <div className="flex items-start justify-between mb-2">
                    <div className="flex items-center gap-2">
                      {isRecent && (
                        <span className="px-1.5 py-0.5 rounded text-[8px] font-mono badge-cursed">ACTIVE</span>
                      )}
                      <span className="text-[10px] text-slate-500 font-mono">
                        OBS #{String(obs.id).padStart(3, '0')}
                      </span>
                    </div>
                    <span className="text-[10px] text-slate-600 font-mono">
                      {new Date(obs.timestamp).toLocaleString('en-GB', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' })}
                    </span>
                  </div>

                  <p className="text-sm font-mono text-slate-200 leading-relaxed mb-3">
                    "{obs.text}"
                  </p>

                  {post && (
                    <div className="pt-2 border-t border-[#1a2744]">
                      <p className="text-[9px] text-slate-600 font-mono mb-1">SOURCE POST</p>
                      <div className="flex items-start gap-2">
                        <span className={`shrink-0 px-1.5 py-0.5 rounded text-[8px] font-mono
                          ${post.type === 'cursed_image' ? 'badge-cursed' : post.type === 'thought_card' ? 'badge-thought' : 'badge-syslog'}`}>
                          {post.type === 'cursed_image' ? 'IMG' : post.type === 'thought_card' ? 'THT' : 'SYS'}
                        </span>
                        <p className="text-[10px] text-slate-500 font-mono leading-snug line-clamp-1">
                          {obs.post_title}
                        </p>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
