import React, { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Plus, Save, Trash2 } from 'lucide-react'
import { apiFetch } from '../api/client'
import { useNotifications } from '../contexts/NotificationContext'

interface Teacher {
  teacher_id: string
  full_name: string
  department: string
  main_group: string
  teachable_count: number
  max_weekly_hours: number
}

interface UnavailableSlot {
  id: number
  teacher_id: string
  day_of_week: string
  start_time: string
  end_time: string
}

const DAYS = ['จันทร์', 'อังคาร', 'พุธ', 'พฤหัสบดี', 'ศุกร์']

export const TeachersPage: React.FC = () => {
  const { t } = useTranslation()
  const { notify } = useNotifications()
  const [teachers, setTeachers] = useState<Teacher[]>([])
  const [unavails, setUnavails] = useState<UnavailableSlot[]>([])
  const [search, setSearch] = useState('')
  const [hoursDraft, setHoursDraft] = useState<Record<string, number>>({})
  const [newUnavail, setNewUnavail] = useState({
    teacher_id: '',
    day_of_week: 'จันทร์',
    start_time: '08:00',
    end_time: '10:00',
  })

  const load = async () => {
    try {
      const [ts, us] = await Promise.all([
        apiFetch<Teacher[]>('/api/teachers'),
        apiFetch<UnavailableSlot[]>('/api/teachers/unavailable'),
      ])
      setTeachers(ts)
      setUnavails(us)
      const hd: Record<string, number> = {}
      ts.forEach((x) => (hd[x.teacher_id] = x.max_weekly_hours))
      setHoursDraft(hd)
      if (ts.length > 0 && !newUnavail.teacher_id) {
        setNewUnavail((p) => ({ ...p, teacher_id: ts[0].teacher_id }))
      }
    } catch {
      // ignore
    }
  }

  useEffect(() => {
    load()
  }, [])

  const saveMaxHours = async (tid: string) => {
    try {
      await apiFetch(`/api/teachers/${encodeURIComponent(tid)}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ max_weekly_hours: hoursDraft[tid] }),
      })
      notify('success', 'บันทึกแล้ว', `อัปเดตชั่วโมงสอนสูงสุดของ ${tid}`)
      load()
    } catch (e: any) {
      notify('error', 'บันทึกไม่สำเร็จ', e.message)
    }
  }

  const addUnavail = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!newUnavail.teacher_id) return
    try {
      await apiFetch('/api/teachers/unavailable', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(newUnavail),
      })
      notify('success', 'เพิ่มเวลาไม่ว่างแล้ว', `${newUnavail.teacher_id} (${newUnavail.day_of_week})`)
      load()
    } catch (err: any) {
      notify('error', 'เพิ่มไม่สำเร็จ', err.message)
    }
  }

  const deleteUnavail = async (id: number) => {
    await apiFetch(`/api/teachers/unavailable/${id}`, { method: 'DELETE' })
    load()
  }

  const filtered = teachers.filter(
    (x) =>
      x.teacher_id.toLowerCase().includes(search.toLowerCase()) ||
      x.full_name.toLowerCase().includes(search.toLowerCase()) ||
      x.department.toLowerCase().includes(search.toLowerCase())
  )

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-xl font-bold">{t('teachers.title')}</h2>
        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder={t('common.search')}
          className="mono-input max-w-xs"
        />
      </div>

      {/* Mobile Cards */}
      <div className="space-y-2.5 md:hidden">
        {filtered.map((item) => (
          <div key={item.teacher_id} className="mono-card p-4 space-y-2.5 text-sm">
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="font-mono text-xs text-zinc-500">{item.teacher_id}</div>
                <div className="font-semibold">{item.full_name}</div>
                <div className="text-xs text-zinc-500">
                  {item.department} • สอนได้ {item.teachable_count} วิชา
                </div>
              </div>
            </div>
            <div className="flex items-center gap-2 pt-1">
              <span className="text-xs text-zinc-500 shrink-0">{t('teachers.maxHours')}:</span>
              <input
                type="number"
                min={0}
                max={45}
                value={hoursDraft[item.teacher_id] ?? item.max_weekly_hours}
                onChange={(e) =>
                  setHoursDraft((p) => ({ ...p, [item.teacher_id]: Number(e.target.value) }))
                }
                className="mono-input w-20 py-1 text-center"
              />
              <button
                onClick={() => saveMaxHours(item.teacher_id)}
                className="mono-btn-secondary ml-auto px-3 py-1 text-xs"
              >
                <Save className="h-3.5 w-3.5" /> {t('common.save')}
              </button>
            </div>
          </div>
        ))}
        {filtered.length === 0 && (
          <div className="mono-card p-6 text-center text-sm text-zinc-500">{t('common.noData')}</div>
        )}
      </div>

      {/* Desktop Table */}
      <div className="hidden md:block mono-card overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-zinc-200 bg-zinc-50 text-xs dark:border-zinc-800 dark:bg-zinc-900/50">
            <tr>
              <th className="px-4 py-3">รหัสครู</th>
              <th className="px-4 py-3">ชื่อ–นามสกุล</th>
              <th className="px-4 py-3">แผนกวิชา</th>
              <th className="px-4 py-3">วิชาที่สอนได้</th>
              <th className="px-4 py-3">{t('teachers.maxHours')}</th>
              <th className="px-4 py-3 text-right">{t('common.actions')}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-200 dark:divide-zinc-800">
            {filtered.map((item) => (
              <tr key={item.teacher_id}>
                <td className="px-4 py-2.5 font-mono text-xs">{item.teacher_id}</td>
                <td className="px-4 py-2.5 font-medium">{item.full_name}</td>
                <td className="px-4 py-2.5">{item.department}</td>
                <td className="px-4 py-2.5">{item.teachable_count}</td>
                <td className="px-4 py-2.5 w-36">
                  <input
                    type="number"
                    min={0}
                    max={45}
                    value={hoursDraft[item.teacher_id] ?? item.max_weekly_hours}
                    onChange={(e) =>
                      setHoursDraft((p) => ({ ...p, [item.teacher_id]: Number(e.target.value) }))
                    }
                    className="mono-input py-1 text-center"
                  />
                </td>
                <td className="px-4 py-2.5 text-right">
                  <button
                    onClick={() => saveMaxHours(item.teacher_id)}
                    className="mono-btn-secondary px-2.5 py-1 text-xs"
                  >
                    <Save className="h-3.5 w-3.5" /> {t('common.save')}
                  </button>
                </td>
              </tr>
            ))}
            {filtered.length === 0 && (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-zinc-500">
                  {t('common.noData')}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {/* Unavailable Slots */}
      <div className="mono-card p-5 space-y-4">
        <h3 className="text-base font-semibold">{t('teachers.unavailableTitle')}</h3>
        <form onSubmit={addUnavail} className="grid grid-cols-1 gap-3 sm:grid-cols-5">
          <select
            value={newUnavail.teacher_id}
            onChange={(e) => setNewUnavail((p) => ({ ...p, teacher_id: e.target.value }))}
            className="mono-input"
          >
            {teachers.map((x) => (
              <option key={x.teacher_id} value={x.teacher_id}>
                {x.teacher_id} — {x.full_name}
              </option>
            ))}
          </select>
          <select
            value={newUnavail.day_of_week}
            onChange={(e) => setNewUnavail((p) => ({ ...p, day_of_week: e.target.value }))}
            className="mono-input"
          >
            {DAYS.map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </select>
          <input
            type="text"
            value={newUnavail.start_time}
            onChange={(e) => setNewUnavail((p) => ({ ...p, start_time: e.target.value }))}
            placeholder="08:00"
            className="mono-input"
          />
          <input
            type="text"
            value={newUnavail.end_time}
            onChange={(e) => setNewUnavail((p) => ({ ...p, end_time: e.target.value }))}
            placeholder="12:00"
            className="mono-input"
          />
          <button type="submit" className="mono-btn-primary">
            <Plus className="h-4 w-4" /> {t('common.add')}
          </button>
        </form>

        <div className="divide-y divide-zinc-200 dark:divide-zinc-800 text-sm">
          {unavails.map((u) => (
            <div key={u.id} className="flex items-center justify-between py-2">
              <div>
                <span className="font-mono text-xs mr-2">{u.teacher_id}</span>
                <span className="font-medium">{u.day_of_week}</span>
                <span className="ml-2 text-zinc-500">
                  {u.start_time} - {u.end_time}
                </span>
              </div>
              <button onClick={() => deleteUnavail(u.id)} className="text-red-600 hover:text-red-700 p-1">
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
