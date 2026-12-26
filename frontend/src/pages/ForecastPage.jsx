import React from 'react'
import {
  ComposedChart, Line, Area, XAxis, YAxis, CartesianGrid, Tooltip,
  Legend, ResponsiveContainer, ReferenceLine,
} from 'recharts'
import { Card, Badge, KpiCard } from '../components/UiParts'
import { fmtNum } from '../utils/format'

export default function ForecastPage({ forecast }) {
  const hist = forecast?.weekly_history || []
  const fc = forecast?.weekly_forecast || []
  const holdout = forecast?.holdout_evaluation_14d || {}
  const lims = forecast?.limitations || []

  // Merge history + forecast seamlessly
  const chartData = [
    ...hist.map((h, i) => ({
      label: `W${h.week_num}`,
      actual: h.orders,
      forecast: i === hist.length - 1 ? h.orders : null,
      ci95Low: i === hist.length - 1 ? h.orders : null,
      ci95High: i === hist.length - 1 ? h.orders : null,
      ci80Low: i === hist.length - 1 ? h.orders : null,
      ci80High: i === hist.length - 1 ? h.orders : null,
    })),
    ...fc.map((f) => ({
      label: `W${f.week_num}`,
      actual: null,
      forecast: f.orders,
      ci95Low: f.ci_95_low,
      ci95High: f.ci_95_high,
      ci80Low: f.ci_80_low,
      ci80High: f.ci_80_high,
    })),
  ]

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <KpiCard label="Forecast Horizon" value="4 Weeks" subtext="Weeks 17–20 (Nov 23 – Dec 20)" />
        <KpiCard label="W17 Predicted Orders" value={fmtNum(fc[0]?.orders)} subtext={`95% PI: ${fmtNum(fc[0]?.ci_95_low)}–${fmtNum(fc[0]?.ci_95_high)}`} />
        <KpiCard label="W20 Predicted Orders" value={fmtNum(fc[3]?.orders)} subtext={`95% PI: ${fmtNum(fc[3]?.ci_95_low)}–${fmtNum(fc[3]?.ci_95_high)}`} />
        <KpiCard label="Daily Trend Slope" value={`${forecast?.daily_trend_slope_orders_per_day}/day`} tone="warning" subtext="Driven by W9–W11 novelty decay" />
      </div>

      <Card
        title="4-Week Night Demand Forecast (Actual W9–W16 + Forecast W17–W20)"
        subtitle={`Model: ${forecast?.selected_model} • Best 14-day CV RMSE: ${forecast?.best_cv_model}`}
        right={<Badge color="blue">Directional Planning Range</Badge>}
      >
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="label" tick={{ fontSize: 11 }} />
              <YAxis domain={[2900, 4100]} tick={{ fontSize: 11 }} />
              <Tooltip formatter={(v) => (v !== null ? fmtNum(v) : '—')} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <ReferenceLine x="W16" stroke="#64748b" strokeDasharray="3 3" label={{ value: 'Forecast Start', fontSize: 10, fill: '#64748b' }} />
              <Area type="monotone" dataKey="ci95High" stroke="none" fill="#bfdbfe" fillOpacity={0.35} name="95% PI Upper" />
              <Area type="monotone" dataKey="ci80High" stroke="none" fill="#93c5fd" fillOpacity={0.35} name="80% PI Upper" />
              <Line type="monotone" dataKey="actual" name="Actual Night Orders" stroke="#0f172a" strokeWidth={2.5} dot={{ r: 4 }} />
              <Line type="monotone" dataKey="forecast" name="Forecast (OLS + DOW)" stroke="#2563eb" strokeWidth={2.5} strokeDasharray="5 5" dot={{ r: 4 }} />
              <Line type="monotone" dataKey="ci95Low" name="95% PI Lower" stroke="#93c5fd" strokeDasharray="2 2" dot={false} />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </Card>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card title="14-Day Holdout Model Validation" subtitle="Trained on first 42 post-launch days; evaluated on final 14 days">
          <div className="overflow-x-auto">
            <table className="w-full text-xs tabular-nums">
              <thead>
                <tr className="border-b border-slate-200 text-left uppercase text-slate-500">
                  <th className="py-2">Model</th>
                  <th className="py-2 text-right">MAE</th>
                  <th className="py-2 text-right">RMSE</th>
                  <th className="py-2 text-right">MAPE</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {Object.entries(holdout).map(([name, m]) => (
                  <tr key={name} className={name === forecast?.best_cv_model ? 'bg-blue-50/50 font-semibold' : ''}>
                    <td className="py-2.5">{name} {name === forecast?.best_cv_model && <Badge color="blue">Best CV</Badge>}</td>
                    <td className="py-2.5 text-right">{m.mae}</td>
                    <td className="py-2.5 text-right">{m.rmse}</td>
                    <td className="py-2.5 text-right">{m.mape_pct}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card title="Forecast Assumptions & Limitations">
          <ul className="space-y-2 text-xs text-slate-700 list-disc pl-4">
            {lims.map((l, i) => <li key={i}>{l}</li>)}
          </ul>
        </Card>
      </div>
    </div>
  )
}
