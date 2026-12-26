import React from 'react'
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
} from 'recharts'
import { Card, KpiCard, Badge } from '../components/UiParts'
import { fmtNum, fmtPct } from '../utils/format'

export default function CustomerBehaviourPage({ retention }) {
  const nRep = retention?.nightRepeatSummary || {}
  const dRep = retention?.dayRepeatSummary || {}
  const buckets = retention?.nightOrderFrequencyBuckets || []
  const halo = retention?.daytimeHalo || {}
  const tiers = halo.by_night_frequency_tier || []
  const did = halo.did_change_pre_to_post || {}

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <KpiCard
          label="Night Repeat Rate"
          value={fmtPct(nRep.night_repeat_rate_pct, 2)}
          tone="positive"
          subtext={`${fmtNum(nRep.repeat_night_buyers)} of ${fmtNum(nRep.unique_night_buyers)} night buyers`}
        />
        <KpiCard
          label="Avg Night Orders / Buyer"
          value={fmtNum(nRep.avg_night_orders_per_buyer, 2)}
          subtext="Within 8-week post-launch window"
        />
        <KpiCard
          label="Day Repeat Rate"
          value={fmtPct(dRep.day_repeat_rate_pct, 2)}
          subtext={`${fmtNum(dRep.unique_day_buyers)} unique day buyers`}
        />
        <KpiCard
          label="Daytime Halo DiD Estimate"
          value={`${Number(did.did_estimate || 0) >= 0 ? '+' : ''}${Number(did.did_estimate || 0).toFixed(4)}`}
          tone="warning"
          subtext={`p = ${did.p_value} (Not significant)`}
        />
      </div>

      <div className="rounded-xl border border-amber-200 bg-amber-50/60 p-4 text-xs text-amber-950">
        <strong>Bonus A — Does night ordering build daytime habits?</strong> No evidence in the data.
        Post-launch daytime orders are virtually identical for night buyers ({halo.post_launch_day_orders_per_user?.night_users} orders/user)
        versus non-night users ({halo.post_launch_day_orders_per_user?.non_night_users} orders/user, p = {halo.post_launch_day_orders_per_user?.p_value}).
        Controlling for pre-launch baseline (W1–W8) yields a Difference-in-Differences change of{' '}
        <strong>{did.did_estimate} orders/user (p = {did.p_value})</strong> — statistically indistinguishable from zero.
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card title="Night Buyer Order Frequency Distribution" subtitle="Count of unique customers by number of night orders placed since launch">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={buckets}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="bucket" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip formatter={(v) => fmtNum(v)} />
                <Bar dataKey="customers" name="Unique Customers" fill="#1e3a8a" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="Daytime Ordering: Pre-Launch vs Post-Launch by Night Tier" subtitle="High-frequency night users ordered the same volume during the day before AND after launch">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={tiers}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="tier" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} domain={[3.0, 3.6]} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="pre_day_orders_per_user" name="Pre-Launch Day Ord/User (W1–8)" fill="#64748b" radius={[4, 4, 0, 0]} />
                <Bar dataKey="post_day_orders_per_user" name="Post-Launch Day Ord/User (W9–16)" fill="#2563eb" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <Card title="Cohort Daytime Activity Table (Difference-in-Differences Check)">
        <div className="overflow-x-auto">
          <table className="w-full text-xs tabular-nums">
            <thead>
              <tr className="border-b border-slate-200 text-left uppercase text-slate-500">
                <th className="py-2">Night Frequency Tier</th>
                <th className="py-2 text-right">Users</th>
                <th className="py-2 text-right">Pre-Launch Day/User</th>
                <th className="py-2 text-right">Post-Launch Day/User</th>
                <th className="py-2 text-right">Delta</th>
                <th className="py-2 text-right">% Change</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {tiers.map((t) => (
                <tr key={t.tier}>
                  <td className="py-2.5 font-semibold text-slate-800">{t.tier}</td>
                  <td className="py-2.5 text-right">{fmtNum(t.users)}</td>
                  <td className="py-2.5 text-right">{Number(t.pre_day_orders_per_user).toFixed(3)}</td>
                  <td className="py-2.5 text-right">{Number(t.post_day_orders_per_user).toFixed(3)}</td>
                  <td className="py-2.5 text-right">{t.delta_day_orders >= 0 ? '+' : ''}{Number(t.delta_day_orders).toFixed(3)}</td>
                  <td className="py-2.5 text-right">
                    <Badge color={Math.abs(t.pct_change_day_orders) < 2 ? 'slate' : 'green'}>
                      {t.pct_change_day_orders >= 0 ? '+' : ''}{t.pct_change_day_orders}%
                    </Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
