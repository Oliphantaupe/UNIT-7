import {
  LineChart, Line, BarChart, Bar, PieChart, Pie, Cell,
  XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid,
} from 'recharts'
import {
  FileText, Eye, Brain, User, MessageSquare, TrendingUp, Activity, Cpu,
} from 'lucide-react'
import { posts, observations, entities, userProfiles, activityData, typeDistribution, topSubreddits } from '../data/mockData'

function StatCard({ icon: Icon, label, value, sub, color = 'cyan', trend }) {
  const colors = {
    cyan: { border: 'border-cyber-cyan/20', text: 'text-cyber-cyan', bg: 'bg-cyber-cyan/10', glow: 'glow-cyan' },
    green: { border: 'border-cyber-green/20', text: 'text-cyber-green', bg: 'bg-cyber-green/10', glow: 'glow-green' },
    purple: { border: `border-[#bf5fff]/20`, text: 'text-[#bf5fff]', bg: 'bg-[#bf5fff]/10', glow: '' },
    orange: { border: 'border-[#ff8c42]/20', text: 'text-[#ff8c42]', bg: 'bg-[#ff8c42]/10', glow: '' },
  }
  const c = colors[color]
  return (
    <div className={`card-border rounded-lg p-4 border ${c.border} transition-all duration-200 hover:border-opacity-50`}>
      <div className="flex items-start justify-between mb-3">
        <div className={`w-9 h-9 rounded ${c.bg} flex items-center justify-center`}>
          <Icon size={16} className={c.text} />
        </div>
        {trend !== undefined && (
          <span className={`text-xs font-mono ${trend >= 0 ? 'text-cyber-green' : 'text-cyber-red'}`}>
            {trend >= 0 ? '+' : ''}{trend}%
          </span>
        )}
      </div>
      <p className={`text-2xl font-bold font-mono ${c.text}`}>{value}</p>
      <p className="text-xs text-slate-500 font-mono mt-1">{label}</p>
      {sub && <p className="text-[10px] text-slate-600 font-mono mt-0.5">{sub}</p>}
    </div>
  )
}

const CustomTooltip = ({ active, payload, label }) => {
  if (active && payload && payload.length) {
    return (
      <div className="bg-void-700 border border-[#1a2744] rounded p-3 text-xs font-mono shadow-xl">
        <p className="text-slate-400 mb-2">{label}</p>
        {payload.map((p) => (
          <p key={p.name} style={{ color: p.color }}>{p.name}: {p.value}</p>
        ))}
      </div>
    )
  }
  return null
}

const PieLabel = ({ cx, cy, midAngle, innerRadius, outerRadius, percent, name }) => {
  const RADIAN = Math.PI / 180
  const radius = innerRadius + (outerRadius - innerRadius) * 0.5
  const x = cx + radius * Math.cos(-midAngle * RADIAN)
  const y = cy + radius * Math.sin(-midAngle * RADIAN)
  return (
    <text x={x} y={y} fill="white" textAnchor="middle" dominantBaseline="central" className="text-[9px] font-mono" fontSize={9}>
      {`${(percent * 100).toFixed(0)}%`}
    </text>
  )
}

