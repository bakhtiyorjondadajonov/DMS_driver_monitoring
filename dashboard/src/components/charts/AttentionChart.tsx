import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Area,
  AreaChart,
} from 'recharts'
import type { MinuteAggregation } from '../../types/api'

interface Props {
  data: MinuteAggregation[]
}

function useIsMobile() {
  if (typeof window === 'undefined') return false
  return window.innerWidth < 640
}

export default function AttentionChart({ data }: Props) {
  const mobile = useIsMobile()
  const chartData = data.map(d => ({
    minute: d.minute_index,
    attention: d.avg_attention !== null ? Math.round(d.avg_attention * 100) : null,
    perclos: Math.round(d.perclos * 100),
  }))

  return (
    <div className="space-y-6">
      {/* Attention Score */}
      <div>
        <p className="text-xs text-[var(--color-text-muted)] mb-2 uppercase tracking-wider">Attention Score (%)</p>
        <ResponsiveContainer width="100%" height={mobile ? 150 : 200}>
          <AreaChart data={chartData}>
            <defs>
              <linearGradient id="attGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#22c55e" stopOpacity={0.3} />
                <stop offset="95%" stopColor="#22c55e" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
            <XAxis dataKey="minute" stroke="#64748b" fontSize={11} />
            <YAxis domain={[0, 100]} stroke="#64748b" fontSize={11} />
            <Tooltip
              contentStyle={{ backgroundColor: '#1e293b', border: '1px solid #334155', borderRadius: '8px', fontSize: '12px' }}
              labelFormatter={(v) => `Minute ${v}`}
            />
            <Area type="monotone" dataKey="attention" stroke="#22c55e" fill="url(#attGrad)" strokeWidth={2} dot={false} isAnimationActive={false} />
          </AreaChart>
        </ResponsiveContainer>
      </div>

      {/* PERCLOS */}
      <div>
        <p className="text-xs text-[var(--color-text-muted)] mb-2 uppercase tracking-wider">PERCLOS — Eye Closure (%)</p>
        <ResponsiveContainer width="100%" height={mobile ? 120 : 150}>
          <LineChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
            <XAxis dataKey="minute" stroke="#64748b" fontSize={11} />
            <YAxis domain={[0, 50]} stroke="#64748b" fontSize={11} />
            <Tooltip
              contentStyle={{ backgroundColor: '#1e293b', border: '1px solid #334155', borderRadius: '8px', fontSize: '12px' }}
              labelFormatter={(v) => `Minute ${v}`}
            />
            <Line type="monotone" dataKey="perclos" stroke="#f59e0b" strokeWidth={2} dot={false} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
}
