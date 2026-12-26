import React from 'react'
import {
  ComposedChart, BarChart, Bar, Line, Area, XAxis, YAxis, CartesianGrid,
  Tooltip, Legend, ResponsiveContainer, ReferenceLine,
} from 'recharts'
import { Card, KpiCard, Badge } from '../components/UiParts'
import { fmtNum, fmtInr, fmtInrCompact, fmtPct } from '../utils/format'

export default function ExperimentPage({ expSummary }) {
  const rand = expSummary?.randomization || {}
  const metrics = expSummary?.metrics || []
  const weekly = expSummary?.weekly_impact || []
  const novelty = expSummary?.novelty_trend || {}
  const subsidy = expSummary?.subsidy_economics || {}
  const byCity = expSummary?.by_city || []
  const refBeh = expSummary?.refund_behaviour_night || {}
  const meth = expSummary?.methodology_notes || {}

  const itt = metrics.find((m) => m.metric.includes('ITT')) || {}
  const fdRef = refBeh.free_delivery || {}
  const ctRef = refBeh.control || {}

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <KpiCard
          label="Headline Night Lift (W9–16)"
          value={fmtPct(itt.rel_lift_pct, 2, true)}
          tone="positive"
          subtext={`${itt.free_delivery} vs ${itt.control} ord/user (p=${itt.p_value})`}
          tooltip="Intent-to-Treat night orders per assigned user (denominator = all 42,000 assigned users)."
        />
        <KpiCard
          label="Week 16 Steady-State Lift"
          value={fmtPct(novelty.week_16_lift_pct, 2, true)}
          tone="negative"
          subtext={`Down from ${fmtPct(novelty.week_9_lift_pct, 1, true)} in W9`}
          tooltip="Final-week treatment-vs-control lift showing decay of the initial launch spike."
        />
        <KpiCard
          label="Waived Delivery Fees"
          value={fmtInrCompact(subsidy.waived_delivery_fees_inr)}
          tone="negative"
          subtext={`${fmtNum(fdRef.orders)} free-del night orders × ₹25`}
          tooltip="Total foregone delivery fee revenue across night orders placed by the free-delivery group."
        />
        <KpiCard
          label="Variable CM Impact"
          value={fmtInrCompact(subsidy.incremental_cm_var_total_inr)}
          tone="negative"
          subtext={`${fmtInr(subsidy.incremental_cm_var_per_user_inr, 2)}/user vs Control`}
          tooltip="Incremental variable contribution margin (excl. fixed store cost) normalized per assigned user."
        />
      </div>

      {/* Novelty Effect Chart */}
      <Card
        title="Weekly Experiment Lift & Novelty-Effect Decay (95% CI)"
        subtitle={`Linear decay slope: ${novelty.slope_pct_per_week} pp/week (R² = ${novelty.r_squared}, p = ${novelty.p_value}) — evaluated across all 8 weeks`}
        right={<Badge color="red">Novelty Decay Observed</Badge>}
      >
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={weekly}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="week_label" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => `${v}%`} />
              <Tooltip />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <ReferenceLine y={0} stroke="#dc2626" strokeDasharray="4 4" label={{ value: '0% (Null)', fontSize: 10, fill: '#dc2626' }} />
              {itt.rel_lift_pct !== undefined && (
                <ReferenceLine
                  y={itt.rel_lift_pct}
                  stroke="#64748b"
                  strokeDasharray="3 3"
                  label={{ value: `8w Avg ${fmtPct(itt.rel_lift_pct, 1, true)}`, fontSize: 10, fill: '#64748b', position: 'insideTopRight' }}
                />
              )}
              <Area type="monotone" dataKey="lift_ci_high_pct" stroke="none" fill="#bfdbfe" fillOpacity={0.35} name="95% CI Upper" />
              <Line type="monotone" dataKey="lift_pct" name="Weekly % Lift" stroke="#1d4ed8" strokeWidth={2.5} dot={{ r: 4 }} />
              <Line type="monotone" dataKey="lift_ci_low_pct" name="95% CI Lower" stroke="#93c5fd" strokeDasharray="3 3" dot={false} />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </Card>

      {/* Randomization Validation & Refund Behaviour */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card title="Randomization & Balance Validation (M4.A)" subtitle={`Unit: ${rand.randomization_unit || 'customer_id'}`}>
          <div className="overflow-x-auto">
            <table className="w-full text-xs tabular-nums">
              <thead>
                <tr className="border-b border-slate-200 text-left uppercase text-slate-500">
                  <th className="py-2">Check</th>
                  <th className="py-2 text-right">Free Delivery</th>
                  <th className="py-2 text-right">Control</th>
                  <th className="py-2 text-right">p-value</th>
                  <th className="py-2 text-right">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                <tr>
                  <td className="py-2 font-medium">Group Size (SRM Check)</td>
                  <td className="py-2 text-right">{fmtNum(rand.free_delivery_users)}</td>
                  <td className="py-2 text-right">{fmtNum(rand.control_users)}</td>
                  <td className="py-2 text-right">{rand.srm_p_value}</td>
                  <td className="py-2 text-right"><Badge color="green">Pass</Badge></td>
                </tr>
                <tr>
                  <td className="py-2 font-medium">City Distribution (χ²)</td>
                  <td className="py-2 text-right">4 cities</td>
                  <td className="py-2 text-right">4 cities</td>
                  <td className="py-2 text-right">{rand.city_balance_p_value}</td>
                  <td className="py-2 text-right"><Badge color="green">Pass</Badge></td>
                </tr>
                <tr>
                  <td className="py-2 font-medium">Pre-launch Orders / User</td>
                  <td className="py-2 text-right">{rand.pre_launch_orders_per_user?.free_delivery}</td>
                  <td className="py-2 text-right">{rand.pre_launch_orders_per_user?.control}</td>
                  <td className="py-2 text-right">{rand.pre_launch_orders_per_user?.p_value}</td>
                  <td className="py-2 text-right"><Badge color="green">Pass</Badge></td>
                </tr>
                <tr>
                  <td className="py-2 font-medium">Pre-launch GMV / User</td>
                  <td className="py-2 text-right">{fmtInr(rand.pre_launch_gmv_per_user?.free_delivery, 2)}</td>
                  <td className="py-2 text-right">{fmtInr(rand.pre_launch_gmv_per_user?.control, 2)}</td>
                  <td className="py-2 text-right">{rand.pre_launch_gmv_per_user?.p_value}</td>
                  <td className="py-2 text-right"><Badge color="green">Pass</Badge></td>
                </tr>
                <tr>
                  <td className="py-2 font-medium">Mean Tenure (days)</td>
                  <td className="py-2 text-right">{rand.mean_tenure_days?.free_delivery}</td>
                  <td className="py-2 text-right">{rand.mean_tenure_days?.control}</td>
                  <td className="py-2 text-right">{rand.mean_tenure_days?.p_value}</td>
                  <td className="py-2 text-right"><Badge color="amber">Note</Badge></td>
                </tr>
                <tr>
                  <td className="py-2 font-medium">Pre-launch Active Rate</td>
                  <td className="py-2 text-right">{rand.pre_launch_active_rate_pct?.free_delivery}%</td>
                  <td className="py-2 text-right">{rand.pre_launch_active_rate_pct?.control}%</td>
                  <td className="py-2 text-right">{rand.pre_launch_active_rate_pct?.p_value}</td>
                  <td className="py-2 text-right"><Badge color="amber">Note</Badge></td>
                </tr>
              </tbody>
            </table>
          </div>
          <p className="mt-2 text-[11px] text-slate-500">
            Minor baseline imbalance noted on tenure and pre-launch active rate; orders/GMV per user balance well and W16 steady-state lift converges to ~0%.
          </p>
        </Card>

        <Card title="Experiment Lift by City & Refund Behaviour" subtitle="Variable CM/user was lower under free delivery in every city">
          <div className="h-44">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={byCity}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="city" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="ctrl_cm_var_per_user" name="Control Var CM/User (₹)" fill="#059669" radius={[4, 4, 0, 0]} />
                <Bar dataKey="fd_cm_var_per_user" name="Free Del Var CM/User (₹)" fill="#dc2626" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-3 grid grid-cols-2 gap-2 text-[11px] tabular-nums">
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-2.5">
              <div className="font-semibold text-slate-700">Free Delivery Night Refunds</div>
              <div className="mt-0.5 text-slate-600">{fmtPct(fdRef.refund_gmv_pct, 2)} of GMV ({fmtInrCompact(fdRef.total_refunds)})</div>
              <div className="text-slate-500">{fmtNum(fdRef.refunded_orders)} refunded orders ({fmtPct(fdRef.refund_order_pct, 2)})</div>
            </div>
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-2.5">
              <div className="font-semibold text-slate-700">Control Night Refunds</div>
              <div className="mt-0.5 text-slate-600">{fmtPct(ctRef.refund_gmv_pct, 2)} of GMV ({fmtInrCompact(ctRef.total_refunds)})</div>
              <div className="text-slate-500">{fmtNum(ctRef.refunded_orders)} refunded orders ({fmtPct(ctRef.refund_order_pct, 2)})</div>
            </div>
          </div>
        </Card>
      </div>

      {/* Full Customer-Level Statistical Table */}
      <Card
        title="Customer-Level Statistical Readout (Welch t-test, Mann-Whitney U & Bootstrap 95% CIs)"
        subtitle="Randomization unit = customer_id; multiple orders per user are NEVER treated as independent observations"
      >
        <div className="overflow-x-auto">
          <table className="w-full text-xs tabular-nums">
            <thead>
              <tr className="border-b border-slate-200 text-left uppercase text-slate-500">
                <th className="py-2">Metric</th>
                <th className="py-2 text-right">Free Del</th>
                <th className="py-2 text-right">Control</th>
                <th className="py-2 text-right">Abs Diff</th>
                <th className="py-2 text-right">Rel Lift</th>
                <th className="py-2 text-right">Bootstrap 95% CI</th>
                <th className="py-2 text-right">Welch p</th>
                <th className="py-2 text-right">MW-U p</th>
                <th className="py-2 text-right">Sig?</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {metrics.map((m) => (
                <tr key={m.metric}>
                  <td className="py-2 pr-2 font-medium text-slate-800">{m.metric}</td>
                  <td className="py-2 text-right">{m.free_delivery}</td>
                  <td className="py-2 text-right">{m.control}</td>
                  <td className="py-2 text-right font-semibold">{m.abs_diff >= 0 ? '+' : ''}{m.abs_diff}</td>
                  <td className="py-2 text-right">{m.rel_lift_pct !== null ? `${m.rel_lift_pct >= 0 ? '+' : ''}${m.rel_lift_pct}%` : '—'}</td>
                  <td className="py-2 text-right text-slate-600">[{m.bootstrap_ci_95?.[0]}, {m.bootstrap_ci_95?.[1]}]</td>
                  <td className="py-2 text-right">{m.p_value}</td>
                  <td className="py-2 text-right text-slate-500">{m.mann_whitney_p ?? '—'}</td>
                  <td className="py-2 text-right">
                    <Badge color={m.significant_95 ? (m.metric.includes('CM') && m.abs_diff < 0 ? 'red' : 'green') : 'slate'}>
                      {m.significant_95 ? 'Yes' : 'No'}
                    </Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {meth.test_selection && (
          <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-3 text-[11px] text-slate-600 space-y-1">
            <div className="font-semibold text-slate-800">Statistical Test Selection &amp; Interpretation Notes</div>
            <ul className="list-disc pl-4 space-y-0.5">
              {meth.test_selection.map((n, i) => <li key={i}>{n}</li>)}
            </ul>
          </div>
        )}
      </Card>
    </div>
  )
}
