import React from 'react'
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend,
  ResponsiveContainer, ReferenceLine, Cell,
} from 'recharts'
import { Card, Badge, KpiCard } from '../components/UiParts'
import { fmtNum, fmtInr, fmtInrCompact, fmtPct } from '../utils/format'

export default function UnitEconomicsPage({ margins, hourly }) {
  const ue = margins?.unitEconomics
  const night = ue?.overall_night || {}
  const day = ue?.overall_day || {}
  const bands = ue?.by_hour_band || []
  const nightCtrl = ue?.night_control || {}
  const nightFd = ue?.night_free_delivery || {}
  const promos = ue?.night_by_promo || []

  const sensRows = [
    {
      label: 'Primary (cost_sheet.json exact: no refund deduction)',
      night: night.cm_per_order,
      day: day.cm_per_order,
      ctrl: nightCtrl.cm_per_order,
      fd: nightFd.cm_per_order,
    },
    {
      label: 'Sensitivity v2: 22% margin on (GMV − Refund − Discount)',
      night: night.cm_v2_refund_gm_per_order,
      day: day.cm_v2_refund_gm_per_order,
      ctrl: nightCtrl.cm_v2_refund_gm_per_order,
      fd: nightFd.cm_v2_refund_gm_per_order,
    },
    {
      label: 'Sensitivity v3: Full refund deducted from net revenue',
      night: night.cm_v3_refund_full_per_order,
      day: day.cm_v3_refund_full_per_order,
      ctrl: nightCtrl.cm_v3_refund_full_per_order,
      fd: nightFd.cm_v3_refund_full_per_order,
    },
  ]

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <KpiCard
          label="Night CM / Order"
          value={fmtInr(night.cm_per_order, 2)}
          tone="negative"
          subtext={`Total 8w: ${fmtInrCompact(night.cm_total)}`}
        />
        <KpiCard
          label="CM Before Store Cost"
          value={fmtInr(night.cm_before_store_cost_per_order, 2)}
          tone="positive"
          subtext="Variable margin IS positive!"
        />
        <KpiCard
          label="Break-Even Volume"
          value={`${fmtNum(night.breakeven_orders_per_store_night, 1)}/night`}
          tone="warning"
          subtext={`Actual avg: ${fmtNum(night.actual_orders_per_store_night, 1)} orders/store-night`}
        />
        <KpiCard
          label="Profitable Store-Nights"
          value={`${night.profitable_store_nights} / ${night.total_store_nights}`}
          tone="warning"
          subtext={`${night.profitable_store_nights_pct}% profitable (0 zero-order nights)`}
        />
      </div>

      {/* Hourly Contribution Margin + Rider Cost */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card title="Contribution Margin per Order by Hour (IST)" subtitle="Hours 00–03 IST are uniformly negative due to ₹58 rider cost + ₹70.23 fixed store allocation">
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={hourly || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="hour" tick={{ fontSize: 11 }} tickFormatter={(h) => `${h}h`} />
                <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => `₹${v}`} />
                <Tooltip formatter={(v) => fmtInr(v, 2)} />
                <ReferenceLine y={0} stroke="#0f172a" />
                <Bar dataKey="cm_per_order" name="CM / Order (₹)" radius={[3, 3, 0, 0]}>
                  {(hourly || []).map((h, i) => (
                    <Cell key={i} fill={h.is_night === 1 ? '#dc2626' : '#059669'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="Cost Stack per Order by Hour Band" subtitle="Rider cost jumps +71% at night (₹58 vs ₹34 day) plus ₹70.23 store-night overhead">
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={bands}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="hour_band" tick={{ fontSize: 10 }} interval={0} angle={-12} textAnchor="end" height={45} />
                <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => `₹${v}`} />
                <Tooltip formatter={(v) => fmtInr(v, 2)} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="rider_cost_per_order" name="Rider Cost" stackId="c" fill="#f97316" />
                <Bar dataKey="packaging_cost_per_order" name="Packaging" stackId="c" fill="#f59e0b" />
                <Bar dataKey="night_store_cost_per_order" name="Night Store Alloc" stackId="c" fill="#dc2626" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Refund Sensitivity & Promo */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card title="Contribution Margin Sensitivity (Refund Treatment)" subtitle="Headline conclusion holds across all three accounting definitions">
          <div className="overflow-x-auto">
            <table className="w-full text-xs tabular-nums">
              <thead>
                <tr className="border-b border-slate-200 text-left uppercase text-slate-500">
                  <th className="py-2">Definition</th>
                  <th className="py-2 text-right">Night All</th>
                  <th className="py-2 text-right">Night Ctrl</th>
                  <th className="py-2 text-right">Night Free</th>
                  <th className="py-2 text-right">Day</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {sensRows.map((r) => (
                  <tr key={r.label}>
                    <td className="py-2.5 pr-2 font-medium text-slate-700">{r.label}</td>
                    <td className="py-2.5 text-right font-bold text-rose-700">{fmtInr(r.night, 2)}</td>
                    <td className="py-2.5 text-right text-rose-600">{fmtInr(r.ctrl, 2)}</td>
                    <td className="py-2.5 text-right text-rose-800">{fmtInr(r.fd, 2)}</td>
                    <td className="py-2.5 text-right font-bold text-emerald-700">{fmtInr(r.day, 2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card title="Night Promo Code Impact (NIGHT15)" subtitle="Stacking NIGHT15 (₹59.82 avg discount) deepens per-order night losses by ₹13.91/order">
          <div className="overflow-x-auto">
            <table className="w-full text-xs tabular-nums">
              <thead>
                <tr className="border-b border-slate-200 text-left uppercase text-slate-500">
                  <th className="py-2">Promo</th>
                  <th className="py-2 text-right">Orders</th>
                  <th className="py-2 text-right">AOV</th>
                  <th className="py-2 text-right">Discount</th>
                  <th className="py-2 text-right">CM / Ord</th>
                  <th className="py-2 text-right">Total CM</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {promos.map((p) => (
                  <tr key={p.promo_code}>
                    <td className="py-2.5 font-semibold"><Badge color={p.promo_code === 'NIGHT15' ? 'amber' : 'slate'}>{p.promo_code}</Badge></td>
                    <td className="py-2.5 text-right">{fmtNum(p.orders)}</td>
                    <td className="py-2.5 text-right">{fmtInr(p.aov, 2)}</td>
                    <td className="py-2.5 text-right">{fmtInr(p.discount_per_order, 2)}</td>
                    <td className="py-2.5 text-right font-bold text-rose-700">{fmtInr(p.cm_per_order, 2)}</td>
                    <td className="py-2.5 text-right text-rose-700">{fmtInrCompact(p.cm_total)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-3 text-xs text-slate-500">
            Note: 100% of night-enabled store-nights (16 stores × 56 nights = 896 store-nights = ₹20,60,800) are included in the cost build-up.
            Zero-order store-nights count = <strong>{night.zero_order_store_nights}</strong> (min 10 orders/store-night in dataset).
          </p>
        </Card>
      </div>
    </div>
  )
}
