import React, { useEffect, useState, useCallback } from 'react'
import {
  LayoutDashboard, ShoppingBag, Calculator, Building2, Users,
  FlaskConical, TrendingUp, MessageSquareText, ShieldCheck, Filter, RotateCcw, Moon, FileDown,
} from 'lucide-react'
import { zipptoApi, CFO_MEMO_PDF_URL } from './api/client'
import { LoadingState, Badge } from './components/UiParts'
import OverviewPage from './pages/OverviewPage'
import OrdersRevenuePage from './pages/OrdersRevenuePage'
import UnitEconomicsPage from './pages/UnitEconomicsPage'
import CityPerformancePage from './pages/CityPerformancePage'
import CustomerBehaviourPage from './pages/CustomerBehaviourPage'
import ExperimentPage from './pages/ExperimentPage'
import ForecastPage from './pages/ForecastPage'
import AskDataPage from './pages/AskDataPage'
import DataQualityPage from './pages/DataQualityPage'

const NAV = [
  { id: 'overview', label: 'Executive Overview', icon: LayoutDashboard },
  { id: 'orders', label: 'Orders & Revenue', icon: ShoppingBag },
  { id: 'unit-econ', label: 'Unit Economics', icon: Calculator },
  { id: 'cities', label: 'City Performance', icon: Building2 },
  { id: 'customers', label: 'Customer Behaviour', icon: Users },
  { id: 'experiment', label: 'Experiment Analysis', icon: FlaskConical },
  { id: 'forecast', label: 'Demand Forecast', icon: TrendingUp },
  { id: 'ask-data', label: 'Ask the Data', icon: MessageSquareText },
  { id: 'data-quality', label: 'Data Quality & 12 Qs', icon: ShieldCheck },
]

const DEFAULT_FILTERS = {
  city: '',
  hourBand: '',
  week: '',
  experimentGroup: '',
  segment: 'all',
  sinceLaunch: true,
}

