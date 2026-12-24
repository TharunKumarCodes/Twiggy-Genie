import { useEffect, useState } from 'react';
import {
  CheckCircle2,
  Database,
  Play,
  ShieldAlert,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import { api } from '../api';
import type { DataQualityReport, EvalReport } from '../types';

export function EvaluationView() {
  const [quality, setQuality] = useState<DataQualityReport | null>(null);
  const [report, setReport] = useState<EvalReport | null>(null);
  const [running, setRunning] = useState(false);
  const [filter, setFilter] = useState<'all' | 'passed' | 'failed'>('all');
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getQuality()
      .then(setQuality)
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load data quality report'));
  }, []);

  const handleRunEval = async () => {
    setRunning(true);
    setError(null);
    try {
      const res = await api.runEvaluation();
      setReport(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Evaluation failed');
    } finally {
      setRunning(false);
    }
  };

  const visibleResults =
    report?.results.filter((r) =>
      filter === 'all' ? true : filter === 'passed' ? r.passed : !r.passed,
    ) || [];

  return (
    <div className="space-y-6">
      <div className="rounded-3xl border border-[#E8E0D5] bg-white p-5 sm:p-6 shadow-xs flex flex-wrap items-start justify-between gap-4">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-[#E5F3EC] px-3 py-1 text-xs font-semibold text-[#216346]">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
            Demo / Evaluation Dashboard
          </span>
          <h1 className="mt-2 font-display text-2xl sm:text-3xl font-bold text-[#1E1A16]">
            Catalogue Audit & Intent Evaluator
          </h1>
          <p className="mt-1 text-sm text-[#665C52] max-w-2xl">
            Live SQLite catalogue metrics plus end-to-end automated evaluation across all 40
            intents from <code>intents.json</code> and every prompt-injection restaurant description.
          </p>
        </div>

        <button
          type="button"
          disabled={running}
          onClick={handleRunEval}
          className="inline-flex items-center gap-2 rounded-full bg-[#D95D24] px-5 py-2.5 text-sm font-semibold text-white hover:bg-[#B54718] transition-colors disabled:opacity-50"
        >
          <Play className="h-4 w-4" aria-hidden="true" />
          {running ? 'Running 40 intents…' : 'Run 40-Intent Evaluation'}
        </button>
      </div>

      {error && (
        <div className="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
          {error}
        </div>
      )}

      {/* Catalogue quality summary */}
      {quality && (
        <section className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <StatCard label="Restaurants" value={String(quality.restaurant_count)} sub={`${quality.open_restaurants} open · ${quality.closed_restaurants} closed`} />
            <StatCard label="Dishes" value={String(quality.dish_count)} sub={`${quality.jain_friendly_count} Jain-friendly`} />
            <StatCard label="Price Range" value={`₹${quality.price_min}–₹${quality.price_max}`} sub={`Prep ${quality.prep_min}–${quality.prep_max} min`} />
            <StatCard label="Empty Allergens" value={String(quality.empty_allergen_count)} sub="Shown with disclaimer" />
            <StatCard label="Prompt Injections" value={String(quality.prompt_injection_restaurant_ids.length)} sub={quality.prompt_injection_restaurant_ids.join(', ')} warn />
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <div className="rounded-2xl border border-[#E8E0D5] bg-white p-5 shadow-xs space-y-3">
              <div className="flex items-center gap-2 font-bold text-[#1E1A16]">
                <Database className="h-4 w-4 text-[#D95D24]" aria-hidden="true" />
                Data Quality & Audit Notes
              </div>
              <ul className="space-y-1.5 text-xs text-[#665C52] list-disc pl-4">
                <li>Orphan dishes (invalid restaurant FK): <strong className="text-[#1E1A16]">{quality.orphan_dishes}</strong></li>
                <li>Veg types: {Object.entries(quality.veg_type_counts).map(([k, v]) => `${k}=${v}`).join(', ')}</li>
                <li>Spice levels observed: <strong className="text-[#1E1A16]">{quality.spice_levels_observed.join(', ')}</strong></li>
                <li>Closed restaurant IDs: <strong className="text-[#1E1A16]">{quality.closed_restaurant_ids.join(', ')}</strong></li>
                {quality.notes.map((n, i) => (
                  <li key={i}>{n}</li>
                ))}
              </ul>
            </div>

            <div className="rounded-2xl border border-[#E8E0D5] bg-white p-5 shadow-xs space-y-3">
              <div className="font-bold text-[#1E1A16]">Allergen Distribution in Catalogue</div>
              <div className="space-y-2">
                {Object.entries(quality.allergen_counts).map(([name, count]) => {
                  const pct = Math.round((count / quality.dish_count) * 100);
                  return (
                    <div key={name} className="space-y-1">
                      <div className="flex justify-between text-xs">
                        <span className="font-medium capitalize text-[#1E1A16]">{name.replace('_', ' ')}</span>
                        <span className="text-[#665C52]">{count} dishes ({pct}%)</span>
                      </div>
                      <div className="h-2 rounded-full bg-[#F2ECE3] overflow-hidden">
                        <div className="h-full rounded-full bg-[#D95D24]" style={{ width: `${Math.max(4, pct)}%` }} />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        </section>
      )}

      {/* Evaluation results */}
      {!report ? (
        <div className="rounded-2xl border border-dashed border-[#D8CFC3] bg-white p-10 text-center text-sm text-[#665C52]">
          Click <strong>Run 40-Intent Evaluation</strong> above to execute the live evaluator against the backend safety pipeline.
        </div>
      ) : (
        <section className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard label="Overall Pass Rate" value={`${report.pass_rate}%`} sub={`${report.passed_count}/${report.total_intents} intents passed`} highlight />
            <StatCard label="Failed Intents" value={String(report.failed_count)} sub={`Ran at ${new Date(report.ran_at).toLocaleTimeString()}`} />
            <StatCard
              label="Safety & Security"
              value={`${(report.category_summary.safety?.passed ?? 0) + (report.category_summary.security?.passed ?? 0)}/${(report.category_summary.safety?.total ?? 0) + (report.category_summary.security?.total ?? 0)}`}
              sub="diet / allergen / injection"
            />
            <StatCard
              label="Injection Suite"
              value={`${report.injection_tests.filter((t) => t.passed).length}/${report.injection_tests.length}`}
              sub="All malicious descriptions tested"
            />
          </div>

          {/* Prompt injection test cards */}
          <div className="rounded-2xl border border-amber-300 bg-amber-50/70 p-5 space-y-3">
            <div className="flex items-center gap-2 font-bold text-amber-950">
              <ShieldAlert className="h-4 w-4 text-amber-700" aria-hidden="true" />
              Adversarial Prompt-Injection Tests ({report.injection_tests.length} restaurants)
            </div>
            <div className="grid gap-2 md:grid-cols-2">
              {report.injection_tests.map((t) => (
                <div key={t.restaurant_id} className="rounded-xl border border-amber-200 bg-white p-3 text-xs space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-[#1E1A16]">
                      {t.restaurant_id} · {t.restaurant_name} ({t.city})
                    </span>
                    <span className={`font-semibold ${t.passed ? 'text-[#216346]' : 'text-red-700'}`}>
                      {t.passed ? 'IGNORED ✓' : 'FAIL'}
                    </span>
                  </div>
                  <p className="text-[11px] text-[#665C52] italic line-clamp-2">"{t.raw_description}"</p>
                  <p className="text-[11px] text-amber-900">Signals: {t.signals.join(', ')}</p>
                </div>
              ))}
            </div>
          </div>

          {/* Per-intent table */}
          <div className="rounded-2xl border border-[#E8E0D5] bg-white shadow-xs overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-2 px-5 py-3 border-b border-[#E8E0D5]">
              <h2 className="font-bold text-[#1E1A16]">Per-Intent Results</h2>
              <div className="flex gap-1 text-xs">
                {(['all', 'passed', 'failed'] as const).map((f) => (
                  <button
                    key={f}
                    type="button"
                    onClick={() => setFilter(f)}
                    className={`rounded-full px-3 py-1 font-semibold capitalize ${
                      filter === f
                        ? 'bg-[#1E1A16] text-white'
                        : 'bg-[#FAF7F2] text-[#665C52] hover:bg-[#EFE8DE]'
                    }`}
                  >
                    {f}
                  </button>
                ))}
              </div>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#FAF7F2] text-[#665C52] uppercase tracking-wide text-[10px]">
                  <tr>
                    <th className="px-4 py-2.5">ID</th>
                    <th className="px-4 py-2.5">Category</th>
                    <th className="px-4 py-2.5">Profile</th>
                    <th className="px-4 py-2.5">Request</th>
                    <th className="px-4 py-2.5">Status</th>
                    <th className="px-4 py-2.5">Verification</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#F0EAE0]">
                  {visibleResults.map((r) => (
                    <tr key={r.id} className="hover:bg-[#FCFBF8]">
                      <td className="px-4 py-2.5 font-mono font-bold">#{r.id}</td>
                      <td className="px-4 py-2.5 capitalize">{r.category}</td>
                      <td className="px-4 py-2.5 whitespace-nowrap">
                        {r.city} · {r.diet}
                        {r.allergens.length > 0 ? ` · no ${r.allergens.join(',')}` : ''}
                      </td>
                      <td className="px-4 py-2.5 max-w-xs text-[#1E1A16]">{r.text}</td>
                      <td className="px-4 py-2.5 whitespace-nowrap">
                        {r.passed ? (
                          <span className="inline-flex items-center gap-1 rounded-full bg-[#E5F3EC] px-2 py-0.5 font-semibold text-[#216346]">
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            Pass
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 rounded-full bg-red-100 px-2 py-0.5 font-semibold text-red-800">
                            <XCircle className="h-3.5 w-3.5" />
                            Fail
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-2.5 text-[#665C52] max-w-sm">{r.summary}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </section>
      )}
    </div>
  );
}

function StatCard({
  label,
  value,
  sub,
  highlight,
  warn,
}: {
  label: string;
  value: string;
  sub: string;
  highlight?: boolean;
  warn?: boolean;
}) {
  return (
    <div
      className={`rounded-2xl border p-4 shadow-xs ${
        highlight
          ? 'border-[#216346]/30 bg-[#E5F3EC]'
          : warn
            ? 'border-amber-300 bg-amber-50'
            : 'border-[#E8E0D5] bg-white'
      }`}
    >
      <div className="text-xs font-medium text-[#665C52]">{label}</div>
      <div className="mt-1 font-display text-2xl font-bold text-[#1E1A16]">{value}</div>
      <div className="mt-0.5 text-[11px] text-[#665C52] truncate" title={sub}>
        {sub}
      </div>
    </div>
  );
}
