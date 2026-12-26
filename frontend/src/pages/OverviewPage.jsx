import React from 'react'
import {
  BarChart, Bar, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
  Legend, ResponsiveContainer, ReferenceLine, Cell,
} from 'recharts'
import { AlertTriangle, CheckCircle2, FileDown, TrendingDown } from 'lucide-react'
import { KpiCard, Card, Badge } from '../components/UiParts'
import { fmtNum, fmtInr, fmtInrCompact, fmtPct } from '../utils/format'
import { CFO_MEMO_PDF_URL } from '../api/client'

export default function OverviewPage({ overview, weekly, cities, filters, onDrillCity }) {
  const k = overview.kpis
  const v = overview.cfoVerdict || {}
  const split = overview.nightVsDay || []
  const nightRow = split.find((r) => r.is_night === 1)
  const dayRow = split.find((r) => r.is_night === 0)
  const sn = v.storeNightsSummary || {}

  const windowLabel = filters?.sinceLaunch
    ? 'Post-Launch (28 Sep – 22 Nov 2026, W9–W16)'
    : 'All 16 Weeks (3 Aug – 22 Nov 2026, W1–W16)'

  const weeklyChart = (weekly || []).map((w) => ({
    label: `W${w.week_num}`,
    nightOrders: Number(w.night_orders),
    dayOrders: Number(w.day_orders),
    gmvL: Number((Number(w.total_gmv) / 1e5).toFixed(2)),
    netGmvL: Number((Number(w.net_gmv) / 1e5).toFixed(2)),
  }))

  const aovCompare = [
    { metric: 'Gross AOV (₹)', Night: Number(nightRow?.aov || 0), Day: Number(dayRow?.aov || 0) },
    { metric: 'Net Rev/Ord (₹)', Night: Number(nightRow?.avg_net_revenue || 0), Day: Number(dayRow?.avg_net_revenue || 0) },
    { metric: 'CM/Ord (₹)', Night: Number(nightRow?.cm_per_order || 0), Day: Number(dayRow?.cm_per_order || 0) },
  ]

  const slaCompare = [
    { metric: 'On-Time %', Night: Number(nightRow?.on_time_pct || 0), Day: Number(dayRow?.on_time_pct || 0), unit: '%' },
    { metric: 'SLA Breach %', Night: Number(nightRow?.sla_breach_pct || 0), Day: Number(dayRow?.sla_breach_pct || 0), unit: '%' },
    { metric: 'Avg Promised (min)', Night: Number(nightRow?.avg_promised_min || 0), Day: Number(dayRow?.avg_promised_min || 0), unit: 'm' },
    { metric: 'Avg Delivered (min)', Night: Number(nightRow?.avg_delivered_min || 0), Day: Number(dayRow?.avg_delivered_min || 0), unit: 'm' },
    { metric: 'Refund Rate (GMV %)', Night: Number(nightRow?.refund_rate_pct || 0), Day: Number(dayRow?.refund_rate_pct || 0), unit: '%' },
  ]

  const costBreakdown = nightRow ? [
    { name: '22% Margin', value: Number(nightRow.avg_gm_rev), color: '#2563eb' },
    { name: 'Delivery Fee', value: Number(nightRow.avg_delivery_fee), color: '#3b82f6' },
    { name: 'Rider Cost', value: -Number(nightRow.avg_rider_cost), color: '#f97316' },
    { name: 'Packaging', value: -Number(nightRow.avg_packaging_cost), color: '#f59e0b' },
    { name: 'Store Cost', value: -Number(nightRow.avg_store_cost), color: '#dc2626' },
    { name: 'Net CM', value: Number(nightRow.cm_per_order), color: Number(nightRow.cm_per_order) >= 0 ? '#059669' : '#991b1b' },
  ] : []

  const verdictColor = v.decision === 'Continue & Scale' ? 'green' : 'red'
  const keepList = (v.keepCitiesAtFullFee || []).join(', ') || 'None'
  const pauseList = (v.pauseOrConsolidateCities || []).join(', ') || 'None'

  return (
    <div className="space-y-5">
      {/* Dynamic CFO Verdict Card (100% DB-driven, zero hardcoded numbers!) */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="max-w-3xl space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <Badge color={verdictColor}>CFO Verdict: {v.decision || '—'}</Badge>
              <span className="text-xs text-slate-500">Global Baseline: Post-Launch W9–W16 (28 Sep – 22 Nov 2026)</span>
            </div>
            <h2 className="text-base font-bold text-slate-900">{v.headline}</h2>
            <p className="text-xs text-slate-600 leading-relaxed">
              <strong>Recommended Action:</strong> {v.recommendedAction}
            </p>
            <div className="flex flex-wrap gap-3 pt-1 text-[11px] text-slate-600">
              <span>Most resilient city (blended): <strong className="text-slate-900">{v.mostProfitableCity} ({fmtInr(v.mostProfitableCityBlendedCm, 2)}/ord)</strong></span>
              <span>•</span>
              <span>Least profitable city: <strong className="text-rose-700">{v.leastProfitableCity} ({fmtInr(v.leastProfitableCityBlendedCm, 2)}/ord)</strong></span>
              <span>•</span>
              <span>Keep (₹25 fee): <strong className="text-emerald-700">{keepList}</strong></span>
              <span>•</span>
              <span>Pause/Consolidate: <strong className="text-rose-700">{pauseList}</strong></span>
            </div>
          </div>

          <div className="flex flex-col items-end gap-2">
            <a
              href={CFO_MEMO_PDF_URL}
              target="_blank"
              rel="noopener noreferrer"
              download="Zippto_Night_Owl_CFO_Memo.pdf"
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-2 text-xs font-medium text-white shadow-sm transition hover:bg-slate-800"
            >
              <FileDown className="h-3.5 w-3.5" />
              Download CFO Memo (PDF)
            </a>
            <div className="flex flex-wrap justify-end gap-2 text-[11px]">
              <span className="inline-flex items-center gap-1 rounded-md border border-rose-200 bg-rose-50 px-2.5 py-1 text-rose-800">
                <TrendingDown className="h-3.5 w-3.5" />
                W{v.experimentLastWeek} Lift: <strong>{fmtPct(v.experimentLastWeekLiftPct, 2, true)}</strong>
              </span>
              <span className="inline-flex items-center gap-1 rounded-md border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-emerald-800">
                <CheckCircle2 className="h-3.5 w-3.5" />
                {sn.total_store_nights || 0} Store-Nights ({sn.zero_order_store_nights || 0} zero)
              </span>
              <span className="inline-flex items-center gap-1 rounded-md border border-amber-200 bg-amber-50 px-2.5 py-1 text-amber-800">
                <AlertTriangle className="h-3.5 w-3.5" />
                15m vs 10m SLA
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Active KPI Context + 12 KPIs (explicitly separating Night Repeat Rate vs Overall Repeat Rate!) */}
      <div className="text-[11px] font-medium text-slate-500">
        KPI Window: <strong className="text-slate-700">{windowLabel}</strong> • Hover the <span className="font-semibold">ⓘ</span> icon on any card for formula &amp; denominator.
      </div>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4 lg:grid-cols-6">
        <KpiCard
          label="Delivered Orders"
          value={fmtNum(k.total_orders)}
          subtext={`${fmtNum(k.unique_customers)} unique buyers`}
          tooltip="COUNT(*) of cleaned, deduplicated, non-test DELIVERED orders within active filters."
        />
        <KpiCard
          label="Gross GMV"
          value={fmtInrCompact(k.total_gmv)}
          subtext="Before refunds"
          tooltip="SUM(gmv) on eligible delivered orders (INR)."
        />
        <KpiCard
          label="Net GMV"
          value={fmtInrCompact(k.net_gmv)}
          subtext={`Refunds: ${fmtInrCompact(k.total_refunds)}`}
          tooltip="Gross GMV minus linked '-R' refund amounts (SUM(gmv - refund_amount))."
        />
        <KpiCard
          label="Gross AOV"
          value={fmtInr(k.aov, 2)}
          subtext="GMV / delivered order"
          tooltip="Gross GMV divided by eligible delivered orders (before discounts and refunds)."
        />
        <KpiCard
          label="Contribution Margin"
          value={fmtInrCompact(k.contribution_margin_total)}
          tone={Number(k.contribution_margin_total) >= 0 ? 'positive' : 'negative'}
          subtext={`Var CM: ${fmtInr(k.cm_before_store_per_order, 2)}/ord`}
          tooltip="SUM[0.22*(GMV-Discount) + DeliveryFee - Rider - ₹7 Pkg - NightStoreAlloc]."
        />
        <KpiCard
          label="CM / Order"
          value={fmtInr(k.cm_per_order, 2)}
          tone={Number(k.cm_per_order) >= 0 ? 'positive' : 'negative'}
          subtext={`Store alloc: ${fmtInr(k.avg_store_cost, 2)}/ord`}
          tooltip="Total Contribution Margin divided by eligible delivered orders."
        />
        <KpiCard
          label="Night Order Share"
          value={fmtPct(k.night_share_pct, 2)}
          subtext={`${fmtNum(k.night_orders)} night orders`}
          tooltip="Orders placed 00:00:00–03:59:59 IST / All filtered delivered orders × 100."
        />
        <KpiCard
          label="Night Repeat Rate"
          value={fmtPct(k.night_repeat_rate_pct, 2)}
          badge="Q8"
          tone="positive"
          subtext={`${fmtNum(k.night_repeat_buyers)} / ${fmtNum(k.night_unique_buyers)} night buyers`}
          tooltip="Q8 Official Metric: Customers with >=2 night orders / Customers with >=1 night order × 100."
        />
        <KpiCard
          label="Overall Repeat Rate"
          value={fmtPct(k.overall_repeat_rate_pct, 2)}
          subtext={`${fmtNum(k.overall_repeat_buyers)} / ${fmtNum(k.overall_unique_buyers)} buyers`}
          tooltip="All customers with >=2 total orders (day+night) / Total unique buyers × 100. Distinct from Night Repeat Rate."
        />
        <KpiCard
          label="On-Time Delivery"
          value={fmtPct(k.on_time_pct, 2)}
          subtext={`Breach: ${fmtPct(k.sla_breach_pct, 1)} • ${fmtNum(k.avg_delivered_min, 1)}m / ${fmtNum(k.avg_promised_min, 1)}m`}
          tooltip="Orders with delivered_minutes <= individual promised_minutes / Eligible delivered orders × 100."
        />
        <KpiCard
          label="SLA Breach %"
          value={fmtPct(k.sla_breach_pct, 2)}
          tone={Number(k.sla_breach_pct) > 25 ? 'warning' : 'neutral'}
          subtext="Delivered > promised min"
          tooltip="100% − On-Time Delivery % (orders exceeding individual promised_minutes)."
        />
        <KpiCard
          label="Refund Rate (GMV)"
          value={fmtPct(k.refund_rate_pct, 2)}
          tone={Number(k.refund_rate_pct) > 2.2 ? 'warning' : 'neutral'}
          subtext={`Order count: ${fmtPct(k.refund_order_pct, 2)}`}
          tooltip="Refunded GMV / Gross GMV × 100 (attributed to parent delivered order)."
        />
      </div>

      {/* Primary charts row */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card title="Night vs Day Orders by Week" subtitle="Weeks 1–8 were pre-launch (day only); night delivery launched Week 9 (28 Sep 2026)">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={weeklyChart}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip formatter={(v) => fmtNum(v)} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="dayOrders" name="Day (04–24 IST)" stackId="a" fill="#334155" />
                <Bar dataKey="nightOrders" name="Night (00–04 IST)" stackId="a" fill="#2563eb" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="GMV vs Net GMV Trend (₹ Lakhs)" subtitle="Weekly gross and post-refund GMV across active filters">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={weeklyChart}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => `₹${v}L`} />
                <Tooltip formatter={(v) => `₹${v} L`} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Line type="monotone" dataKey="gmvL" name="Gross GMV (₹L)" stroke="#0f172a" strokeWidth={2.2} dot={{ r: 3 }} />
                <Line type="monotone" dataKey="netGmvL" name="Net GMV (₹L)" stroke="#059669" strokeWidth={2.2} strokeDasharray="4 4" dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* City Net GMV & Night Unit Economics */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card title="City-Wise Net GMV (Click bar to filter city)" subtitle="Ranked by post-refund GMV within active filters">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={cities} layout="vertical" margin={{ left: 10 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis type="number" tick={{ fontSize: 11 }} tickFormatter={(v) => `₹${(v / 1e5).toFixed(0)}L`} />
                <YAxis dataKey="city" type="category" width={85} tick={{ fontSize: 12 }} />
                <Tooltip formatter={(v) => fmtInr(v, 0)} />
                <Bar
                  dataKey="net_gmv"
                  name="Net GMV"
                  fill="#1e3a8a"
                  radius={[0, 4, 4, 0]}
                  cursor="pointer"
                  onClick={(d) => onDrillCity && onDrillCity(d.city)}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="Night Order Per-Order Unit Economics Breakdown (₹)" subtitle="cost_sheet.json formula: 22% × (GMV − Discount) + Delivery Fee − Costs">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={costBreakdown}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => `₹${v}`} />
                <Tooltip formatter={(v) => fmtInr(v, 2)} />
                <ReferenceLine y={0} stroke="#0f172a" />
                <Bar dataKey="value" name="₹ / Order" radius={[4, 4, 0, 0]}>
                  {costBreakdown.map((e, i) => <Cell key={i} fill={e.color} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Night vs Day Economics & SLA */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card title="Night vs Day Economics Comparison" subtitle="Per-order Gross AOV, Net Revenue, and Contribution Margin">
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={aovCompare}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="metric" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => `₹${v}`} />
                <Tooltip formatter={(v) => fmtInr(v, 2)} />
                <ReferenceLine y={0} stroke="#0f172a" />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="Night" fill="#2563eb" radius={[4, 4, 0, 0]} />
                <Bar dataKey="Day" fill="#475569" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="On-Time Delivery, SLA Breach & Refund Comparison" subtitle="Per-order promised_minutes used (15m night vs 10m day)">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-left text-xs uppercase text-slate-500">
                  <th className="py-2">Metric</th>
                  <th className="py-2 text-right">Night (00–04 IST)</th>
                  <th className="py-2 text-right">Day (04–24 IST)</th>
                  <th className="py-2 text-right">Diff</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 tabular-nums">
                {slaCompare.map((r) => {
                  const diff = r.Night - r.Day
                  return (
                    <tr key={r.metric}>
                      <td className="py-2.5 font-medium text-slate-800">{r.metric}</td>
                      <td className="py-2.5 text-right">{r.Night.toFixed(2)}{r.unit}</td>
                      <td className="py-2.5 text-right">{r.Day.toFixed(2)}{r.unit}</td>
                      <td className={`py-2.5 text-right font-semibold ${diff > 0 && r.metric.includes('Refund') ? 'text-rose-600' : 'text-slate-700'}`}>
                        {diff >= 0 ? '+' : ''}{diff.toFixed(2)}{r.unit === '%' ? ' pp' : 'm'}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
    </div>
  )
}
