import React from 'react'
import {
  ComposedChart, Bar, Line, LineChart, XAxis, YAxis,
  CartesianGrid, Tooltip, Legend, ResponsiveContainer, ReferenceLine,
} from 'recharts'
import { Card } from '../components/UiParts'
import { fmtNum, fmtInr, fmtInrCompact } from '../utils/format'

export default function OrdersRevenuePage({ weekly, hourly }) {
  const wkData = (weekly || []).map((w) => ({
    label: `W${w.week_num}`,
    weekStart: w.week_start,
    nightOrders: Number(w.night_orders),
    dayOrders: Number(w.day_orders),
    nightShare: Number(w.night_share_pct),
    gmvL: Number((Number(w.total_gmv) / 1e5).toFixed(2)),
    netGmvL: Number((Number(w.net_gmv) / 1e5).toFixed(2)),
    refundsK: Number((Number(w.refunds) / 1e3).toFixed(1)),
    refundRatePct: Number(w.refund_rate_pct || 0),
    aov: Number(w.aov || 0),
    nightAov: w.night_aov ? Number(w.night_aov) : null,
    dayAov: w.day_aov ? Number(w.day_aov) : null,
    totalCmL: Number((Number(w.total_cm) / 1e5).toFixed(2)),
  }))

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card title="Orders & Night Share (%) by Week" subtitle="Reflects active City, Hour Band, Week, and Experiment filters">
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={wkData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                <YAxis yAxisId="left" tick={{ fontSize: 11 }} />
                <YAxis yAxisId="right" orientation="right" tick={{ fontSize: 11 }} tickFormatter={(v) => `${v}%`} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar yAxisId="left" dataKey="dayOrders" name="Day Orders" stackId="o" fill="#475569" />
                <Bar yAxisId="left" dataKey="nightOrders" name="Night Orders" stackId="o" fill="#2563eb" />
                <Line yAxisId="right" type="monotone" dataKey="nightShare" name="Night Share %" stroke="#d97706" strokeWidth={2.2} dot={{ r: 3 }} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="Weekly GMV, Net GMV & Total CM (₹ Lakhs)" subtitle="Revenue expanded at launch while contribution margin flattened under night losses">
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={wkData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => `₹${v}L`} />
                <Tooltip formatter={(v) => `₹${v} L`} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Line type="monotone" dataKey="gmvL" name="Gross GMV (₹L)" stroke="#0f172a" strokeWidth={2.2} />
                <Line type="monotone" dataKey="netGmvL" name="Net GMV (₹L)" stroke="#059669" strokeWidth={2} strokeDasharray="4 4" />
                <Line type="monotone" dataKey="totalCmL" name="Contribution Margin (₹L)" stroke="#2563eb" strokeWidth={2.2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* NEW: AOV Trend & Refund Rate Trend */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card title="Gross AOV Trends (Night vs Day, ₹)" subtitle="Night baskets consistently average ~₹100 less than daytime baskets">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={wkData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                <YAxis domain={[430, 620]} tick={{ fontSize: 11 }} tickFormatter={(v) => `₹${v}`} />
                <Tooltip formatter={(v) => (v !== null ? fmtInr(v, 2) : '—')} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Line type="monotone" dataKey="dayAov" name="Day AOV (₹)" stroke="#334155" strokeWidth={2.2} dot={{ r: 3 }} />
                <Line type="monotone" dataKey="nightAov" name="Night AOV (₹)" stroke="#2563eb" strokeWidth={2.2} dot={{ r: 3 }} connectNulls={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="Weekly Refund Rate Trend (GMV %)" subtitle="Refunded GMV as % of Gross GMV across weeks">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={wkData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                <YAxis yAxisId="pct" tick={{ fontSize: 11 }} tickFormatter={(v) => `${v}%`} />
                <YAxis yAxisId="inr" orientation="right" tick={{ fontSize: 11 }} tickFormatter={(v) => `₹${v}K`} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar yAxisId="inr" dataKey="refundsK" name="Refunds (₹K)" fill="#fda4af" radius={[3, 3, 0, 0]} />
                <Line yAxisId="pct" type="monotone" dataKey="refundRatePct" name="Refund Rate %" stroke="#be123c" strokeWidth={2.2} dot={{ r: 3 }} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <Card title="Hourly Delivery Time vs Promised SLA (The On-Time % Illusion)" subtitle="Night averages 12.51m vs 9.12m day — slower in reality, but measured against a 15m promised SLA vs 10m day SLA">
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={hourly || []}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="hour" tick={{ fontSize: 11 }} tickFormatter={(h) => `${h}h`} />
              <YAxis yAxisId="min" tick={{ fontSize: 11 }} tickFormatter={(v) => `${v}m`} />
              <YAxis yAxisId="pct" orientation="right" tick={{ fontSize: 11 }} tickFormatter={(v) => `${v}%`} domain={[0, 100]} />
              <Tooltip />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Bar yAxisId="min" dataKey="avg_delivered_min" name="Avg Delivered (min)" fill="#3b82f6" />
              <Line yAxisId="min" type="stepAfter" dataKey="avg_promised_min" name="Promised SLA (min)" stroke="#0f172a" strokeWidth={2} dot={false} />
              <Line yAxisId="pct" type="monotone" dataKey="on_time_pct" name="On-Time %" stroke="#059669" strokeWidth={2} dot={{ r: 2 }} />
              <ReferenceLine x={3} yAxisId="min" stroke="#dc2626" strokeDasharray="3 3" />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </Card>

      <Card title="Weekly Summary Table">
        <div className="overflow-x-auto">
          <table className="w-full text-xs tabular-nums">
            <thead>
              <tr className="border-b border-slate-200 text-left uppercase text-slate-500">
                <th className="py-2">Week</th>
                <th className="py-2">Start Date</th>
                <th className="py-2 text-right">Night</th>
                <th className="py-2 text-right">Day</th>
                <th className="py-2 text-right">Total</th>
                <th className="py-2 text-right">Night %</th>
                <th className="py-2 text-right">Gross AOV</th>
                <th className="py-2 text-right">Net GMV</th>
                <th className="py-2 text-right">Refund %</th>
                <th className="py-2 text-right">Total CM</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(weekly || []).map((w) => (
                <tr key={w.week_num} className={w.week_num >= 9 ? 'bg-blue-50/30' : ''}>
                  <td className="py-2 font-semibold">W{w.week_num}</td>
                  <td className="py-2 text-slate-600">{w.week_start}</td>
                  <td className="py-2 text-right">{fmtNum(w.night_orders)}</td>
                  <td className="py-2 text-right">{fmtNum(w.day_orders)}</td>
                  <td className="py-2 text-right font-medium">{fmtNum(w.total_orders)}</td>
                  <td className="py-2 text-right">{Number(w.night_share_pct).toFixed(2)}%</td>
                  <td className="py-2 text-right">{fmtInr(w.aov, 2)}</td>
                  <td className="py-2 text-right">{fmtInrCompact(w.net_gmv)}</td>
                  <td className="py-2 text-right text-rose-700">{Number(w.refund_rate_pct).toFixed(2)}%</td>
                  <td className="py-2 text-right font-semibold text-emerald-700">{fmtInrCompact(w.total_cm)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
