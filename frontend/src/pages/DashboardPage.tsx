import React, { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import {
  BookOpen,
  Building2,
  Calendar,
  Clock,
  Cpu,
  GraduationCap,
  Trash2,
  Upload,
  Users,
} from 'lucide-react'
import { apiFetch } from '../api/client'
import type { NavKey } from '../components/Sidebar'
import { useNotifications } from '../contexts/NotificationContext'
import { CATEGORY_COLOR_HEX, formatCategory } from '../utils/category'

interface DashboardSummary {
  teachers_count: number
  courses_count: number
  rooms_count: number
  groups_count: number
  groups_by_year?: Record<string, number>
  study_plans_count: number
  available_terms: { semester: string; academic_year: string }[]
}

interface ReportData {
  run: {
    id: number
    semester: string
    academic_year: string
    status: string
    solve_time_sec: number
  }
  summary_kpis: {
    total_teaching_hours: number
    avg_teacher_hours: number
    avg_room_utilization_pct: number
    zero_gap_groups: number
    total_scheduled_groups: number
  }
  category_breakdown: { category: string; hours: number }[]
  room_type_breakdown: { room_type: string; hours: number }[]
  room_utilization: {
    room_id: string
    room_name: string
    building: string
    room_type: string
    used_hours: number
    available_hours: number
    utilization_pct: number
  }[]
  department_stats: {
    department: string
    teacher_count: number
    total_hours: number
    mean_hours: number
    std_dev: number
    min_hours: number
    max_hours: number
  }[]
  teacher_workloads: {
    teacher_id: string
    full_name: string
    department: string
    assigned_hours: number
    max_weekly_hours: number
    utilization_pct: number
  }[]
  group_metrics: {
    group_id: string
    major: string
    vocational_year: string
    student_count: number
    total_hours: number
    building_changes: number
    idle_gaps: number
  }[]
}

const PALETTE = ['#18181b', '#3b82f6', '#10b981', '#f59e0b', '#8b5cf6', '#ec4899', '#06b6d4', '#64748b']

interface DonutSlice {
  label: string
  value: number
  color: string
}

const DonutChart: React.FC<{ title: string; centerLabel: string; slices: DonutSlice[] }> = ({
  title,
  centerLabel,
  slices,
}) => {
  const total = slices.reduce((acc, s) => acc + s.value, 0)
  const radius = 56
  const circumference = 2 * Math.PI * radius
  let cumulative = 0

  return (
    <div className="mono-card p-5 space-y-4">
      <h3 className="text-base font-semibold">{title}</h3>
      {total === 0 ? (
        <div className="py-10 text-center text-xs text-zinc-500">ไม่มีข้อมูล</div>
      ) : (
        <div className="flex flex-col items-center gap-5 sm:flex-row">
          <div className="relative h-40 w-40 shrink-0">
            <svg viewBox="0 0 160 160" className="h-full w-full -rotate-90">
              {slices.map((s) => {
                const pct = s.value / total
                const dash = pct * circumference
                const offset = -cumulative * circumference
                cumulative += pct
                return (
                  <circle
                    key={s.label}
                    cx="80"
                    cy="80"
                    r={radius}
                    fill="transparent"
                    stroke={s.color}
                    strokeWidth="24"
                    strokeDasharray={`${dash} ${circumference}`}
                    strokeDashoffset={offset}
                  />
                )
              })}
            </svg>
            <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
              <div className="text-xl font-bold">{total}</div>
              <div className="text-[10px] text-zinc-500">{centerLabel}</div>
            </div>
          </div>

          <div className="w-full flex-1 space-y-2 text-xs">
            {slices.map((s) => {
              const pct = ((s.value / total) * 100).toFixed(1)
              return (
                <div key={s.label} className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <span className="h-3 w-3 shrink-0 rounded-sm" style={{ backgroundColor: s.color }} />
                    <span className="truncate font-medium">{s.label}</span>
                  </div>
                  <span className="shrink-0 font-mono text-zinc-600 dark:text-zinc-400">
                    {s.value} ชม. ({pct}%)
                  </span>
                </div>
              )
            })}
          </div>
        </div>
      )}
    </div>
  )
}

export const DashboardPage: React.FC<{ onNavigate: (k: NavKey) => void; initialRunId?: number | null }> = ({
  onNavigate,
  initialRunId = null,
}) => {
  const { t } = useTranslation()
  const { notify } = useNotifications()
  const [data, setData] = useState<DashboardSummary | null>(null)
  const [runs, setRuns] = useState<{ id: number; semester: string; academic_year: string; status: string }[]>([])
  const [runId, setRunId] = useState<number | null>(initialRunId)
  const [report, setReport] = useState<ReportData | null>(null)

  useEffect(() => {
    apiFetch<DashboardSummary>('/api/dashboard/summary').then(setData).catch(() => {})
    apiFetch<{ id: number; semester: string; academic_year: string; status: string }[]>('/api/schedule/runs')
      .then((rs) => {
        const successful = rs.filter((r) => r.status === 'optimal' || r.status === 'feasible')
        const displayRuns = successful.length > 0 ? successful : rs
        setRuns(displayRuns)
        if (!runId && displayRuns.length > 0) {
          setRunId(displayRuns[0].id)
        }
      })
      .catch(() => {})
  }, [])

  useEffect(() => {
    if (!runId) return
    apiFetch<ReportData>(`/api/reports/${runId}`).then(setReport).catch(() => setReport(null))
  }, [runId])

  const cards = [
    { label: t('dashboard.teachers'), value: data?.teachers_count ?? 0, icon: Users, nav: 'teachers' as NavKey },
    { label: t('dashboard.courses'), value: data?.courses_count ?? 0, icon: BookOpen, nav: 'courses' as NavKey },
    { label: t('dashboard.rooms'), value: data?.rooms_count ?? 0, icon: Building2, nav: 'rooms' as NavKey },
    {
      label: t('dashboard.groups'),
      value: data?.groups_count ?? 0,
      sub: data?.groups_by_year
        ? Object.entries(data.groups_by_year)
            .map(([yr, cnt]) => {
              const label = yr.includes('ปวช') || yr.includes('ปวส') ? yr : `ปวช.${yr}`
              return `${label}: ${cnt}`
            })
            .join(' • ')
        : '',
      icon: GraduationCap,
      nav: 'groups' as NavKey,
    },
  ]

  const catSlices: DonutSlice[] =
    report?.category_breakdown.map((c, idx) => ({
      label: formatCategory(c.category),
      value: c.hours,
      color: CATEGORY_COLOR_HEX[c.category] || PALETTE[idx % PALETTE.length],
    })) ?? []

  const roomTypeSlices: DonutSlice[] =
    report?.room_type_breakdown.map((r, idx) => ({
      label: r.room_type,
      value: r.hours,
      color: PALETTE[(idx + 1) % PALETTE.length],
    })) ?? []

  const maxDeptMean = Math.max(1, ...(report?.department_stats.map((d) => d.max_hours) ?? [20]))

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold">{t('dashboard.title')}</h2>
          <p className="text-sm text-zinc-500 dark:text-zinc-400">{t('dashboard.subtitle')}</p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button onClick={() => onNavigate('import')} className="mono-btn-secondary text-xs sm:text-sm">
            <Upload className="h-4 w-4" /> {t('dashboard.goImport')}
          </button>
          <button onClick={() => onNavigate('scheduler')} className="mono-btn-primary text-xs sm:text-sm">
            <Cpu className="h-4 w-4" /> {t('dashboard.goScheduler')}
          </button>
          <button onClick={() => onNavigate('timetable')} className="mono-btn-secondary text-xs sm:text-sm">
            <Calendar className="h-4 w-4" /> {t('dashboard.goTimetable')}
          </button>
        </div>
      </div>

      {/* Master Data Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {cards.map((c) => {
          const Icon = c.icon
          return (
            <button
              key={c.label}
              onClick={() => onNavigate(c.nav)}
              className="mono-card flex items-center justify-between p-5 text-left transition hover:border-zinc-900 dark:hover:border-white"
            >
              <div>
                <div className="text-xs font-medium text-zinc-500 dark:text-zinc-400">{c.label}</div>
                <div className="mt-1 text-3xl font-bold">{c.value}</div>
                {'sub' in c && c.sub && (
                  <div className="mt-1 text-[11px] text-zinc-500 dark:text-zinc-400">{c.sub}</div>
                )}
              </div>
              <div className="rounded-xl border border-zinc-200 p-3 dark:border-zinc-800">
                <Icon className="h-5 w-5" />
              </div>
            </button>
          )
        })}
      </div>

      {/* Schedule Analytics Header */}
      <div className="flex flex-col gap-3 border-t border-zinc-200 pt-4 dark:border-zinc-800 sm:flex-row sm:items-center sm:justify-between">
        <h3 className="text-lg font-bold">ภาพรวมและสถิติตารางสอน</h3>
        {runs.length > 0 && (
          <div className="flex items-center gap-2">
            <select
              value={runId ?? ''}
              onChange={(e) => setRunId(Number(e.target.value))}
              className="mono-input sm:max-w-xs"
            >
              {runs.map((r) => (
                <option key={r.id} value={r.id}>
                  รอบที่ #{r.id} — ภาค {r.semester}/{r.academic_year} (
                  {r.status === 'optimal' ? 'สำเร็จ - ดีที่สุด' : r.status === 'feasible' ? 'สำเร็จ' : 'ไม่สำเร็จ'})
                </option>
              ))}
            </select>
            {runId && (
              <button
                onClick={async () => {
                  if (!window.confirm(`ต้องการลบรอบการจัดตาราง #${runId} หรือไม่?`)) return
                  try {
                    await apiFetch(`/api/schedule/runs/${runId}`, { method: 'DELETE' })
                    const remaining = runs.filter((r) => r.id !== runId)
                    setRuns(remaining)
                    setRunId(remaining.length > 0 ? remaining[0].id : null)
                    if (remaining.length === 0) setReport(null)
                    notify('success', 'ลบรอบตารางสอนแล้ว', `ลบรอบที่ #${runId} เรียบร้อย`)
                  } catch (err: any) {
                    notify('error', 'ลบไม่สำเร็จ', err.message)
                  }
                }}
                title="ลบรอบตารางสอนนี้"
                className="mono-btn-secondary shrink-0 px-2.5 py-2 text-red-600 hover:bg-red-50 dark:text-red-400 dark:hover:bg-red-950/40"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            )}
          </div>
        )}
      </div>

      {!report ? (
        <div className="mono-card p-8 text-center text-sm text-zinc-500">
          {t('dashboard.noRunYet')} — กด "{t('dashboard.goScheduler')}" เพื่อสร้างตารางสอนและดูสถิติ
        </div>
      ) : (
        <>
          {/* 4 KPI Summary Cards */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <div className="mono-card flex items-center justify-between p-4">
              <div>
                <div className="text-xs text-zinc-500">ชั่วโมงสอนรวมทั้งสัปดาห์</div>
                <div className="mt-1 text-2xl font-bold">{report.summary_kpis.total_teaching_hours} ชม.</div>
              </div>
              <Clock className="h-5 w-5 text-zinc-400" />
            </div>
            <div className="mono-card flex items-center justify-between p-4">
              <div>
                <div className="text-xs text-zinc-500">เฉลี่ยภาระงานครู / สัปดาห์</div>
                <div className="mt-1 text-2xl font-bold">{report.summary_kpis.avg_teacher_hours} ชม.</div>
              </div>
              <Users className="h-5 w-5 text-zinc-400" />
            </div>
            <div className="mono-card flex items-center justify-between p-4">
              <div>
                <div className="text-xs text-zinc-500">อัตราการใช้ห้องเรียนเฉลี่ย</div>
                <div className="mt-1 text-2xl font-bold">{report.summary_kpis.avg_room_utilization_pct}%</div>
              </div>
              <Building2 className="h-5 w-5 text-zinc-400" />
            </div>
            <div className="mono-card flex items-center justify-between p-4">
              <div>
                <div className="text-xs text-zinc-500">กลุ่มเรียนที่ไม่มีคาบว่างคั่น</div>
                <div className="mt-1 text-2xl font-bold">
                  {report.summary_kpis.zero_gap_groups} / {report.summary_kpis.total_scheduled_groups} กลุ่ม
                </div>
              </div>
              <GraduationCap className="h-5 w-5 text-zinc-400" />
            </div>
          </div>

          {/* 2 Donut Charts */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <DonutChart
              title="สัดส่วนชั่วโมงเรียนตามหมวดวิชา"
              centerLabel="ชั่วโมงรวม"
              slices={catSlices}
            />
            <DonutChart
              title="สัดส่วนชั่วโมงการใช้งานตามประเภทห้อง"
              centerLabel="ชั่วโมงใช้ห้อง"
              slices={roomTypeSlices}
            />
          </div>

          {/* Bar Chart 1: Department Workload Comparison */}
          <div className="mono-card p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-base font-semibold">กราฟเปรียบเทียบภาระงานสอนเฉลี่ยรายแผนกวิชา</h3>
              <span className="text-xs text-zinc-500">
                แสดงค่าเฉลี่ย (ชม./สัปดาห์) และค่าความสม่ำเสมอ SD (ยิ่งต่ำยิ่งเท่าเทียม)
              </span>
            </div>
            <div className="space-y-3">
              {report.department_stats.map((d) => {
                const pct = Math.min(100, (d.mean_hours / maxDeptMean) * 100)
                return (
                  <div key={d.department} className="space-y-1 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold">
                        {d.department} ({d.teacher_count} คน)
                      </span>
                      <span className="font-mono text-zinc-600 dark:text-zinc-400">
                        เฉลี่ย {d.mean_hours} ชม. • ช่วง {d.min_hours}–{d.max_hours} ชม. • SD = <strong>{d.std_dev}</strong>
                      </span>
                    </div>
                    <div className="h-3 w-full overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800">
                      <div
                        className="h-full rounded-full bg-zinc-900 dark:bg-white transition-all"
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </div>
                )
              })}
            </div>
          </div>

          {/* Bar Chart 2 & 3: Teacher Workload & Room Utilization */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div className="mono-card p-5 space-y-3">
              <h3 className="text-base font-semibold">{t('reports.teacherLoad')}</h3>
              <div className="max-h-96 space-y-2.5 overflow-y-auto pr-1 text-xs">
                {report.teacher_workloads.map((tw) => {
                  const pct = Math.min(100, tw.utilization_pct)
                  const barColor =
                    pct >= 95 ? 'bg-red-600' : pct >= 75 ? 'bg-amber-500' : 'bg-zinc-900 dark:bg-white'
                  return (
                    <div key={tw.teacher_id} className="space-y-1">
                      <div className="flex items-center justify-between gap-2">
                        <span className="truncate font-medium">
                          {tw.full_name} <span className="text-zinc-400">({tw.department})</span>
                        </span>
                        <span className="shrink-0 font-mono">
                          {tw.assigned_hours}/{tw.max_weekly_hours} ชม. ({tw.utilization_pct}%)
                        </span>
                      </div>
                      <div className="h-2.5 w-full overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800">
                        <div className={`h-full rounded-full ${barColor}`} style={{ width: `${pct}%` }} />
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>

            <div className="mono-card p-5 space-y-3">
              <h3 className="text-base font-semibold">อัตราการใช้ห้องเรียน / โรงฝึกงาน (%)</h3>
              <div className="max-h-96 space-y-2.5 overflow-y-auto pr-1 text-xs">
                {report.room_utilization.map((ru) => {
                  const pct = Math.min(100, ru.utilization_pct)
                  const barColor =
                    pct >= 80 ? 'bg-blue-600' : pct >= 40 ? 'bg-emerald-600' : 'bg-zinc-500'
                  return (
                    <div key={ru.room_id} className="space-y-1">
                      <div className="flex items-center justify-between gap-2">
                        <span className="truncate font-medium">
                          {ru.room_name} <span className="text-zinc-400">({ru.room_id})</span>
                        </span>
                        <span className="shrink-0 font-mono">
                          {ru.used_hours}/{ru.available_hours} ชม. ({ru.utilization_pct}%)
                        </span>
                      </div>
                      <div className="h-2.5 w-full overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800">
                        <div className={`h-full rounded-full ${barColor}`} style={{ width: `${pct}%` }} />
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>
          </div>

          {/* Group Metrics (Mobile Cards + Desktop Table) */}
          <div className="mono-card overflow-hidden">
            <div className="border-b border-zinc-200 px-5 py-3 font-semibold dark:border-zinc-800">
              {t('reports.groupMetrics')}
            </div>

            <div className="divide-y divide-zinc-200 dark:divide-zinc-800 md:hidden">
              {report.group_metrics.map((g) => (
                <div key={g.group_id} className="p-4 text-xs space-y-1">
                  <div className="flex items-center justify-between font-semibold text-sm">
                    <span className="font-mono">{g.group_id}</span>
                    <span>{g.total_hours} ชม./สัปดาห์</span>
                  </div>
                  <div className="text-zinc-500">{g.major}</div>
                  <div className="flex gap-4 pt-1">
                    <span>เปลี่ยนตึก: <strong>{g.building_changes}</strong> ครั้ง</span>
                    <span>คาบว่างคั่น: <strong>{g.idle_gaps}</strong> ชม.</span>
                  </div>
                </div>
              ))}
            </div>

            <div className="hidden md:block overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-zinc-50 text-xs dark:bg-zinc-900/50">
                  <tr>
                    <th className="px-4 py-2.5">รหัสกลุ่มเรียน</th>
                    <th className="px-4 py-2.5">สาขาวิชา</th>
                    <th className="px-4 py-2.5">ชม.เรียนรวม</th>
                    <th className="px-4 py-2.5">จำนวนเปลี่ยนตึก/สัปดาห์</th>
                    <th className="px-4 py-2.5">ช่องว่างระหว่างคาบ (ชม.)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-200 dark:divide-zinc-800">
                  {report.group_metrics.map((g) => (
                    <tr key={g.group_id}>
                      <td className="px-4 py-2.5 font-mono text-xs font-semibold">{g.group_id}</td>
                      <td className="px-4 py-2.5">{g.major}</td>
                      <td className="px-4 py-2.5">{g.total_hours}</td>
                      <td className="px-4 py-2.5">{g.building_changes}</td>
                      <td className="px-4 py-2.5">{g.idle_gaps}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  )
}
