import { useEffect, useMemo, useState } from 'react'
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { money } from '../lib/format'
import { onThemeChange, readCssVars } from '../lib/theme'

export type Granularity = 'day' | 'week' | 'month' | 'year'
export type SeriesPoint = { start: string; end: string; revenue: string; expenses: string; net: string }

const SHORT = ['yan', 'fev', 'mar', 'apr', 'may', 'iyn', 'iyl', 'avg', 'sen', 'okt', 'noy', 'dek']
const LONG = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr']

// Seriya rangi entityga bog'langan (tartib o'zgarmaydi): tushum — 1, xarajat — 2, sof foyda — 3
const SERIES = [
  { key: 'revenue', label: 'Tushum', color: 'series-1' },
  { key: 'expenses', label: 'Xarajat', color: 'series-2' },
  { key: 'net', label: 'Sof foyda', color: 'series-3' },
] as const
const VARS = ['series-1', 'series-2', 'series-3', 'grid', 'axis', 'text-secondary', 'surface-1'] as const

function parts(iso: string) {
  const [y, m, d] = iso.split('-').map(Number)
  return { y, m, d }
}

export function tickLabel(iso: string, g: Granularity): string {
  const { y, m, d } = parts(iso)
  if (g === 'year') return String(y)
  if (g === 'month') return `${SHORT[m - 1]} ${String(y).slice(2)}`
  return `${d} ${SHORT[m - 1]}`
}

export function bucketLabel(p: { start: string; end: string }, g: Granularity): string {
  const s = parts(p.start)
  const e = parts(p.end)
  if (g === 'year') return String(s.y)
  if (g === 'month') return `${LONG[s.m - 1][0].toUpperCase()}${LONG[s.m - 1].slice(1)} ${s.y}`
  if (g === 'week') {
    return s.m === e.m
      ? `${s.d}–${e.d}-${LONG[s.m - 1]}, ${s.y}`
      : `${s.d}-${LONG[s.m - 1]} – ${e.d}-${LONG[e.m - 1]}, ${e.y}`
  }
  return `${s.d}-${LONG[s.m - 1]}, ${s.y}`
}

/** O'q uchun ixcham: $950, $12K, $1,2M */
function compact(v: number): string {
  const a = Math.abs(v)
  const sign = v < 0 ? '−' : ''
  if (a >= 1_000_000) return `${sign}$${(a / 1_000_000).toFixed(a >= 10_000_000 ? 0 : 1).replace('.', ',')}M`
  if (a >= 1_000) return `${sign}$${(a / 1_000).toFixed(a >= 10_000 ? 0 : 1).replace('.', ',')}K`
  return `${sign}$${Math.round(a)}`
}

type Row = { start: string; end: string; revenue: number; expenses: number; net: number }

function ChartTooltip(props: {
  active?: boolean
  payload?: { payload: Row }[]
  g: Granularity
  colors: Record<string, string>
}) {
  if (!props.active || !props.payload?.length) return null
  const row = props.payload[0].payload
  return (
    <div className="chart-tip">
      <div className="chart-tip-title">{bucketLabel(row, props.g)}</div>
      {SERIES.map((s) => (
        <div key={s.key} className="chart-tip-row">
          <span className="line-key" style={{ color: props.colors[s.color] }} aria-hidden />
          <strong>{money(row[s.key], 'USD')}</strong>
          <span className="muted">{s.label}</span>
        </div>
      ))}
    </div>
  )
}

/** Tushum, xarajat va sof foyda — bitta o'q (hammasi USD), har biri o'z chizig'i. */
export function RevenueChart({ series, granularity }: { series: SeriesPoint[]; granularity: Granularity }) {
  const [colors, setColors] = useState(() => readCssVars(VARS))
  const [asTable, setAsTable] = useState(false)
  useEffect(() => onThemeChange(() => setColors(readCssVars(VARS))), [])

  const rows: Row[] = useMemo(
    () =>
      series.map((p) => ({
        start: p.start,
        end: p.end,
        revenue: Number(p.revenue),
        expenses: Number(p.expenses),
        net: Number(p.net),
      })),
    [series],
  )
  const hasNegative = rows.some((r) => r.net < 0)
  // Davrda xarajat bo'lmasa sof foyda tushum chizig'ini to'liq yopib qo'yadi — uni chizmaymiz
  const netSameAsRevenue = rows.every((r) => r.expenses === 0)
  const drawn = SERIES.filter((s) => !(s.key === 'net' && netSameAsRevenue))

  return (
    <div className="revenue-chart">
      <div className="chart-bar">
        <ul className="legend" aria-label="Chiziqlar">
          {SERIES.map((s) => (
            <li key={s.key}>
              <span className="line-key" style={{ color: colors[s.color] }} aria-hidden />
              {s.key === 'net' && netSameAsRevenue ? 'Sof foyda (= tushum, xarajat yo‘q)' : s.label}
            </li>
          ))}
        </ul>
        <button className="link-btn" onClick={() => setAsTable((v) => !v)} aria-pressed={asTable}>
          {asTable ? 'Grafik' : 'Jadval'}
        </button>
      </div>

      {asTable ? (
        <div className="table-wrap">
          <table className="table table-series">
            <thead>
              <tr>
                <th>Davr</th>
                {SERIES.map((s) => (
                  <th key={s.key} className="num">
                    {s.label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {[...rows].reverse().map((r) => (
                <tr key={r.start}>
                  <td>{bucketLabel(r, granularity)}</td>
                  {SERIES.map((s) => (
                    <td key={s.key} className="num mono">
                      {money(r[s.key], 'USD')}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div
          className="chart-box"
          role="img"
          aria-label={`Tushum, xarajat va sof foyda grafigi, ${rows.length} nuqta. Aniq qiymatlar «Jadval» tugmasida.`}
        >
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={rows} margin={{ top: 8, right: 12, bottom: 0, left: 4 }}>
              <CartesianGrid stroke={colors.grid} vertical={false} />
              <XAxis
                dataKey="start"
                tickFormatter={(v: string) => tickLabel(v, granularity)}
                stroke={colors.axis}
                tick={{ fill: colors['text-secondary'], fontSize: 12 }}
                tickLine={false}
                minTickGap={18}
              />
              <YAxis
                tickFormatter={compact}
                stroke="none"
                tick={{ fill: colors['text-secondary'], fontSize: 12 }}
                width={56}
              />
              {hasNegative && <ReferenceLine y={0} stroke={colors.axis} />}
              <Tooltip
                content={<ChartTooltip g={granularity} colors={colors} />}
                cursor={{ stroke: colors.axis, strokeWidth: 1 }}
                isAnimationActive={false}
              />
              {drawn.map((s) => (
                <Line
                  key={s.key}
                  type="linear"
                  dataKey={s.key}
                  name={s.label}
                  stroke={colors[s.color]}
                  strokeWidth={2}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  dot={false}
                  activeDot={{ r: 4.5, fill: colors[s.color], stroke: colors['surface-1'], strokeWidth: 2 }}
                  isAnimationActive={false}
                />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  )
}
