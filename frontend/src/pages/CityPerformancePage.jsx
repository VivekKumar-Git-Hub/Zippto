import React from 'react'
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend,
  ResponsiveContainer, ReferenceLine, Cell,
} from 'recharts'
import { Card, Badge } from '../components/UiParts'
import { fmtNum, fmtInr, fmtInrCompact } from '../utils/format'

export default function CityPerformancePage({ cityData }) {
  const cities = cityData?.cities || []
  const stores = cityData?.stores || []
  const cityExp = cityData?.cityExpNight || []
  const cityNightSum = cityData?.byCityNightSummary || []

  const cityProfitSwitch = ['Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad'].map((c) => {
    const ctrl = cityExp.find((r) => r.city === c && r.experiment_group === 'control')
    const fd = cityExp.find((r) => r.city === c && r.experiment_group === 'free_delivery')
    return {
      city: c,
      controlCm: Number(ctrl?.cm_per_order || 0),
      freeDelCm: Number(fd?.cm_per_order || 0),
    }
  })

  const keepCities = cityProfitSwitch.filter((c) => c.controlCm >= 0)
  const pauseCities = cityProfitSwitch.filter((c) => c.controlCm < 0)

  return (
    <div className="space-y-5">
      <div className="rounded-xl border border-emerald-200 bg-emerald-50/60 p-4 text-xs text-emerald-950">
        <strong>Dynamic City Profit-Switch Finding:</strong> At full ₹25 delivery fee (Control),{' '}
        {keepCities.map((c, i) => (
          <span key={c.city}><strong>{c.city} ({fmtInr(c.controlCm, 2)}/ord)</strong>{i < keepCities.length - 1 ? ' and ' : ''}</span>
        ))}{' '}
        are <strong>margin-positive at night</strong>. Meanwhile,{' '}
        {pauseCities.map((c, i) => (
          <span key={c.city}><strong>{c.city} ({fmtInr(c.controlCm, 2)}/ord)</strong>{i < pauseCities.length - 1 ? ' and ' : ''}</span>
        ))}{' '}
        remain underwater due to low store-night density vs the 37.1 orders/store-night Control break-even threshold.
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card title="Night CM/Order: Control (₹25 Fee) vs Free Delivery" subtitle="Post-launch reference (all 896 store-nights)">
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={cityProfitSwitch}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="city" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => `₹${v}`} />
                <Tooltip formatter={(v) => fmtInr(v, 2)} />
                <ReferenceLine y={0} stroke="#0f172a" strokeWidth={1.5} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="controlCm" name="Control (₹25 Fee)" fill="#059669" radius={[4, 4, 0, 0]} />
                <Bar dataKey="freeDelCm" name="Free Delivery (₹0 Fee)" fill="#dc2626" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="Orders per Store-Night vs Break-Even" subtitle="Fixed store cost (₹2,300/night) demands ~37.1 orders at ₹25 fee (~47.2 blended)">
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={cityNightSum}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="city" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 11 }} domain={[0, 55]} />
                <Tooltip />
                <ReferenceLine y={37.1} stroke="#059669" strokeDasharray="4 4" label={{ value: 'Control BE (37.1)', fontSize: 10, fill: '#059669', position: 'insideTopRight' }} />
                <ReferenceLine y={47.2} stroke="#dc2626" strokeDasharray="4 4" label={{ value: 'Blended BE (47.2)', fontSize: 10, fill: '#dc2626', position: 'insideTopRight' }} />
                <Bar dataKey="avg_orders_per_store_night" name="Avg Orders / Store-Night" radius={[4, 4, 0, 0]}>
                  {cityNightSum.map((c, i) => (
                    <Cell key={i} fill={c.avg_orders_per_store_night >= 37.1 ? '#059669' : '#dc2626'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <Card title="City Performance Comparison (Live Filtered)" subtitle="Includes Night Share %, Night Repeat Rate, Overall Repeat Rate, and Dynamic Action Recommendation">
        <div className="overflow-x-auto">
          <table className="w-full text-xs tabular-nums">
            <thead>
              <tr className="border-b border-slate-200 text-left uppercase text-slate-500">
                <th className="py-2">City</th>
                <th className="py-2 text-right">Delivered</th>
                <th className="py-2 text-right">Net GMV</th>
                <th className="py-2 text-right">Night %</th>
                <th className="py-2 text-right">Night CM/Ord</th>
                <th className="py-2 text-right">Day CM/Ord</th>
                <th className="py-2 text-right">Night Repeat</th>
                <th className="py-2 text-right">Overall Repeat</th>
                <th className="py-2 text-right">Night On-Time</th>
                <th className="py-2 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {cities.map((c) => (
                <tr key={c.city}>
                  <td className="py-2.5 font-semibold text-slate-900">{c.city}</td>
                  <td className="py-2.5 text-right">{fmtNum(c.total_orders)}</td>
                  <td className="py-2.5 text-right">{fmtInrCompact(c.net_gmv)}</td>
                  <td className="py-2.5 text-right">{Number(c.night_share_pct || 0).toFixed(2)}%</td>
                  <td className={`py-2.5 text-right font-bold ${Number(c.night_cm_per_order) >= 0 ? 'text-emerald-700' : 'text-rose-700'}`}>
                    {c.night_cm_per_order !== null ? fmtInr(c.night_cm_per_order, 2) : '—'}
                  </td>
                  <td className="py-2.5 text-right text-emerald-700">
                    {c.day_cm_per_order !== null ? fmtInr(c.day_cm_per_order, 2) : '—'}
                  </td>
                  <td className="py-2.5 text-right">{Number(c.night_repeat_rate_pct || 0).toFixed(1)}%</td>
                  <td className="py-2.5 text-right">{Number(c.overall_repeat_rate_pct || 0).toFixed(1)}%</td>
                  <td className="py-2.5 text-right">{c.night_on_time_pct !== null ? `${Number(c.night_on_time_pct).toFixed(1)}%` : '—'}</td>
                  <td className="py-2.5 text-right">
                    <Badge color={String(c.recommended_action).startsWith('Keep') ? 'green' : 'red'}>
                      {c.recommended_action}
                    </Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card title="Night-Enabled Store Drill-Down (16 Stores × 56 Nights = 896 Store-Nights)">
        <div className="overflow-x-auto">
          <table className="w-full text-xs tabular-nums">
            <thead>
              <tr className="border-b border-slate-200 text-left uppercase text-slate-500">
                <th className="py-2">Store ID</th>
                <th className="py-2">City</th>
                <th className="py-2 text-right">Nights</th>
                <th className="py-2 text-right">Zero-Ord</th>
                <th className="py-2 text-right">Total Night Ord</th>
                <th className="py-2 text-right">Avg / Night</th>
                <th className="py-2 text-right">Fixed Cost</th>
                <th className="py-2 text-right">CM / Order</th>
                <th className="py-2 text-right">Profitable Nights</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {stores.map((s) => (
                <tr key={s.store_id}>
                  <td className="py-2 font-mono font-semibold text-slate-800">{s.store_id}</td>
                  <td className="py-2">{s.city}</td>
                  <td className="py-2 text-right">{s.store_nights}</td>
                  <td className="py-2 text-right">{s.zero_order_nights}</td>
                  <td className="py-2 text-right">{fmtNum(s.total_night_orders)}</td>
                  <td className="py-2 text-right">{Number(s.avg_orders_per_night).toFixed(1)}</td>
                  <td className="py-2 text-right">{fmtInrCompact(s.total_store_cost)}</td>
                  <td className={`py-2 text-right font-bold ${Number(s.cm_per_order) >= 0 ? 'text-emerald-700' : 'text-rose-700'}`}>
                    {fmtInr(s.cm_per_order, 2)}
                  </td>
                  <td className="py-2 text-right">
                    <Badge color={Number(s.profitable_nights) > 0 ? 'green' : 'red'}>
                      {s.profitable_nights} / {s.store_nights}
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
