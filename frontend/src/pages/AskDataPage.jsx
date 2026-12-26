import React, { useState } from 'react'
import { Send, ShieldCheck, Sparkles, Database } from 'lucide-react'
import { zipptoApi } from '../api/client'
import { Card, Badge } from '../components/UiParts'

const STARTERS = [
  'Are night orders profitable?',
  'Which city has the lowest night contribution margin?',
  'Why is Hyderabad losing money?',
  'What is the impact of free delivery?',
  'Has the experiment effect declined?',
  'Which hour has the highest rider cost?',
  'Should Zippto expand midnight delivery?',
  'Is night on-time delivery really better than day?',
]

export default function AskDataPage() {
  const [question, setQuestion] = useState('')
  const [loading, setLoading] = useState(false)
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      answer:
        'Ask any business question about Zippto Night Owl. Every answer runs a live read-only SQL query against the cleaned database, shows supporting metric cards, discloses caveats, and refuses to fabricate missing data or run unsafe SQL.',
      mode: 'verified-sql-grounded',
      supportingMetrics: [],
      supportingData: [],
      caveats: [],
    },
  ])

  async function submitQuestion(qText) {
    const q = (qText ?? question).trim()
    if (!q || loading) return
    setQuestion('')
    setMessages((prev) => [...prev, { role: 'user', text: q }])
    setLoading(true)
    try {
      const resp = await zipptoApi.askData(q)
      setMessages((prev) => [...prev, { role: 'assistant', ...resp }])
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          answer: 'Could not reach the backend API. Ensure the Spring Boot server is running on port 8080.',
          mode: 'error',
          supportingMetrics: [],
          supportingData: [],
          caveats: [],
        },
      ])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-5">
      <Card
        title="Ask the Data — Grounded Conversational Analytics"
        subtitle="Controlled read-only SQL templates + optional server-side Gemini synthesis. Zero SQL injection surface."
        right={
          <div className="flex items-center gap-1.5 text-xs text-emerald-700">
            <ShieldCheck className="h-4 w-4" />
            <span>Read-only SQL Verified</span>
          </div>
        }
      >
        <div className="mb-4 flex flex-wrap gap-2">
          {STARTERS.map((s) => (
            <button
              key={s}
              onClick={() => submitQuestion(s)}
              className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs text-slate-700 transition hover:border-blue-300 hover:bg-blue-50 hover:text-blue-800"
            >
              {s}
            </button>
          ))}
        </div>

        <div className="max-h-[500px] space-y-4 overflow-y-auto rounded-lg border border-slate-200 bg-slate-50 p-4">
          {messages.map((m, idx) =>
            m.role === 'user' ? (
              <div key={idx} className="flex justify-end">
                <div className="max-w-xl rounded-xl bg-slate-900 px-4 py-2.5 text-sm text-white shadow-sm">
                  {m.text}
                </div>
              </div>
            ) : (
              <div key={idx} className="flex justify-start">
                <div className="max-w-3xl space-y-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                  <div className="flex items-center gap-2">
                    <Sparkles className="h-3.5 w-3.5 text-blue-700" />
                    <span className="text-xs font-semibold text-slate-900">Zippto Analyst</span>
                    {m.mode && <Badge color={m.mode === 'guardrail' ? 'amber' : 'blue'}>{m.mode}</Badge>}
                  </div>
                  <p className="text-sm leading-relaxed text-slate-800">{m.answer}</p>

                  {m.supportingMetrics && m.supportingMetrics.length > 0 && (
                    <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
                      {m.supportingMetrics.map((sm, si) => (
                        <div key={si} className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2">
                          <div className="text-[10px] font-medium uppercase text-slate-500">{sm.label}</div>
                          <div className="mt-0.5 text-xs font-bold tabular-nums text-slate-900">{sm.value}</div>
                        </div>
                      ))}
                    </div>
                  )}

                  {m.supportingData && m.supportingData.length > 0 && (
                    <div className="overflow-x-auto rounded-lg border border-slate-200">
                      <table className="w-full text-[11px] tabular-nums">
                        <thead className="bg-slate-50 text-left uppercase text-slate-500">
                          <tr>{Object.keys(m.supportingData[0]).map((col) => <th key={col} className="px-2.5 py-1.5">{col}</th>)}</tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                          {m.supportingData.slice(0, 10).map((row, ri) => (
                            <tr key={ri}>{Object.values(row).map((val, ci) => <td key={ci} className="px-2.5 py-1.5 text-slate-700">{String(val)}</td>)}</tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}

                  {m.sqlUsed && (
                    <details className="text-[11px] text-slate-600">
                      <summary className="flex cursor-pointer items-center gap-1 font-medium text-blue-700 hover:underline">
                        <Database className="h-3 w-3" /> View verified SQL query
                      </summary>
                      <pre className="mt-1.5 overflow-x-auto rounded bg-slate-900 p-2.5 text-[11px] text-slate-100">{m.sqlUsed}</pre>
                    </details>
                  )}

                  {m.caveats && m.caveats.length > 0 && (
                    <div className="text-[11px] text-slate-500 space-y-0.5">
                      {m.caveats.map((c, ci) => <div key={ci}>• {c}</div>)}
                    </div>
                  )}
                </div>
              </div>
            )
          )}
          {loading && <div className="text-xs text-slate-500">Executing verified read-only SQL query...</div>}
        </div>

        <form onSubmit={(e) => { e.preventDefault(); submitQuestion() }} className="mt-3 flex gap-2">
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask a question about margins, cities, experiment novelty, rider cost, or data quality..."
            className="flex-1 rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm outline-none focus:border-blue-600 focus:ring-2 focus:ring-blue-100"
          />
          <button
            type="submit"
            disabled={loading || !question.trim()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-medium text-white transition hover:bg-slate-800 disabled:opacity-50"
          >
            <Send className="h-4 w-4" /> Ask
          </button>
        </form>
      </Card>
    </div>
  )
}
