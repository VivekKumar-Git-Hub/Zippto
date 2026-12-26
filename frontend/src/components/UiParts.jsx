import React from 'react'
import { Info } from 'lucide-react'

export function KpiCard({ label, value, subtext, tone = 'neutral', badge, tooltip }) {
  const toneClasses = {
    positive: 'border-emerald-200 bg-emerald-50/40',
    negative: 'border-rose-200 bg-rose-50/40',
    warning: 'border-amber-200 bg-amber-50/40',
    neutral: 'border-slate-200 bg-white',
  }
  const valueClasses = {
    positive: 'text-emerald-700',
    negative: 'text-rose-700',
    warning: 'text-amber-700',
    neutral: 'text-slate-900',
  }
  return (
    <div className={`group relative rounded-xl border p-4 shadow-sm transition hover:shadow ${toneClasses[tone]}`}>
      <div className="flex items-start justify-between gap-2">
        <span className="flex items-center gap-1 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
          {label}
          {tooltip && (
            <span className="relative inline-flex cursor-help items-center text-slate-400 hover:text-blue-700" title={tooltip}>
              <Info className="h-3.5 w-3.5" />
            </span>
          )}
        </span>
        {badge && (
          <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-600">
            {badge}
          </span>
        )}
      </div>
      <div className={`mt-2 text-2xl font-bold tabular-nums ${valueClasses[tone]}`}>{value}</div>
      {subtext && <div className="mt-1 text-xs text-slate-500">{subtext}</div>}
    </div>
  )
}

export function Card({ title, subtitle, right, children, className = '' }) {
  return (
    <section className={`rounded-xl border border-slate-200 bg-white p-5 shadow-sm ${className}`}>
      {(title || right) && (
        <div className="mb-4 flex flex-wrap items-start justify-between gap-2">
          <div>
            {title && <h3 className="text-sm font-semibold text-slate-900">{title}</h3>}
            {subtitle && <p className="mt-0.5 text-xs text-slate-500">{subtitle}</p>}
          </div>
          {right}
        </div>
      )}
      {children}
    </section>
  )
}

export function Badge({ children, color = 'slate' }) {
  const map = {
    slate: 'bg-slate-100 text-slate-700',
    green: 'bg-emerald-100 text-emerald-800',
    red: 'bg-rose-100 text-rose-800',
    amber: 'bg-amber-100 text-amber-800',
    blue: 'bg-blue-100 text-blue-800',
  }
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${map[color]}`}>
      {children}
    </span>
  )
}

export function LoadingState({ text = 'Loading validated metrics...' }) {
  return (
    <div className="flex h-56 items-center justify-center rounded-xl border border-dashed border-slate-300 bg-white text-sm text-slate-500">
      <div className="flex items-center gap-2">
        <div className="h-4 w-4 animate-spin rounded-full border-2 border-slate-300 border-t-blue-700" />
        <span>{text}</span>
      </div>
    </div>
  )
}