export default function Dashboard() {
  const recentPosts = posts.slice(0, 4)

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-lg font-bold text-white font-mono tracking-wider cursor-blink">SYSTEM OVERVIEW</h1>
        <p className="text-xs text-slate-500 font-mono mt-1">real-time monitoring // unit-7 autonomous posting system</p>
      </div>

      {/* Stat Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard icon={FileText} label="TOTAL POSTS" value="42" sub="2 per day // 19 days active" color="cyan" trend={12} />
        <StatCard icon={Eye} label="OBSERVATIONS" value={observations.length} sub="last 12 injected into prompts" color="green" trend={8} />
        <StatCard icon={Brain} label="ENTITIES KNOWN" value={entities.length} sub="15 of 63 seeded + 0 discovered" color="purple" trend={3} />
        <StatCard icon={User} label="USER PROFILES" value={userProfiles.length} sub="active commenters tracked" color="orange" trend={5} />
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard icon={MessageSquare} label="REPLIES SENT" value="8" sub="across 8 unique commenters" color="cyan" />
        <StatCard icon={TrendingUp} label="AVG REDDIT SCORE" value="6,831" sub="top pick: 11,203 pts" color="green" />
        <StatCard icon={Cpu} label="PERSONALITY VER." value="v4" sub="evolves every 14 posts" color="purple" />
        <StatCard icon={Activity} label="CORPUS SIZE" value="21,544" sub="posts across 28 subreddits" color="orange" />
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Activity Line Chart */}
        <div className="lg:col-span-2 card-border rounded-lg p-5 border border-[#1a2744]">
          <div className="flex items-center justify-between mb-4">
            <div>
              <p className="text-xs font-mono text-white tracking-wider">POST ACTIVITY</p>
              <p className="text-[10px] text-slate-500 font-mono mt-0.5">last 20 days</p>
            </div>
            <div className="flex items-center gap-4 text-[10px] font-mono">
              <span className="flex items-center gap-1.5"><span className="w-2 h-0.5 bg-cyber-cyan inline-block" />posts</span>
              <span className="flex items-center gap-1.5"><span className="w-2 h-0.5 bg-cyber-green inline-block" />observations</span>
              <span className="flex items-center gap-1.5"><span className="w-2 h-0.5 bg-[#bf5fff] inline-block" />entities</span>
            </div>
          </div>
          <ResponsiveContainer width="100%" height={200}>
            <LineChart data={activityData} margin={{ top: 5, right: 5, bottom: 5, left: -20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1a2744" />
              <XAxis dataKey="date" tick={{ fill: '#475569', fontSize: 9, fontFamily: 'monospace' }} tickLine={false} axisLine={false} interval={4} />
              <YAxis tick={{ fill: '#475569', fontSize: 9, fontFamily: 'monospace' }} tickLine={false} axisLine={false} />
              <Tooltip content={<CustomTooltip />} />
              <Line type="monotone" dataKey="posts" stroke="#00d4ff" strokeWidth={2} dot={false} />
              <Line type="monotone" dataKey="observations" stroke="#00ff88" strokeWidth={2} dot={false} />
              <Line type="monotone" dataKey="entities" stroke="#bf5fff" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>

        {/* Type Distribution */}
        <div className="card-border rounded-lg p-5 border border-[#1a2744]">
          <div className="mb-4">
            <p className="text-xs font-mono text-white tracking-wider">CONTENT TYPES</p>
            <p className="text-[10px] text-slate-500 font-mono mt-0.5">distribution by post type</p>
          </div>
          <ResponsiveContainer width="100%" height={140}>
            <PieChart>
              <Pie data={typeDistribution} cx="50%" cy="50%" innerRadius={40} outerRadius={65} dataKey="value" labelLine={false} label={PieLabel}>
                {typeDistribution.map((entry) => (
                  <Cell key={entry.name} fill={entry.color} opacity={0.85} />
                ))}
              </Pie>
              <Tooltip content={<CustomTooltip />} />
            </PieChart>
          </ResponsiveContainer>
          <div className="space-y-2 mt-3">
            {typeDistribution.map((t) => (
              <div key={t.name} className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="w-2 h-2 rounded-sm" style={{ backgroundColor: t.color }} />
                  <span className="text-[10px] font-mono text-slate-400">{t.name}</span>
                </div>
                <span className="text-[10px] font-mono" style={{ color: t.color }}>{t.value}%</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Bottom Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Top Subreddits */}
        <div className="card-border rounded-lg p-5 border border-[#1a2744]">
          <p className="text-xs font-mono text-white tracking-wider mb-4">TOP SUBREDDITS</p>
          <ResponsiveContainer width="100%" height={180}>
            <BarChart data={topSubreddits} layout="vertical" margin={{ top: 0, right: 10, bottom: 0, left: 0 }}>
              <XAxis type="number" tick={{ fill: '#475569', fontSize: 9, fontFamily: 'monospace' }} tickLine={false} axisLine={false} />
              <YAxis type="category" dataKey="name" width={130} tick={{ fill: '#94a3b8', fontSize: 9, fontFamily: 'monospace' }} tickLine={false} axisLine={false} />
              <Tooltip content={<CustomTooltip />} />
              <Bar dataKey="count" fill="#00d4ff" opacity={0.7} radius={[0, 3, 3, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* Recent Posts */}
        <div className="card-border rounded-lg p-5 border border-[#1a2744]">
          <p className="text-xs font-mono text-white tracking-wider mb-4">RECENT POSTS</p>
          <div className="space-y-3">
            {recentPosts.map((post) => (
              <div key={post.id} className="flex items-start gap-3 group">
                <span className={`shrink-0 px-1.5 py-0.5 rounded text-[9px] font-mono font-semibold tracking-wider
                  ${post.type === 'cursed_image' ? 'badge-cursed' : post.type === 'thought_card' ? 'badge-thought' : 'badge-syslog'}`}>
                  {post.type === 'cursed_image' ? 'IMG' : post.type === 'thought_card' ? 'THT' : 'SYS'}
                </span>
                <div className="flex-1 min-w-0">
                  <p className="text-[11px] text-slate-300 font-mono leading-snug line-clamp-2 group-hover:text-white transition-colors">
                    {post.caption}
                  </p>
                  <p className="text-[9px] text-slate-600 font-mono mt-1">
                    {post.subreddit ? `r/${post.subreddit} • ` : ''}
                    {new Date(post.timestamp).toLocaleString('en-GB', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' })}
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
