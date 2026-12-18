import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Activity,
  AlertTriangle,
  ArrowUpRight,
  Bell,
  Clock3,
  CloudLightning,
  MapPin,
  Radio,
  RefreshCw,
  ShieldCheck,
  Zap,
} from 'lucide-react'

const API_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'
const LOCALITY_ID = 'kadiri-central'

const cellStyles = {
  normal: 'bg-emerald-500/15 border-emerald-500/30',
  warning: 'bg-amber-500/25 border-amber-400/60',
  danger: 'bg-red-500/30 border-red-400/70',
}

function StatCard({ icon: Icon, label, value, detail, color }) {
  return (
    <div className="panel p-5">
      <div className="flex items-center justify-between">
        <p className="text-sm text-slate-400">{label}</p>
        <Icon size={19} className={color} />
      </div>
      <h2 className="mt-4 text-3xl font-semibold text-white">{value}</h2>
      <p className="mt-2 text-xs text-slate-500">{detail}</p>
    </div>
  )
}

function formatTime(timestamp) {
  if (!timestamp) return 'Time unavailable'

  return new Date(timestamp).toLocaleString('en-IN', {
    day: '2-digit',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function App() {
  const [gridSummary, setGridSummary] = useState([])
  const [reports, setReports] = useState([])
  const [selectedCell, setSelectedCell] = useState('A3')
  const [selectedIssueType, setSelectedIssueType] = useState('power_outage')
  const [description, setDescription] = useState('')
  const [reporting, setReporting] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState(null)
  const [dataLoadedAt, setDataLoadedAt] = useState(null)

  const cells = useMemo(() => {
    const summaryByCell = Object.fromEntries(
      gridSummary.map(item => [item.grid_cell, item.status])
    )

    return Array.from({ length: 30 }, (_, index) => {
      const cellName =
        String.fromCharCode(65 + Math.floor(index / 5)) +
        (index % 5 + 1)

      return summaryByCell[cellName] || 'normal'
    })
  }, [gridSummary])

  const affectedCount = useMemo(
    () => gridSummary.filter(cell => cell.report_count > 0).length,
    [gridSummary]
  )

  const loadReports = useCallback(async () => {
    try {
      const [reportsResponse, summaryResponse] = await Promise.all([
        fetch(
          `${API_URL}/reports?locality_id=${encodeURIComponent(LOCALITY_ID)}`
        ),
        fetch(
          `${API_URL}/reports/summary?locality_id=${encodeURIComponent(LOCALITY_ID)}`
        ),
      ])

      if (!reportsResponse.ok || !summaryResponse.ok) {
        throw new Error('Unable to load dashboard data.')
      }

      const reportsData = await reportsResponse.json()
      const summaryData = await summaryResponse.json()

      setReports(reportsData.reports || [])
      setGridSummary(summaryData.grid_cells || [])
      setDataLoadedAt(Date.now())
    } catch (err) {
      setError(err.message || 'Unable to connect to the backend.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadReports()
  }, [loadReports])

  async function reportOutage() {
    if (reporting) return

    setReporting(true)
    setError('')
    setNotice(null)

    try {
      const response = await fetch(`${API_URL}/reports`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          locality_id: LOCALITY_ID,
          grid_cell: selectedCell,
          issue_type: selectedIssueType,
          description: description.trim() || null,
        }),
      })

      const data = await response.json()

      if (!response.ok) {
        if (response.status === 409) {
          setNotice({
            type: 'warning',
            message: data.detail || 'This grid cell was recently reported.',
          })
          return
        }

        throw new Error(data.detail || 'Unable to submit outage report.')
      }

      setNotice({
        type: 'success',
        message: 'Outage report saved successfully!',
      })

      setDescription('')

      await loadReports()
    } catch (err) {
      setError(err.message || 'Unable to submit report.')
    } finally {
      setReporting(false)
    }
  }

  function resetDemo() {
    loadReports()
  }

  const selectedCellSummary =
    gridSummary.find(cell => cell.grid_cell === selectedCell) ?? null
  const selectedRiskScore = selectedCellSummary?.risk_score ?? 0
  const selectedRiskLevel = selectedCellSummary?.risk_level ?? 'low'
  const selectedRiskConfidence =
    selectedCellSummary?.confidence ?? 'low'
  const localityMetrics = gridSummary.reduce(
    (metrics, cell) => {
      metrics.totalReports += cell.report_count ?? 0

      metrics.outageReports +=
        cell.issue_type_counts?.power_outage ?? 0

      metrics.voltageReports +=
        cell.issue_type_counts?.voltage_fluctuation ?? 0

      metrics.highRiskCells +=
        ['high', 'critical'].includes(cell.risk_level) ? 1 : 0

      metrics.totalRiskScore += cell.risk_score ?? 0

      return metrics
    },
    {
      totalReports: 0,
      outageReports: 0,
      voltageReports: 0,
      highRiskCells: 0,
      totalRiskScore: 0,
    }
  )

  const localityRiskIndex =
    gridSummary.length > 0
      ? Math.round(
          localityMetrics.totalRiskScore / gridSummary.length
        )
      : 0
  const riskDistribution = gridSummary.reduce(
    (distribution, cell) => {
      const level = cell.risk_level ?? 'low'
      distribution[level] = (distribution[level] ?? 0) + 1
      return distribution
    },
    {
      low: 0,
      moderate: 0,
      high: 0,
      critical: 0,
    }
  )
  const latestReportTimestamp = gridSummary
    .map(cell => cell.latest_report_at)
    .filter(Boolean)
    .sort(
      (a, b) => new Date(b).getTime() - new Date(a).getTime()
    )[0] ?? null

  const latestReportAgeMinutes =
    latestReportTimestamp && dataLoadedAt !== null
      ? Math.max(
          0,
          Math.floor(
            (dataLoadedAt -
              new Date(latestReportTimestamp).getTime()) / 60000
          )
        )
      : null

  const reportFreshness =
    latestReportAgeMinutes === null
      ? 'No recent reports'
      : latestReportAgeMinutes <= 15
        ? 'Recent'
        : latestReportAgeMinutes <= 60
          ? 'Aging'
          : 'Stale'
  const riskColor = {
    critical: '#EF4444',
    high: '#F97316',
    moderate: '#EAB308',
    low: '#22C55E',
  }[selectedRiskLevel]
  const riskColorClass = {
    critical: 'text-red-400',
    high: 'text-orange-400',
    moderate: 'text-yellow-400',
    low: 'text-green-400',
  }[selectedRiskLevel]

  return (
    <div className="min-h-screen bg-[#080d12] text-slate-200">
      <header className="border-b border-slate-800 bg-[#0b1219]">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-5 py-4">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-emerald-500/15 p-2">
              <Zap className="text-emerald-400" size={25} />
            </div>
            <div>
              <h1 className="text-xl font-bold tracking-tight text-white">
                Bijli<span className="text-emerald-400">Radar</span>
              </h1>
              <p className="text-xs text-slate-500">
                Hyperlocal Power Intelligence
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <div className="hidden items-center gap-2 rounded-full border border-emerald-500/20 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-400 sm:flex">
              <span className="live-pulse h-2 w-2 rounded-full bg-emerald-400" />
              DEMO MONITORING
            </div>
            <button className="rounded-lg border border-slate-700 p-2 hover:bg-slate-800">
              <Bell size={19} />
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl space-y-7 px-5 py-8">
        <section className="flex flex-col justify-between gap-4 md:flex-row md:items-end">
          <div>
            <div className="mb-3 flex items-center gap-2 text-xs text-emerald-400">
              <MapPin size={14} />
              LOCALITY MONITORING
            </div>
            <h2 className="text-3xl font-bold text-white">
              Power Grid Overview
            </h2>
            <p className="mt-2 text-sm text-slate-400">
              Monitor outage activity and short-term power risk.
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              onClick={resetDemo}
              className="flex items-center gap-2 rounded-lg border border-slate-700 px-4 py-2 text-sm hover:bg-slate-800"
            >
              <RefreshCw size={15} />
              Refresh data
            </button>
            <select
              value={selectedIssueType}
              onChange={event => setSelectedIssueType(event.target.value)}
              disabled={reporting}
              className="rounded-lg border border-slate-700 bg-[#0b1219] px-3 py-2 text-sm text-slate-200"
              aria-label="Select report type"
            >
              <option value="power_outage">Power outage</option>
              <option value="voltage_fluctuation">Voltage fluctuation</option>
            </select>
            <button
              onClick={reportOutage}
              disabled={reporting}
              className="flex items-center gap-2 rounded-lg bg-emerald-500 px-4 py-2 text-sm font-semibold text-black hover:bg-emerald-400 disabled:opacity-50"
            >
              <Zap size={16} />
              {reporting ? 'Submitting...' : 'Report outage'}
            </button>
          </div>
        </section>

        <div className="rounded-xl border border-slate-800 bg-[#0b1219] p-4">
          <label
            htmlFor="report-description"
            className="mb-2 block text-sm font-medium text-slate-200"
          >
            Report details
            <span className="ml-2 text-xs font-normal text-slate-500">
              Optional
            </span>
          </label>

          <textarea
            id="report-description"
            value={description}
            onChange={event => setDescription(event.target.value)}
            maxLength={300}
            rows={2}
            placeholder="Describe the power issue in your area..."
            className="w-full resize-none rounded-lg border border-slate-700 bg-[#080d12] p-3 text-sm text-slate-200 outline-none placeholder:text-slate-500 focus:border-emerald-500"
          />

          <p className="mt-1 text-right text-xs text-slate-500">
            {description.length}/300 characters
          </p>
        </div>

        {error && (
          <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-300">
            {error}
          </div>
        )}

        {notice && (
          <div
            className={`rounded-lg border p-3 text-sm ${
              notice.type === 'warning'
                ? 'border-amber-500/30 bg-amber-500/10 text-amber-300'
                : 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
            }`}
          >
            {notice.message}
          </div>
        )}

        <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard
            icon={Activity}
            label="Active reports"
            value={reports.length}
            detail="Reports retrieved from AWS DynamoDB"
            color="text-emerald-400"
          />
          <StatCard
            icon={AlertTriangle}
            label="Affected grid cells"
            value={affectedCount}
            detail="Cells with recent community reports"
            color="text-red-400"
          />
          <StatCard
            icon={ShieldCheck}
            label="Grid status"
            value={loading ? 'Loading' : 'Monitoring'}
            detail="Demo data — not live DISCOM data"
            color="text-emerald-400"
          />
          <StatCard
            icon={Clock3}
            label="Reporting window"
            value="2 hours"
            detail="Rolling window of community reports"
            color="text-amber-400"
          />
        </section>

        <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard
            icon={Activity}
            label="Locality Risk Index"
            value={`${localityRiskIndex}/100`}
            detail="Average risk across affected cells"
            color="text-amber-400"
          />

          <StatCard
            icon={AlertTriangle}
            label="High-risk cells"
            value={localityMetrics.highRiskCells}
            detail="Cells classified high or critical"
            color="text-red-400"
          />

          <StatCard
            icon={Zap}
            label="Power outages"
            value={localityMetrics.outageReports}
            detail="Community outage reports"
            color="text-red-400"
          />

          <StatCard
            icon={Activity}
            label="Voltage issues"
            value={localityMetrics.voltageReports}
            detail="Community fluctuation reports"
            color="text-yellow-400"
          />
          <StatCard
            icon={Clock3}
            label="Report Freshness"
            value={reportFreshness}
            detail={
              latestReportAgeMinutes === null
                ? 'No reports in the last 2 hours'
                : `Latest report ${latestReportAgeMinutes} min ago`
            }
            color={
              reportFreshness === 'Recent'
                ? 'text-emerald-400'
                : reportFreshness === 'Aging'
                  ? 'text-yellow-400'
                  : 'text-red-400'
            }
          />
        </section>

        <section className="panel p-5">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="font-semibold text-white">
                Grid Risk Distribution
              </h3>
              <p className="mt-1 text-xs text-slate-400">
                Risk classification across affected grid cells
              </p>
            </div>
            <Activity className="text-emerald-400" size={20} />
          </div>

          <div className="mt-5 space-y-4">
            {[
              {
                label: 'Low',
                count: riskDistribution.low,
                color: 'bg-emerald-400',
                textColor: 'text-emerald-400',
              },
              {
                label: 'Moderate',
                count: riskDistribution.moderate,
                color: 'bg-yellow-400',
                textColor: 'text-yellow-400',
              },
              {
                label: 'High',
                count: riskDistribution.high,
                color: 'bg-orange-400',
                textColor: 'text-orange-400',
              },
              {
                label: 'Critical',
                count: riskDistribution.critical,
                color: 'bg-red-500',
                textColor: 'text-red-400',
              },
            ].map(item => {
              const percentage =
                gridSummary.length > 0
                  ? (item.count / gridSummary.length) * 100
                  : 0

              return (
                <div key={item.label}>
                  <div className="mb-2 flex items-center justify-between">
                    <span
                      className={`text-sm font-medium ${item.textColor}`}
                    >
                      {item.label}
                    </span>
                    <span className="text-sm text-slate-300">
                      {item.count} {item.count === 1 ? 'cell' : 'cells'}
                    </span>
                  </div>

                  <div className="h-2 overflow-hidden rounded-full bg-slate-800">
                    <div
                      className={`h-full rounded-full ${item.color}`}
                      style={{ width: `${percentage}%` }}
                    />
                  </div>
                </div>
              )
            })}
          </div>

          <p className="mt-4 text-xs text-slate-500">
            Based on cells with accepted reports in the last two hours.
          </p>
        </section>

        <section className="grid gap-5 lg:grid-cols-3">
          <div className="panel p-5 lg:col-span-2">
            <div className="mb-5 flex items-center justify-between">
              <div>
                <h3 className="font-semibold text-white">Locality Grid Map</h3>
                <p className="mt-1 text-xs text-slate-500">
                  Illustrative neighbourhood grid
                </p>
                <p className="mt-1 text-xs text-emerald-400">
                  Selected area: {selectedCell}
                </p>
              </div>
              <div className="flex items-center gap-1 text-xs text-emerald-400">
                <Radio size={15} />
                DEMO
              </div>
            </div>

            <div className="relative overflow-hidden rounded-xl border border-slate-800 bg-[#0a1219] p-4">
              <div className="pointer-events-none absolute inset-0 flex items-center justify-center overflow-hidden opacity-20">
                <div className="radar-sweep absolute h-[360px] w-[360px] rounded-full border border-emerald-400/40">
                  <div className="absolute left-1/2 top-0 h-1/2 w-1/2 origin-bottom-left bg-gradient-to-r from-emerald-400/30 to-transparent" />
                </div>
                <div className="absolute h-40 w-40 rounded-full border border-emerald-400/30" />
                <div className="absolute h-64 w-64 rounded-full border border-emerald-400/20" />
              </div>

              <div className="relative grid grid-cols-5 gap-2 sm:grid-cols-6">
                {cells.map((status, index) => {
                  const cellName =
                    `${String.fromCharCode(65 + Math.floor(index / 5))}${index % 5 + 1}`

                  const reportCount =
                    gridSummary.find(item => item.grid_cell === cellName)?.report_count || 0

                  return (
                    <button
                      type="button"
                      key={cellName}
                      data-testid={`grid-cell-${cellName}`}
                      onClick={() => setSelectedCell(cellName)}
                      title={`Select ${cellName} — ${reportCount} recent reports`}
                      aria-pressed={selectedCell === cellName}
                      className={`grid-cell flex aspect-square flex-col items-center justify-center rounded-lg border transition-all ${
                        cellStyles[status]
                      } ${
                        selectedCell === cellName
                          ? 'ring-2 ring-emerald-400 ring-offset-2 ring-offset-[#0a1219]'
                          : 'hover:border-emerald-400'
                      }`}
                    >
                      <span className="text-xs font-semibold text-slate-200">
                        {cellName}
                      </span>
                      <span className="mt-1 text-[10px] text-slate-400">
                        {reportCount} {reportCount === 1 ? 'report' : 'reports'}
                      </span>
                    </button>
                  )
                })}
              </div>

              <div className="relative mt-5 flex flex-wrap gap-4 text-xs text-slate-400">
                <span className="flex items-center gap-2">
                  <span className="h-2.5 w-2.5 rounded-sm bg-emerald-500" />
                  Normal
                </span>
                <span className="flex items-center gap-2">
                  <span className="h-2.5 w-2.5 rounded-sm bg-amber-400" />
                  Warning
                </span>
                <span className="flex items-center gap-2">
                  <span className="h-2.5 w-2.5 rounded-sm bg-red-400" />
                  Outage reports
                </span>
              </div>
            </div>

          </div>

          <div className="panel p-5" data-testid="power-risk-panel">
            <div className="flex items-center justify-between">
              <h3 className="font-semibold text-white">
                {selectedCell} — Power Risk
              </h3>
              <CloudLightning className="text-amber-400" size={20} />
            </div>

            <div className="my-7 text-center">
              <div className="relative mx-auto flex h-40 w-40 items-center justify-center rounded-full border-[10px] border-slate-800">
                <div
                  className="absolute inset-[-10px] rounded-full border-[10px] border-b-transparent border-l-transparent"
                  style={{
                    transform: `rotate(${selectedRiskScore * 3.6}deg)`,
                    borderTopColor: riskColor,
                    borderRightColor: riskColor,
                  }}
                />

                <div>
                  <p className="text-4xl font-bold text-white" data-testid="risk-score">
                    {selectedRiskScore}
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    Risk score / 100
                  </p>
                </div>
              </div>

              <p
                className={`mt-5 font-semibold capitalize ${riskColorClass}`}
                data-testid="risk-level"
              >
                {selectedRiskLevel} risk
              </p>

              <p className="mt-2 text-xs text-slate-400">
                {selectedCell}
              </p>

              <p className="mt-1 text-xs text-slate-400" data-testid="risk-confidence">
                Evidence confidence: {selectedRiskConfidence}
              </p>

              <p className="mt-2 text-xs text-slate-400">
                Reports: {selectedCellSummary?.report_count ?? 0}
              </p>

              <p className="mt-1 text-xs text-slate-400">
                Outages: {selectedCellSummary?.issue_type_counts?.power_outage ?? 0}
                {' · '}
                Voltage issues: {selectedCellSummary?.issue_type_counts?.voltage_fluctuation ?? 0}
              </p>

              <p className="mt-2 text-xs leading-5 text-slate-400">
                Risk score is a heuristic indicator calculated from
                report volume, issue severity, and report freshness
                within the rolling 2-hour window. It is not a probability
                or a validated power-outage prediction.
              </p>
            </div>

            <div className="rounded-lg bg-amber-500/10 p-3 text-sm text-amber-300">
              Monitor nearby reports and prepare for possible interruptions.
            </div>
          </div>
        </section>

        <section className="panel p-5">
          <div className="mb-5 flex items-center justify-between">
            <div>
              <h3 className="font-semibold text-white">Recent Activity</h3>
              <p className="mt-1 text-xs text-slate-500">
                Latest community reports from AWS DynamoDB
              </p>
            </div>
            <ArrowUpRight size={18} className="text-slate-500" />
          </div>

          <div className="space-y-3">
            {loading ? (
              <p className="text-sm text-slate-400">Loading reports...</p>
            ) : reports.length === 0 ? (
              <p className="text-sm text-slate-400">No reports found for this locality.</p>
            ) : (
              reports.map(report => (
                <div
                  key={report.report_id}
                  className="flex items-center justify-between gap-3 rounded-lg border border-slate-800 bg-[#0b1219] p-3"
                >
                  <div className="flex items-center gap-3">
                    <div className="rounded-lg bg-red-500/10 p-2">
                      {report.issue_type === 'power_outage' ? (
                        <AlertTriangle size={17} className="text-red-400" />
                      ) : (
                        <Zap size={17} className="text-amber-400" />
                      )}
                    </div>
                    <div>
                      <p className="text-sm font-medium text-white">
                        Grid cell {report.grid_cell}
                      </p>
                      <p className="mt-1 text-xs text-slate-500">
                        {report.issue_type === 'power_outage'
                          ? 'Power outage'
                          : 'Voltage fluctuation'}
                      </p>
                      {report.description && (
                        <p className="mt-2 text-xs text-slate-400">
                          {report.description}
                        </p>
                      )}
                    </div>
                  </div>
                  <span className="whitespace-nowrap text-xs text-slate-500">
                    {formatTime(report.reported_at)}
                  </span>
                </div>
              ))
            )}
          </div>
        </section>

        <footer className="flex flex-col justify-between gap-2 border-t border-slate-800 py-5 text-xs text-slate-500 sm:flex-row">
          <p>BijliRadar · Hyperlocal Power-Cut Intelligence</p>
          <p>Prototype · Simulated grid data · Not an emergency warning service</p>
        </footer>
      </main>
    </div>
  )
}

export default App