export default function App() {
  const [page, setPage] = useState('overview')
  const [filters, setFilters] = useState(DEFAULT_FILTERS)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const [overview, setOverview] = useState(null)
  const [weekly, setWeekly] = useState([])
  const [cityData, setCityData] = useState(null)
  const [hourly, setHourly] = useState([])
  const [margins, setMargins] = useState(null)
  const [retention, setRetention] = useState(null)
  const [expSummary, setExpSummary] = useState(null)
  const [forecast, setForecast] = useState(null)
  const [dq, setDq] = useState(null)
  const [questions, setQuestions] = useState([])

  useEffect(() => {
    Promise.all([
      zipptoApi.margins(),
      zipptoApi.experimentSummary(),
      zipptoApi.forecast(),
      zipptoApi.dataQuality(),
      zipptoApi.questions(),
    ])
      .then(([m, e, f, d, q]) => {
        setMargins(m)
        setExpSummary(e)
        setForecast(f)
        setDq(d)
        setQuestions(q)
      })
      .catch((err) => setError(err.message || 'Failed to load analytics artifacts'))
  }, [])

  const loadFiltered = useCallback(() => {
    setLoading(true)
    setError(null)
    Promise.all([
      zipptoApi.overview(filters),
      zipptoApi.orders(filters),
      zipptoApi.cityPerformance(filters),
      zipptoApi.hourlyPerformance(filters),
      zipptoApi.customerRetention(filters),
    ])
      .then(([ov, ord, ct, hr, ret]) => {
        setOverview(ov)
        setWeekly(ord.weekly || [])
        setCityData(ct)
        setHourly(hr.hourly || [])
        setRetention(ret)
      })
      .catch((err) => setError(err.message || 'Could not reach Spring Boot API on port 8080.'))
      .finally(() => setLoading(false))
  }, [filters])

  useEffect(() => {
    loadFiltered()
  }, [loadFiltered])

  // Prevent contradictory filter states between hourBand and segment (Part 7.C)
  const updateFilter = (key, val) => {
    setFilters((prev) => {
      const next = { ...prev, [key]: val }
      if (key === 'hourBand') {
        if (val === '00-04 Night') next.segment = 'night'
        else if (val && val !== '00-04 Night') next.segment = 'day'
      }
      if (key === 'segment') {
        if (val === 'night' && next.hourBand && next.hourBand !== '00-04 Night') next.hourBand = ''
        if (val === 'day' && next.hourBand === '00-04 Night') next.hourBand = ''
      }
      if (key === 'week' && val !== '' && Number(val) < 9) {
        next.sinceLaunch = false
      }
      return next
    })
  }

  const activeChips = []
  if (filters.city) activeChips.push(`City: ${filters.city}`)
  if (filters.hourBand) activeChips.push(`Band: ${filters.hourBand}`)
  if (filters.week) activeChips.push(`Week: W${filters.week}`)
  if (filters.experimentGroup) activeChips.push(`Exp: ${filters.experimentGroup === 'free_delivery' ? 'Free Delivery' : 'Control'}`)
  if (filters.segment !== 'all') activeChips.push(`Segment: ${filters.segment === 'night' ? 'Night' : 'Day'}`)
  activeChips.push(filters.sinceLaunch ? 'Window: W9–W16 (Since Launch)' : 'Window: W1–W16 (All 16 Weeks)')

  const isFiltered =
    filters.city || filters.hourBand || filters.week || filters.experimentGroup || filters.segment !== 'all' || !filters.sinceLaunch

  const showFilterBar = !['ask-data', 'data-quality', 'forecast'].includes(page)

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex">
      <aside className="hidden w-64 shrink-0 border-r border-slate-200 bg-white lg:flex lg:flex-col">
        <div className="border-b border-slate-200 px-5 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-900 text-white">
              <Moon className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-bold leading-tight text-slate-900">Zippto Night Owl</div>
              <div className="text-[11px] text-slate-500">Executive BI Analytics</div>
            </div>
          </div>
        </div>
        <nav className="flex-1 space-y-1 p-3">
          {NAV.map((item) => {
            const Icon = item.icon
            const active = page === item.id
            return (
              <button
                key={item.id}
                onClick={() => setPage(item.id)}
                className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-xs font-medium transition ${
                  active ? 'bg-slate-900 text-white shadow-sm' : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                }`}
              >
                <Icon className="h-4 w-4" />
                <span>{item.label}</span>
              </button>
            )
          })}
        </nav>
        <div className="border-t border-slate-200 p-4 text-[11px] text-slate-500 space-y-2">
          <a
            href={CFO_MEMO_PDF_URL}
            target="_blank"
            rel="noopener noreferrer"
            download="Zippto_Night_Owl_CFO_Memo.pdf"
            className="flex w-full items-center justify-center gap-1.5 rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-xs font-medium text-slate-800 transition hover:bg-slate-100"
          >
            <FileDown className="h-3.5 w-3.5" />
            CFO Memo (1-Page PDF)
          </a>
          <div className="font-semibold text-slate-700 pt-1">Reporting Window</div>
          <div>Post-Launch: W9–W16 (56 nights)</div>
          <div>28 Sep – 22 Nov 2026 (IST)</div>
          {dq && <Badge color="green">{Number(dq.delivered_rows).toLocaleString('en-IN')} Clean Orders</Badge>}
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur px-4 py-3 md:px-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h1 className="text-base font-bold text-slate-900">
                {NAV.find((n) => n.id === page)?.label}
              </h1>
              <p className="text-[11px] text-slate-500">
                Are Zippto&apos;s midnight–4 AM IST orders profitable, and does free delivery create incremental value?
              </p>
            </div>
            <div className="flex gap-1.5 overflow-x-auto lg:hidden">
              {NAV.map((n) => (
                <button
                  key={n.id}
                  onClick={() => setPage(n.id)}
                  className={`whitespace-nowrap rounded-md px-2.5 py-1 text-[11px] font-medium ${
                    page === n.id ? 'bg-slate-900 text-white' : 'bg-slate-100 text-slate-600'
                  }`}
                >
                  {n.label}
                </button>
              ))}
            </div>
          </div>

          {showFilterBar && (
            <div className="mt-3 space-y-2 border-t border-slate-100 pt-2.5 text-xs">
              <div className="flex flex-wrap items-center gap-2">
                <span className="flex items-center gap-1 font-medium text-slate-500">
                  <Filter className="h-3.5 w-3.5" /> Filters:
                </span>
                <select value={filters.city} onChange={(e) => updateFilter('city', e.target.value)} className="rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs">
                  <option value="">All Cities</option>
                  <option value="Bengaluru">Bengaluru</option>
                  <option value="Mumbai">Mumbai</option>
                  <option value="Gurugram">Gurugram</option>
                  <option value="Hyderabad">Hyderabad</option>
                </select>
                <select value={filters.hourBand} onChange={(e) => updateFilter('hourBand', e.target.value)} className="rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs">
                  <option value="">All Hour Bands</option>
                  <option value="00-04 Night">00-04 Night</option>
                  <option value="06-12 Morning">06-12 Morning</option>
                  <option value="12-18 Afternoon">12-18 Afternoon</option>
                  <option value="18-22 Evening">18-22 Evening</option>
                  <option value="22-24 Late Evening">22-24 Late Evening</option>
                </select>
                <select value={filters.week} onChange={(e) => updateFilter('week', e.target.value)} className="rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs">
                  <option value="">All Weeks</option>
                  {Array.from({ length: 16 }, (_, i) => i + 1).map((w) => (
                    <option key={w} value={w}>Week {w}{w >= 9 ? ' (Post)' : ' (Pre)'}</option>
                  ))}
                </select>
                <select value={filters.experimentGroup} onChange={(e) => updateFilter('experimentGroup', e.target.value)} className="rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs">
                  <option value="">All Experiment Groups</option>
                  <option value="free_delivery">Free Delivery</option>
                  <option value="control">Control (₹25 Fee)</option>
                </select>
                <select value={filters.segment} onChange={(e) => updateFilter('segment', e.target.value)} className="rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs">
                  <option value="all">Night + Day</option>
                  <option value="night">Night Only (00–04)</option>
                  <option value="day">Day Only (04–24)</option>
                </select>
                <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-md border border-slate-300 bg-white px-2.5 py-1">
                  <input type="checkbox" checked={filters.sinceLaunch} onChange={(e) => updateFilter('sinceLaunch', e.target.checked)} />
                  <span>Since Launch Only</span>
                </label>
                {isFiltered && (
                  <button onClick={() => setFilters(DEFAULT_FILTERS)} className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-slate-100 px-2.5 py-1 font-medium text-slate-700 hover:bg-slate-200">
                    <RotateCcw className="h-3 w-3" /> Reset
                  </button>
                )}
              </div>
              <div className="flex flex-wrap items-center gap-1.5 text-[10px]">
                <span className="text-slate-400 uppercase font-semibold">Active Context:</span>
                {activeChips.map((ch) => <Badge key={ch} color="blue">{ch}</Badge>)}
              </div>
            </div>
          )}
        </header>

        <main className="flex-1 p-4 md:p-6">
          {error && (
            <div className="mb-4 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">{error}</div>
          )}

          {loading && !overview ? (
            <LoadingState />
          ) : (
            <>
              {page === 'overview' && overview && (
                <OverviewPage
                  overview={overview}
                  weekly={weekly}
                  cities={cityData?.cities || []}
                  filters={filters}
                  onDrillCity={(city) => updateFilter('city', filters.city === city ? '' : city)}
                />
              )}
              {page === 'orders' && <OrdersRevenuePage weekly={weekly} hourly={hourly} />}
              {page === 'unit-econ' && <UnitEconomicsPage margins={margins} hourly={hourly} />}
              {page === 'cities' && <CityPerformancePage cityData={cityData} />}
              {page === 'customers' && <CustomerBehaviourPage retention={retention} />}
              {page === 'experiment' && expSummary && <ExperimentPage expSummary={expSummary} />}
              {page === 'forecast' && forecast && <ForecastPage forecast={forecast} />}
              {page === 'ask-data' && <AskDataPage />}
              {page === 'data-quality' && <DataQualityPage dq={dq} questions={questions} />}
            </>
          )}

          <footer className="mt-8 border-t border-slate-200 pt-4 text-[11px] text-slate-500 flex flex-wrap justify-between gap-2">
            <span>Zippto Night Owl Analytics • Source: zippto_night_owl_v1.1 (340,249 raw → 316,981 delivered)</span>
            <span>All timestamps standardized to IST (Asia/Kolkata). Costs per cost_sheet.json &amp; cost_rider_by_hour.csv.</span>
          </footer>
        </main>
      </div>
    </div>
  )
}
