import React, { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import {
  BookOpen,
  Building2,
  Calendar,
  Clock,
  Cpu,
  GraduationCap,
  Layers,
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
    total_blocks: number
    active_teachers: number
    total_teachers: number
    avg_teacher_hours: number
    avg_room_utilization_pct: number
    total_rooms: number
    peak_concurrent_rooms: number
    zero_gap_groups: number
    total_scheduled_groups: number
    total_building_changes: number
    total_idle_gaps: number
  }
  category_breakdown: { category: string; hours: number }[]
  room_type_breakdown: { room_type: string; hours: number }[]
  building_breakdown: { building: string; hours: number; room_count: number }[]
  daily_load_distribution: { day_index: number; day_name: string; total_hours: number; block_count: number }[]
  hourly_heatmap: {
    hours: number[]
    days: { day_name: string; cells: { hour: number; active_groups: number; active_rooms: number }[] }[]
  }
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
    courses_count: number
    groups_count: number
    active_days: number
  }[]
  group_metrics: {
    group_id: string
    major: string
    vocational_year: string
    plan_sheet: string
    student_count: number
    total_hours: number
    active_days: number
    distinct_buildings: number
    building_changes: number
    idle_gaps: number
    daily_hours: { day: string; hours: number }[]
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

  const [teacherDeptFilter, setTeacherDeptFilter] = useState('')
  const [teacherSearch, setTeacherSearch] = useState('')
  const [roomBldgFilter, setRoomBldgFilter] = useState('')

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
  const maxDailyHrs = Math.max(1, ...(report?.daily_load_distribution.map((d) => d.total_hours) ?? [1]))
  const maxBldgHrs = Math.max(1, ...(report?.building_breakdown.map((b) => b.hours) ?? [1]))
  const maxHeat = Math.max(
    1,
    ...(report?.hourly_heatmap.days.flatMap((d) => d.cells.map((c) => c.active_groups)) ?? [1])
  )

  const teacherDepts = Array.from(new Set(report?.teacher_workloads.map((tw) => tw.department) ?? []))
  const filteredTeachers = (report?.teacher_workloads ?? []).filter(
    (tw) =>
      (!teacherDeptFilter || tw.department === teacherDeptFilter) &&
      (tw.full_name.toLowerCase().includes(teacherSearch.toLowerCase()) ||
        tw.teacher_id.toLowerCase().includes(teacherSearch.toLowerCase()))
  )

  const roomBuildings = Array.from(new Set(report?.room_utilization.map((r) => r.building) ?? []))
  const filteredRooms = (report?.room_utilization ?? []).filter(
    (r) => !roomBldgFilter || r.building === roomBldgFilter
  )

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
        <div>
          <h3 className="text-lg font-bold">ภาพรวมและสถิติตารางสอน</h3>
          {report && (
            <p className="text-xs text-zinc-500">
              ภาคเรียนที่ {report.run.semester}/{report.run.academic_year} • ใช้เวลาจัดตาราง {report.run.solve_time_sec} วินาที
            </p>
          )}
        </div>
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
          {/* 4 Detailed KPI Summary Cards */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <div className="mono-card flex items-center justify-between p-4">
              <div>
                <div className="text-xs text-zinc-500">ชั่วโมงสอนรวมทั้งสัปดาห์</div>
                <div className="mt-1 text-2xl font-bold">{report.summary_kpis.total_teaching_hours} ชม.</div>
                <div className="mt-0.5 text-[11px] text-zinc-500">
                  ทั้งหมด {report.summary_kpis.total_blocks} บล็อกเรียน
                </div>
              </div>
              <Clock className="h-5 w-5 text-zinc-400" />
            </div>
            <div className="mono-card flex items-center justify-between p-4">
              <div>
                <div className="text-xs text-zinc-500">เฉลี่ยภาระงานครู / สัปดาห์</div>
                <div className="mt-1 text-2xl font-bold">{report.summary_kpis.avg_teacher_hours} ชม.</div>
                <div className="mt-0.5 text-[11px] text-zinc-500">
                  ครูมีคาบสอน {report.summary_kpis.active_teachers} / {report.summary_kpis.total_teachers} คน
                </div>
              </div>
              <Users className="h-5 w-5 text-zinc-400" />
            </div>
            <div className="mono-card flex items-center justify-between p-4">
              <div>
                <div className="text-xs text-zinc-500">อัตราการใช้ห้องเรียนเฉลี่ย</div>
                <div className="mt-1 text-2xl font-bold">{report.summary_kpis.avg_room_utilization_pct}%</div>
                <div className="mt-0.5 text-[11px] text-zinc-500">
                  ใช้พร้อมกันสูงสุด {report.summary_kpis.peak_concurrent_rooms} / {report.summary_kpis.total_rooms} ห้อง
                </div>
              </div>
              <Building2 className="h-5 w-5 text-zinc-400" />
            </div>
            <div className="mono-card flex items-center justify-between p-4">
              <div>
                <div className="text-xs text-zinc-500">กลุ่มเรียนไม่มีคาบว่างคั่น</div>
                <div className="mt-1 text-2xl font-bold">
                  {report.summary_kpis.zero_gap_groups} / {report.summary_kpis.total_scheduled_groups} กลุ่ม
                </div>
                <div className="mt-0.5 text-[11px] text-zinc-500">
                  ย้ายตึกรวม {report.summary_kpis.total_building_changes} ครั้ง • คาบว่างรวม {report.summary_kpis.total_idle_gaps} ชม.
                </div>
              </div>
              <Layers className="h-5 w-5 text-zinc-400" />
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

          {/* Daily Load & Building Breakdown Bar Charts */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div className="mono-card p-5 space-y-3">
              <h3 className="text-base font-semibold">ความหนาแน่นการเรียนรายวัน (จันทร์–ศุกร์)</h3>
              <div className="space-y-2.5 text-xs">
                {report.daily_load_distribution.map((d) => {
                  const pct = Math.min(100, (d.total_hours / maxDailyHrs) * 100)
                  return (
                    <div key={d.day_index} className="space-y-1">
                      <div className="flex justify-between">
                        <span className="font-semibold">วัน{d.day_name}</span>
                        <span className="font-mono text-zinc-600 dark:text-zinc-400">
                          {d.total_hours} ชม. ({d.block_count} บล็อก)
                        </span>
                      </div>
                      <div className="h-2.5 w-full overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800">
                        <div className="h-full rounded-full bg-zinc-900 dark:bg-white" style={{ width: `${pct}%` }} />
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>

            <div className="mono-card p-5 space-y-3">
              <h3 className="text-base font-semibold">ปริมาณการใช้งานแยกตามอาคาร / พื้นที่</h3>
              <div className="space-y-2.5 text-xs">
                {report.building_breakdown.map((b) => {
                  const pct = Math.min(100, (b.hours / maxBldgHrs) * 100)
                  return (
                    <div key={b.building} className="space-y-1">
                      <div className="flex justify-between gap-2">
                        <span className="truncate font-semibold">
                          {b.building} <span className="font-normal text-zinc-400">({b.room_count} ห้อง)</span>
                        </span>
                        <span className="shrink-0 font-mono text-zinc-600 dark:text-zinc-400">{b.hours} ชม.</span>
                      </div>
                      <div className="h-2.5 w-full overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800">
                        <div className="h-full rounded-full bg-blue-600" style={{ width: `${pct}%` }} />
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>
          </div>

          {/* Hourly Heatmap */}
          <div className="mono-card p-5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-base font-semibold">แผนผังความหนาแน่นรายชั่วโมง (จำนวนกลุ่มที่เรียนพร้อมกัน)</h3>
              <span className="text-xs text-zinc-500">ตัวเลขในช่อง = จำนวนกลุ่มเรียนที่กำลังเรียนในชั่วโมงนั้น</span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[600px] border-collapse text-center text-xs">
                <thead>
                  <tr>
                    <th className="border border-zinc-200 bg-zinc-50 px-2 py-2 text-left dark:border-zinc-800 dark:bg-zinc-900">
                      วัน / เวลา
                    </th>
                    {report.hourly_heatmap.hours.map((h) => (
                      <th
                        key={h}
                        className="border border-zinc-200 bg-zinc-50 px-2 py-2 font-mono dark:border-zinc-800 dark:bg-zinc-900"
                      >
                        {h.toString().padStart(2, '0')}:00
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {report.hourly_heatmap.days.map((d) => (
                    <tr key={d.day_name}>
                      <td className="border border-zinc-200 px-2 py-2 text-left font-semibold dark:border-zinc-800">
                        {d.day_name}
                      </td>
                      {d.cells.map((cell) => {
                        const ratio = cell.active_groups / maxHeat
                        const bgCls =
                          cell.active_groups === 0
                            ? 'bg-white text-zinc-300 dark:bg-zinc-950 dark:text-zinc-700'
                            : ratio >= 0.8
                            ? 'bg-zinc-900 text-white font-bold dark:bg-white dark:text-zinc-900'
                            : ratio >= 0.5
                            ? 'bg-zinc-600 text-white font-semibold dark:bg-zinc-300 dark:text-zinc-900'
                            : 'bg-zinc-200 text-zinc-800 dark:bg-zinc-700 dark:text-zinc-100'
                        return (
                          <td
                            key={cell.hour}
                            title={`${d.day_name} ${cell.hour}:00 — ${cell.active_groups} กลุ่ม (${cell.active_rooms} ห้อง)`}
                            className={`border border-zinc-200 px-2 py-2 font-mono dark:border-zinc-800 ${bgCls}`}
                          >
                            {cell.active_groups}
                          </td>
                        )
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Department Balance Bar Chart */}
          <div className="mono-card p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-base font-semibold">ความสมดุลภาระงานสอนรายแผนกวิชา</h3>
              <span className="text-xs text-zinc-500">
                ค่าเฉลี่ย ชม./สัปดาห์ และส่วนเบี่ยงเบนมาตรฐาน SD (ยิ่งใกล้ 0 ยิ่งกระจายงานเท่าเทียม)
              </span>
            </div>
            <div className="space-y-3">
              {report.department_stats.map((d) => {
                const pct = Math.min(100, (d.mean_hours / maxDeptMean) * 100)
                return (
                  <div key={d.department} className="space-y-1 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold">
                        {d.department} ({d.teacher_count} คน • รวม {d.total_hours} ชม.)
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

          {/* Teacher Workload & Room Utilization with Filters */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div className="mono-card p-5 space-y-3">
              <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                <h3 className="text-base font-semibold">ภาระงานสอนครูรายบุคคล</h3>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={teacherSearch}
                    onChange={(e) => setTeacherSearch(e.target.value)}
                    placeholder="ค้นหาชื่อครู..."
                    className="mono-input py-1 text-xs w-32"
                  />
                  <select
                    value={teacherDeptFilter}
                    onChange={(e) => setTeacherDeptFilter(e.target.value)}
                    className="mono-input py-1 text-xs w-36"
                  >
                    <option value="">ทุกแผนก</option>
                    {teacherDepts.map((d) => (
                      <option key={d} value={d}>
                        {d}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              <div className="max-h-96 space-y-3 overflow-y-auto pr-1 text-xs">
                {filteredTeachers.map((tw) => {
                  const pct = Math.min(100, tw.utilization_pct)
                  const barColor =
                    pct >= 90 ? 'bg-red-600' : pct >= 70 ? 'bg-amber-500' : 'bg-zinc-900 dark:bg-white'
                  return (
                    <div key={tw.teacher_id} className="space-y-1 border-b border-zinc-100 pb-2 last:border-0 dark:border-zinc-800/60">
                      <div className="flex items-center justify-between gap-2">
                        <span className="truncate font-medium">
                          {tw.full_name} <span className="text-zinc-400">({tw.department})</span>
                        </span>
                        <span className="shrink-0 font-mono font-semibold">
                          {tw.assigned_hours}/{tw.max_weekly_hours} ชม. ({tw.utilization_pct}%)
                        </span>
                      </div>
                      <div className="h-2 w-full overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800">
                        <div className={`h-full rounded-full ${barColor}`} style={{ width: `${pct}%` }} />
                      </div>
                      <div className="flex gap-3 text-[11px] text-zinc-500">
                        <span>{tw.courses_count} วิชา</span>
                        <span>{tw.groups_count} กลุ่ม</span>
                        <span>สอน {tw.active_days} วัน/สัปดาห์</span>
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>

            <div className="mono-card p-5 space-y-3">
              <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                <h3 className="text-base font-semibold">อัตราการใช้ห้องเรียน / โรงฝึกงาน</h3>
                <select
                  value={roomBldgFilter}
                  onChange={(e) => setRoomBldgFilter(e.target.value)}
                  className="mono-input py-1 text-xs sm:w-44"
                >
                  <option value="">ทุกอาคาร / พื้นที่</option>
                  {roomBuildings.map((b) => (
                    <option key={b} value={b}>
                      {b}
                    </option>
                  ))}
                </select>
              </div>
              <div className="max-h-96 space-y-3 overflow-y-auto pr-1 text-xs">
                {filteredRooms.map((ru) => {
                  const pct = Math.min(100, ru.utilization_pct)
                  const barColor =
                    pct >= 80 ? 'bg-blue-600' : pct >= 40 ? 'bg-emerald-600' : 'bg-zinc-500'
                  return (
                    <div key={ru.room_id} className="space-y-1 border-b border-zinc-100 pb-2 last:border-0 dark:border-zinc-800/60">
                      <div className="flex items-center justify-between gap-2">
                        <span className="truncate font-medium">
                          {ru.room_name} <span className="text-zinc-400">({ru.room_id})</span>
                        </span>
                        <span className="shrink-0 font-mono font-semibold">
                          {ru.used_hours}/{ru.available_hours} ชม. ({ru.utilization_pct}%)
                        </span>
                      </div>
                      <div className="h-2 w-full overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800">
                        <div className={`h-full rounded-full ${barColor}`} style={{ width: `${pct}%` }} />
                      </div>
                      <div className="text-[11px] text-zinc-500">
                        {ru.building} • {ru.room_type}
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>
          </div>

          {/* Detailed Group Metrics (Daily hours breakdown + Building changes + Idle gaps) */}
          <div className="mono-card overflow-hidden">
            <div className="border-b border-zinc-200 px-5 py-3 font-semibold dark:border-zinc-800">
              วิเคราะห์คุณภาพตารางสอนรายกลุ่มเรียน (ชั่วโมงรายวัน / การย้ายตึก / คาบว่างคั่น)
            </div>

            <div className="divide-y divide-zinc-200 dark:divide-zinc-800 md:hidden">
              {report.group_metrics.map((g) => (
                <div key={g.group_id} className="p-4 text-xs space-y-2">
                  <div className="flex items-center justify-between font-semibold text-sm">
                    <span className="font-mono">{g.group_id}</span>
                    <span>{g.total_hours} ชม./สัปดาห์</span>
                  </div>
                  <div className="text-zinc-500">
                    {g.major} • แผน {g.plan_sheet} • {g.student_count} คน
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {g.daily_hours.map((dh) => (
                      <span
                        key={dh.day}
                        className="rounded bg-zinc-100 px-2 py-0.5 font-mono text-[11px] dark:bg-zinc-800"
                      >
                        {dh.day.slice(0, 2)}: {dh.hours}ชม.
                      </span>
                    ))}
                  </div>
                  <div className="flex flex-wrap gap-3 pt-1">
                    <span>เรียน <strong>{g.active_days}</strong> วัน</span>
                    <span>ใช้ <strong>{g.distinct_buildings}</strong> อาคาร</span>
                    <span>ย้ายตึก: <strong>{g.building_changes}</strong> ครั้ง</span>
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
                    <th className="px-4 py-2.5">สาขาวิชา / แผน</th>
                    <th className="px-4 py-2.5">ชั่วโมงรายวัน (จ.–ศ.)</th>
                    <th className="px-4 py-2.5">รวม/สัปดาห์</th>
                    <th className="px-4 py-2.5">ใช้ตึก (หลัง)</th>
                    <th className="px-4 py-2.5">ย้ายตึก (ครั้ง)</th>
                    <th className="px-4 py-2.5">คาบว่างคั่น (ชม.)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-200 dark:divide-zinc-800">
                  {report.group_metrics.map((g) => (
                    <tr key={g.group_id}>
                      <td className="whitespace-nowrap px-4 py-2.5 font-mono text-xs font-semibold">{g.group_id}</td>
                      <td className="px-4 py-2.5">
                        <div>{g.major}</div>
                        <div className="text-xs text-zinc-500">แผน {g.plan_sheet} ({g.student_count} คน)</div>
                      </td>
                      <td className="px-4 py-2.5">
                        <div className="flex flex-wrap gap-1">
                          {g.daily_hours.map((dh) => (
                            <span
                              key={dh.day}
                              className="rounded border border-zinc-200 px-1.5 py-0.5 font-mono text-[11px] dark:border-zinc-700"
                              title={dh.day}
                            >
                              {dh.hours}
                            </span>
                          ))}
                        </div>
                      </td>
                      <td className="whitespace-nowrap px-4 py-2.5 font-semibold">{g.total_hours} ชม.</td>
                      <td className="whitespace-nowrap px-4 py-2.5">{g.distinct_buildings}</td>
                      <td className="whitespace-nowrap px-4 py-2.5">{g.building_changes}</td>
                      <td className="whitespace-nowrap px-4 py-2.5">
                        <span
                          className={`rounded-full px-2 py-0.5 text-xs font-semibold ${
                            g.idle_gaps === 0
                              ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300'
                              : 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300'
                          }`}
                        >
                          {g.idle_gaps} ชม.
                        </span>
                      </td>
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
