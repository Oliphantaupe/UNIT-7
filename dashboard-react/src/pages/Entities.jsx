import { useState } from 'react'
import { Search, TrendingUp, ChevronDown, ChevronUp } from 'lucide-react'
import { entities } from '../data/mockData'

const TYPE_COLORS = {
  meme_format: { bg: 'bg-cyber-cyan/10', text: 'text-cyber-cyan', border: 'border-cyber-cyan/20' },
  person: { bg: 'bg-[#ff8c42]/10', text: 'text-[#ff8c42]', border: 'border-[#ff8c42]/20' },
  concept: { bg: 'bg-cyber-green/10', text: 'text-cyber-green', border: 'border-cyber-green/20' },
  place: { bg: 'bg-[#bf5fff]/10', text: 'text-[#bf5fff]', border: 'border-[#bf5fff]/20' },
  thing: { bg: 'bg-[#ff4466]/10', text: 'text-[#ff4466]', border: 'border-[#ff4466]/20' },
}

const SORT_OPTIONS = ['encounter_count', 'name', 'last_updated']

export default function Entities() {
  const [search, setSearch] = useState('')
  const [typeFilter, setTypeFilter] = useState('ALL')
  const [sortBy, setSortBy] = useState('encounter_count')
  const [sortDesc, setSortDesc] = useState(true)
  const [expanded, setExpanded] = useState(null)

  const types = ['ALL', ...new Set(entities.map((e) => e.type))]

  const filtered = entities
    .filter((e) => {
      const matchType = typeFilter === 'ALL' || e.type === typeFilter
      const matchSearch = e.name.includes(search.toLowerCase()) ||
        e.unit7_understanding.toLowerCase().includes(search.toLowerCase())
      return matchType && matchSearch
    })
    .sort((a, b) => {
      let valA = a[sortBy], valB = b[sortBy]
      if (sortBy === 'name') return sortDesc ? valB.localeCompare(valA) : valA.localeCompare(valB)
      if (sortBy === 'last_updated') return sortDesc ? new Date(valB) - new Date(valA) : new Date(valA) - new Date(valB)
      return sortDesc ? valB - valA : valA - valB
    })

  const maxCount = Math.max(...entities.map((e) => e.encounter_count))

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-lg font-bold text-white font-mono tracking-wider">ENTITY BRAIN</h1>
        <p className="text-xs text-slate-500 font-mono mt-1">
          {entities.length} entities known // accumulated understanding over {entities.reduce((s, e) => s + e.encounter_count, 0)} encounters
        </p>
      </div>

      {/* Entity Type Distribution */}
      <div className="grid grid-cols-5 gap-2">
        {Object.entries(TYPE_COLORS).map(([type, c]) => {
          const count = entities.filter((e) => e.type === type).length
          return (
            <div key={type} className={`card-border rounded-lg p-3 border ${c.border} text-center`}>
              <p className={`text-xl font-bold font-mono ${c.text}`}>{count}</p>
              <p className="text-[9px] text-slate-500 font-mono mt-0.5">{type}</p>
            </div>
          )
        })}
      </div>

      {/* Filters & Sort */}
      <div className="flex items-center gap-3 flex-wrap">
        <div className="flex gap-1 flex-wrap">
          {types.map((t) => {
            const c = t !== 'ALL' ? TYPE_COLORS[t] : null
            return (
              <button
                key={t}
                onClick={() => setTypeFilter(t)}
                className={`px-2.5 py-1 rounded text-[10px] font-mono tracking-wider border transition-all
                  ${typeFilter === t && t !== 'ALL'
                    ? `${c.bg} ${c.text} ${c.border}`
                    : typeFilter === t && t === 'ALL'
                      ? 'bg-cyber-cyan/10 text-cyber-cyan border-cyber-cyan/30'
                      : 'text-slate-400 border-[#1a2744] hover:border-[#2a3f64]'
                  }`}
              >
                {t}
              </button>
            )
          })}
        </div>
        <div className="flex items-center gap-2 ml-auto">
          <span className="text-[10px] text-slate-500 font-mono">sort:</span>
          {SORT_OPTIONS.map((s) => (
            <button
              key={s}
              onClick={() => { if (sortBy === s) setSortDesc(!sortDesc); else { setSortBy(s); setSortDesc(true) } }}
              className={`flex items-center gap-1 px-2 py-1 rounded text-[10px] font-mono border transition-all
                ${sortBy === s ? 'text-cyber-cyan border-cyber-cyan/30 bg-cyber-cyan/10' : 'text-slate-400 border-[#1a2744]'}`}
            >
              {s.replace('_', ' ')}
              {sortBy === s && (sortDesc ? <ChevronDown size={10} /> : <ChevronUp size={10} />)}
            </button>
          ))}
        </div>
        <div className="relative">
          <Search size={12} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-500" />
          <input
            type="text"
            placeholder="search entities..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="bg-void-700 border border-[#1a2744] rounded px-3 pl-7 py-1 text-[11px] font-mono text-slate-300 placeholder-slate-600
              focus:outline-none focus:border-cyber-cyan/40 transition-colors w-44"
          />
        </div>
      </div>

      {/* Entity List */}
      <div className="space-y-2">
        {filtered.map((entity) => {
          const c = TYPE_COLORS[entity.type]
          const pct = (entity.encounter_count / maxCount) * 100
          const isExpanded = expanded === entity.id

          return (
            <div
              key={entity.id}
              className={`card-border rounded-lg border transition-all cursor-pointer
                ${isExpanded ? `border-opacity-50 ${c.border}` : 'border-[#1a2744] hover:border-[#2a3f64]'}`}
              onClick={() => setExpanded(isExpanded ? null : entity.id)}
            >
              <div className="p-4">
                <div className="flex items-center gap-4">
                  {/* Name & Type */}
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-1">
                      <span className={`font-mono text-sm font-semibold text-white`}>{entity.name}</span>
                      <span className={`px-1.5 py-0.5 rounded text-[8px] font-mono border ${c.bg} ${c.text} ${c.border}`}>
                        {entity.type}
                      </span>
                      {entity.first_seen_post_id === 'seed' && (
                        <span className="px-1.5 py-0.5 rounded text-[8px] font-mono bg-slate-700/50 text-slate-500 border border-slate-700">
                          seeded
                        </span>
                      )}
                    </div>
                    {/* Encounter bar */}
                    <div className="flex items-center gap-2">
                      <div className="flex-1 h-1 bg-void-600 rounded-full overflow-hidden">
                        <div
                          className="h-full rounded-full transition-all duration-500"
                          style={{ width: `${pct}%`, backgroundColor: c.text.replace('text-', '') === c.text ? '#00d4ff' : undefined, background: `var(--tw-${c.text.replace('text-', 'color-')})` }}
                        />
                      </div>
                      <span className={`text-xs font-mono font-bold ${c.text}`}>×{entity.encounter_count}</span>
                    </div>
                  </div>

                  {/* Last updated */}
                  <div className="text-right shrink-0">
                    <p className="text-[9px] text-slate-600 font-mono">last seen</p>
                    <p className="text-[10px] text-slate-400 font-mono">
                      {new Date(entity.last_updated).toLocaleDateString('en-GB', { day: '2-digit', month: 'short' })}
                    </p>
                  </div>
                </div>

                {/* Expanded Understanding */}
                {isExpanded && (
                  <div className="mt-3 pt-3 border-t border-[#1a2744]">
                    <p className="text-[10px] text-slate-500 font-mono mb-1">UNIT-7 UNDERSTANDING:</p>
                    <p className="text-xs font-mono text-slate-300 leading-relaxed italic">
                      "{entity.unit7_understanding}"
                    </p>
                  </div>
                )}
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
