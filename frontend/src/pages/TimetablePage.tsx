import React, { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { ArrowRightLeft, CalendarDays, Download, FileSpreadsheet, FileText, GripVertical, LayoutGrid, Trash2, X } from 'lucide-react'
import { apiFetch, apiUrl } from '../api/client'
import { useNotifications } from '../contexts/NotificationContext'
import { formatCategory } from '../utils/category'
import type { SystemSettings } from './ConstraintsPage'

interface ScheduleRun {
  id: number
  semester: string
  academic_year: string
  status: string
  solve_time_sec: number
  hard_constraints_passed: boolean
}

interface ScheduleBlock {
  id: number
  run_id: number
  group_id: string
  group_label?: string
  course_key: string
  plan_course_code: string
  course_name: string
  teacher_id: string
  teacher_name: string
  room_id: string
  room_name: string
  building: string
  day_index: number
  day_name: string
  start_hour: number
  duration: number
  block_type: string
  category: string
}

const BLOCK_COLORS: Record<string, string> = {
  สมรรถนะแกนกลาง: 'border-blue-300 bg-blue-50 text-blue-950 dark:border-blue-800 dark:bg-blue-950/60 dark:text-blue-100',
  สมรรถนะวิชาชีพพื้นฐาน: 'border-emerald-300 bg-emerald-50 text-emerald-950 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-100',
  สมรรถนะวิชาชีพเฉพาะ: 'border-amber-300 bg-amber-50 text-amber-950 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-100',
  กิจกรรมเสริมหลักสูตร: 'border-purple-300 bg-purple-50 text-purple-950 dark:border-purple-800 dark:bg-purple-950/60 dark:text-purple-100',
}

function formatRunStatusLabel(status: string): string {
  if (status === 'optimal') return 'สำเร็จ (ดีที่สุด)'
  if (status === 'feasible') return 'สำเร็จ'
  if (status === 'infeasible') return 'ไม่สำเร็จ (เงื่อนไขขัดกัน)'
  return 'ไม่สำเร็จ'
}

export const TimetablePage: React.FC<{ initialRunId: number | null }> = ({ initialRunId }) => {
  const { t } = useTranslation()
  const { notify, refreshFromServer } = useNotifications()

  const [runs, setRuns] = useState<ScheduleRun[]>([])
  const [selectedRunId, setSelectedRunId] = useState<number | null>(initialRunId)
  const [blocks, setBlocks] = useState<ScheduleBlock[]>([])
  const [settings, setSettings] = useState<SystemSettings | null>(null)
  const [viewType, setViewType] = useState<'group' | 'teacher' | 'room'>('group')
  const [selectedTarget, setSelectedTarget] = useState<string>('')
  const [draggingBlock, setDraggingBlock] = useState<ScheduleBlock | null>(null)
  const [layoutMode, setLayoutMode] = useState<'auto' | 'grid' | 'cards'>('auto')
  const [mobileDayIdx, setMobileDayIdx] = useState<number>(0)
  const [moveModalBlock, setMoveModalBlock] = useState<ScheduleBlock | null>(null)
  const [moveDay, setMoveDay] = useState<number>(0)
  const [moveHour, setMoveHour] = useState<number>(8)

  useEffect(() => {
    apiFetch<SystemSettings>('/api/settings').then(setSettings).catch(() => {})
    apiFetch<ScheduleRun[]>('/api/schedule/runs')
      .then((rs) => {
        const successful = rs.filter((r) => r.status === 'optimal' || r.status === 'feasible')
        const displayRuns = successful.length > 0 ? successful : rs
        setRuns(displayRuns)
        if (!selectedRunId && displayRuns.length > 0) {
          setSelectedRunId(displayRuns[0].id)
        }
      })
      .catch(() => {})
  }, [])

  const loadBlocks = async (runId: number) => {
    try {
      const data = await apiFetch<ScheduleBlock[]>(`/api/schedule/runs/${runId}/blocks`)
      setBlocks(data)
    } catch {
      setBlocks([])
    }
  }

  useEffect(() => {
    if (selectedRunId) loadBlocks(selectedRunId)
  }, [selectedRunId])

  const targets = React.useMemo(() => {
    const map = new Map<string, string>()
    for (const b of blocks) {
      if (viewType === 'group') {
        map.set(b.group_id, b.group_label ? `${b.group_label} (${b.group_id})` : b.group_id)
      } else if (viewType === 'teacher') {
        map.set(b.teacher_id, `${b.teacher_name} (${b.teacher_id})`)
      } else {
        map.set(b.room_id, `${b.room_name} (${b.room_id})`)
      }
    }
    return Array.from(map.entries()).sort((a, b) => a[1].localeCompare(b[1], 'th'))
  }, [blocks, viewType])

  useEffect(() => {
    if (targets.length > 0 && !targets.some(([id]) => id === selectedTarget)) {
      setSelectedTarget(targets[0][0])
    }
  }, [targets, selectedTarget])

  const filteredBlocks = blocks.filter((b) => {
    if (viewType === 'group') return b.group_id === selectedTarget
    if (viewType === 'teacher') return b.teacher_id === selectedTarget
    return b.room_id === selectedTarget
  })

  const days = settings?.days ?? ['จันทร์', 'อังคาร', 'พุธ', 'พฤหัสบดี', 'ศุกร์']
  const startH = settings?.start_hour ?? 8
  const endH = settings?.end_hour ?? 17
  const lunchStart = settings?.lunch_start_hour ?? 12
  const lunchEnd = settings?.lunch_end_hour ?? 13
  const hours = Array.from({ length: endH - startH }, (_, i) => startH + i)
  const teachableHours = hours.filter((h) => !(h >= lunchStart && h < lunchEnd))

  const executeMove = async (block: ScheduleBlock, dayIdx: number, hour: number): Promise<boolean> => {
    if (block.day_index === dayIdx && block.start_hour === hour) return true
    try {
      const res = await apiFetch<{ success: boolean; violations: { message: string; remedy: string }[]; block?: ScheduleBlock }>(
        `/api/schedule/blocks/${block.id}/move`,
        {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ day_index: dayIdx, start_hour: hour }),
        }
      )
      if (!res.success) {
        const v = res.violations[0]
        notify('error', 'ฝ่าฝืนเงื่อนไขบังคับ — ย้ายไม่ได้', v?.message || 'ไม่สามารถย้ายคาบได้', v?.remedy)
        refreshFromServer()
        return false
      }
      if (res.block) {
        setBlocks((prev) => prev.map((b) => (b.id === res.block!.id ? res.block! : b)))
        notify('success', 'ย้ายคาบเรียนสำเร็จ', `${res.block.course_name} -> ${days[dayIdx]} ${hour}:00`)
      }
      return true
    } catch (e: any) {
      notify('error', 'เกิดข้อผิดพลาดในการย้ายคาบ', e.message)
      return false
    }
  }

  const handleDropCell = async (dayIdx: number, hour: number) => {
    if (!draggingBlock) return
    const dragged = draggingBlock
    setDraggingBlock(null)
    await executeMove(dragged, dayIdx, hour)
  }

  const gridVisibilityClass =
    layoutMode === 'grid' ? 'block' : layoutMode === 'cards' ? 'hidden' : 'hidden md:block'
  const cardsVisibilityClass =
    layoutMode === 'cards' ? 'block' : layoutMode === 'grid' ? 'hidden' : 'block md:hidden'

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold">{t('timetable.title')}</h2>
          <p className="text-xs text-zinc-500">{t('timetable.dragHint')}</p>
        </div>

        {selectedRunId && (
          <div className="grid grid-cols-2 gap-2 sm:flex sm:flex-wrap">
            <a
              href={apiUrl(`/api/schedule/runs/${selectedRunId}/export/pdf?view_type=${viewType}&target_id=${encodeURIComponent(selectedTarget)}`)}
              className="mono-btn-primary text-xs px-3 py-2"
            >
              <FileText className="h-3.5 w-3.5 shrink-0" /> <span className="truncate">{t('timetable.exportPdfSelected')}</span>
            </a>
            <a
              href={apiUrl(`/api/schedule/runs/${selectedRunId}/export/pdf?view_type=all`)}
              className="mono-btn-secondary text-xs px-3 py-2"
            >
              <Download className="h-3.5 w-3.5 shrink-0" /> <span className="truncate">{t('timetable.exportPdfAll')}</span>
            </a>
            <a
              href={apiUrl(`/api/schedule/runs/${selectedRunId}/export/excel`)}
              className="mono-btn-secondary text-xs px-3 py-2"
            >
              <FileSpreadsheet className="h-3.5 w-3.5 shrink-0" /> {t('timetable.exportExcel')}
            </a>
            <a
              href={apiUrl(`/api/schedule/runs/${selectedRunId}/export/csv`)}
              className="mono-btn-secondary text-xs px-3 py-2"
            >
              <Download className="h-3.5 w-3.5 shrink-0" /> {t('timetable.exportCsv')}
            </a>
          </div>
        )}
      </div>

      {/* Controls */}
      <div className="mono-card flex flex-col gap-3 p-4 md:flex-row md:flex-wrap md:items-center">
        <div className="flex items-center gap-2 w-full md:w-auto">
          <select
            value={selectedRunId ?? ''}
            onChange={(e) => setSelectedRunId(Number(e.target.value))}
            className="mono-input w-full md:max-w-xs"
          >
            {runs.map((r) => (
              <option key={r.id} value={r.id}>
                รอบที่ #{r.id} — ภาค {r.semester}/{r.academic_year} • {formatRunStatusLabel(r.status)}
              </option>
            ))}
          </select>
          {selectedRunId && (
            <button
              onClick={async () => {
                if (!window.confirm(`ต้องการลบรอบการจัดตาราง #${selectedRunId} หรือไม่?`)) return
                try {
                  await apiFetch(`/api/schedule/runs/${selectedRunId}`, { method: 'DELETE' })
                  const remaining = runs.filter((r) => r.id !== selectedRunId)
                  setRuns(remaining)
                  setSelectedRunId(remaining.length > 0 ? remaining[0].id : null)
                  if (remaining.length === 0) setBlocks([])
                  notify('success', 'ลบรอบตารางสอนแล้ว', `ลบรอบที่ #${selectedRunId} เรียบร้อย`)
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

        <div className="grid grid-cols-3 rounded-lg border border-zinc-200 p-0.5 dark:border-zinc-800 md:inline-flex">
          {(['group', 'teacher', 'room'] as const).map((vt) => (
            <button
              key={vt}
              onClick={() => setViewType(vt)}
              className={`rounded-md px-3 py-1.5 text-xs font-medium transition ${
                viewType === vt
                  ? 'bg-zinc-900 text-white dark:bg-white dark:text-zinc-900'
                  : 'text-zinc-600 dark:text-zinc-400'
              }`}
            >
              {vt === 'group' ? t('timetable.viewGroup') : vt === 'teacher' ? t('timetable.viewTeacher') : t('timetable.viewRoom')}
            </button>
          ))}
        </div>

        <select
          value={selectedTarget}
          onChange={(e) => setSelectedTarget(e.target.value)}
          className="mono-input w-full md:max-w-xs"
        >
          {targets.map(([id, label]) => (
            <option key={id} value={id}>
              {label}
            </option>
          ))}
        </select>

        <div className="inline-flex rounded-lg border border-zinc-200 p-0.5 dark:border-zinc-800 md:ml-auto">
          <button
            onClick={() => setLayoutMode('cards')}
            className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-medium ${
              layoutMode === 'cards' ? 'bg-zinc-900 text-white dark:bg-white dark:text-zinc-900' : 'text-zinc-600 dark:text-zinc-400'
            }`}
            title="มุมมองการ์ด (เหมาะกับมือถือ)"
          >
            <CalendarDays className="h-3.5 w-3.5" /> การ์ด
          </button>
          <button
            onClick={() => setLayoutMode('grid')}
            className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-medium ${
              layoutMode === 'grid' ? 'bg-zinc-900 text-white dark:bg-white dark:text-zinc-900' : 'text-zinc-600 dark:text-zinc-400'
            }`}
            title="มุมมองตารางรายสัปดาห์"
          >
            <LayoutGrid className="h-3.5 w-3.5" /> ตาราง
          </button>
        </div>
      </div>

      {/* Legend */}
      <div className="flex flex-wrap gap-1.5 text-[11px]">
        {Object.entries(BLOCK_COLORS).map(([cat, cls]) => (
          <span key={cat} className={`rounded-md border px-2 py-0.5 font-medium ${cls}`}>
            {formatCategory(cat)}
          </span>
        ))}
      </div>

      {/* MOBILE / CARD VIEW (Day-by-day tabs + readable cards + tap-to-move) */}
      <div className={cardsVisibilityClass}>
        <div className="mb-3 flex gap-1.5 overflow-x-auto pb-1">
          {days.map((dName, idx) => {
            const count = filteredBlocks.filter((b) => b.day_index === idx).length
            return (
              <button
                key={dName}
                onClick={() => setMobileDayIdx(idx)}
                className={`shrink-0 rounded-lg border px-3.5 py-2 text-xs font-semibold transition ${
                  mobileDayIdx === idx
                    ? 'border-zinc-900 bg-zinc-900 text-white dark:border-white dark:bg-white dark:text-zinc-900'
                    : 'border-zinc-200 bg-white text-zinc-700 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300'
                }`}
              >
                {dName} ({count})
              </button>
            )
          })}
        </div>

        <div className="space-y-2.5">
          {filteredBlocks
            .filter((b) => b.day_index === mobileDayIdx)
            .sort((a, b) => a.start_hour - b.start_hour)
            .map((blk) => {
              const colorCls =
                BLOCK_COLORS[blk.category] ||
                'border-zinc-300 bg-zinc-100 dark:border-zinc-700 dark:bg-zinc-800'
              return (
                <div key={blk.id} className={`rounded-xl border p-3.5 shadow-sm ${colorCls}`}>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="text-xs font-bold opacity-80">
                        {blk.start_hour.toString().padStart(2, '0')}:00 – {(blk.start_hour + blk.duration).toString().padStart(2, '0')}:00 ({blk.duration} ชม. • {blk.block_type})
                      </div>
                      <div className="mt-1 text-sm font-bold">
                        {blk.plan_course_code} {blk.course_name}
                      </div>
                    </div>
                    <button
                      onClick={() => {
                        setMoveModalBlock(blk)
                        setMoveDay(blk.day_index)
                        setMoveHour(blk.start_hour)
                      }}
                      className="rounded-lg border border-black/15 bg-white/70 px-2.5 py-1 text-xs font-medium hover:bg-white dark:border-white/20 dark:bg-black/30"
                    >
                      <ArrowRightLeft className="inline h-3 w-3 mr-1" /> ย้าย
                    </button>
                  </div>
                  <div className="mt-2 grid grid-cols-1 gap-1 text-xs opacity-90 sm:grid-cols-3">
                    {viewType !== 'teacher' && <div>ครู: {blk.teacher_name}</div>}
                    {viewType !== 'group' && <div>กลุ่ม: {blk.group_label ? `${blk.group_label} (${blk.group_id})` : blk.group_id}</div>}
                    {viewType !== 'room' && (
                      <div>
                        ห้อง: {blk.room_id} ({blk.building})
                      </div>
                    )}
                  </div>
                </div>
              )
            })}
          {filteredBlocks.filter((b) => b.day_index === mobileDayIdx).length === 0 && (
            <div className="mono-card p-6 text-center text-sm text-zinc-500">ไม่มีคาบเรียนในวัน{days[mobileDayIdx]}</div>
          )}
        </div>
      </div>

      {/* DESKTOP / WEEKLY GRID VIEW */}
      <div className={`${gridVisibilityClass} mono-card overflow-x-auto`}>
        <table className="w-full min-w-[920px] border-collapse text-xs">
          <thead>
            <tr className="bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-900">
              <th className="w-24 border border-zinc-700 px-2 py-2.5 text-center dark:border-zinc-300">วัน / เวลา</th>
              {hours.map((h) => {
                const isLunch = h >= lunchStart && h < lunchEnd
                return (
                  <th key={h} className="border border-zinc-700 px-2 py-2.5 text-center dark:border-zinc-300">
                    <div>
                      {h.toString().padStart(2, '0')}:00-{(h + 1).toString().padStart(2, '0')}:00
                    </div>
                    {isLunch && <div className="text-[10px] opacity-75">({t('timetable.lunch')})</div>}
                  </th>
                )
              })}
            </tr>
          </thead>
          <tbody>
            {days.map((dName, dIdx) => {
              const dayBlocks = filteredBlocks.filter((b) => b.day_index === dIdx)
              const coveredHours = new Set<number>()
              dayBlocks.forEach((b) => {
                for (let x = b.start_hour; x < b.start_hour + b.duration; x++) {
                  coveredHours.add(x)
                }
              })

              return (
                <tr key={dName} className="h-24">
                  <td className="border border-zinc-200 bg-zinc-50 px-2 py-2 text-center font-bold dark:border-zinc-800 dark:bg-zinc-900">
                    {dName}
                  </td>
                  {hours.map((h) => {
                    const isLunch = h >= lunchStart && h < lunchEnd
                    const startingBlock = dayBlocks.find((b) => b.start_hour === h)

                    if (startingBlock) {
                      const colorCls =
                        BLOCK_COLORS[startingBlock.category] ||
                        'border-zinc-300 bg-zinc-100 dark:border-zinc-700 dark:bg-zinc-800'
                      return (
                        <td
                          key={h}
                          colSpan={startingBlock.duration}
                          className="border border-zinc-200 p-1 align-top dark:border-zinc-800"
                        >
                          <div
                            draggable
                            onDragStart={() => setDraggingBlock(startingBlock)}
                            className={`flex h-full min-h-[82px] cursor-grab flex-col justify-between rounded-lg border p-2 shadow-sm transition hover:ring-2 hover:ring-zinc-900 dark:hover:ring-white ${colorCls}`}
                          >
                            <div className="flex items-start justify-between gap-1">
                              <div className="font-bold leading-tight">
                                {startingBlock.plan_course_code} {startingBlock.course_name}
                              </div>
                              <GripVertical className="h-3.5 w-3.5 shrink-0 opacity-40" />
                            </div>
                            <div className="mt-1 space-y-0.5 text-[11px] opacity-90">
                              {viewType !== 'teacher' && <div>ครู: {startingBlock.teacher_name}</div>}
                              {viewType !== 'group' && (
                                <div>
                                  กลุ่ม: {startingBlock.group_label ? `${startingBlock.group_label} (${startingBlock.group_id})` : startingBlock.group_id}
                                </div>
                              )}
                              {viewType !== 'room' && (
                                <div>
                                  ห้อง: {startingBlock.room_id} ({startingBlock.building})
                                </div>
                              )}
                              <div className="text-[10px] font-semibold uppercase opacity-70">
                                {startingBlock.block_type} • {startingBlock.duration} ชม.
                              </div>
                            </div>
                          </div>
                        </td>
                      )
                    }

                    if (coveredHours.has(h)) return null

                    return (
                      <td
                        key={h}
                        onDragOver={(e) => {
                          if (!isLunch) e.preventDefault()
                        }}
                        onDrop={() => {
                          if (!isLunch) handleDropCell(dIdx, h)
                        }}
                        className={`border border-zinc-200 p-1 text-center dark:border-zinc-800 ${
                          isLunch
                            ? 'bg-zinc-100 text-[10px] text-zinc-400 dark:bg-zinc-900/80'
                            : 'hover:bg-zinc-50 dark:hover:bg-zinc-900/40'
                        }`}
                      >
                        {isLunch ? t('timetable.lunch') : ''}
                      </td>
                    )
                  })}
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>

      {/* Tap-to-move Modal (Touch/Mobile friendly) */}
      {moveModalBlock && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="mono-card w-full max-w-sm p-5 space-y-4">
            <div className="flex items-center justify-between">
              <div className="font-bold text-sm">ย้ายคาบเรียน ({moveModalBlock.duration} ชม.)</div>
              <button onClick={() => setMoveModalBlock(null)} className="p-1">
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="text-xs text-zinc-600 dark:text-zinc-300">
              {moveModalBlock.plan_course_code} {moveModalBlock.course_name}
            </div>
            <div className="space-y-3 text-sm">
              <div>
                <label className="block text-xs font-medium mb-1">วันใหม่</label>
                <select value={moveDay} onChange={(e) => setMoveDay(Number(e.target.value))} className="mono-input">
                  {days.map((d, i) => (
                    <option key={d} value={i}>
                      {d}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">เวลาเริ่มต้นใหม่</label>
                <select value={moveHour} onChange={(e) => setMoveHour(Number(e.target.value))} className="mono-input">
                  {teachableHours.map((h) => (
                    <option key={h} value={h}>
                      {h.toString().padStart(2, '0')}:00 – {(h + moveModalBlock.duration).toString().padStart(2, '0')}:00
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button onClick={() => setMoveModalBlock(null)} className="mono-btn-secondary">
                {t('common.cancel')}
              </button>
              <button
                onClick={async () => {
                  const ok = await executeMove(moveModalBlock, moveDay, moveHour)
                  if (ok) setMoveModalBlock(null)
                }}
                className="mono-btn-primary"
              >
                ยืนยันย้ายคาบ
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
