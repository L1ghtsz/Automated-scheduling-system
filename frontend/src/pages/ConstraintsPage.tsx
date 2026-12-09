import React, { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Save } from 'lucide-react'
import { apiFetch } from '../api/client'
import { useNotifications } from '../contexts/NotificationContext'

export interface SystemSettings {
  days: string[]
  start_hour: number
  end_hour: number
  lunch_start_hour: number
  lunch_end_hour: number
  default_max_teacher_hours: number
  practice_6hr_split: string
  allow_merge_activity_groups: boolean
  activity_day: string
  activity_start_hour: number
  activity_end_hour: number
  solver_time_limit_sec: number
  weight_building_change: number
  weight_student_gaps: number
  weight_teacher_balance: number
  weight_repeat_day: number
  weight_theory_practice_adjacent: number
}

export const ConstraintsPage: React.FC = () => {
  const { t } = useTranslation()
  const { notify } = useNotifications()
  const [cfg, setCfg] = useState<SystemSettings | null>(null)

  useEffect(() => {
    apiFetch<SystemSettings>('/api/settings').then(setCfg).catch(() => {})
  }, [])

  const handleSave = async () => {
    if (!cfg) return
    try {
      const updated = await apiFetch<SystemSettings>('/api/settings', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(cfg),
      })
      setCfg(updated)
      notify('success', 'บันทึกเงื่อนไขแล้ว', 'ระบบจะใช้ค่าน้ำหนักและกฎใหม่ในการจัดตารางครั้งถัดไป')
    } catch (e: any) {
      notify('error', 'บันทึกไม่สำเร็จ', e.message)
    }
  }

  if (!cfg) return <div className="p-6 text-sm text-zinc-500">{t('common.loading')}</div>

  const weightRows: { key: keyof SystemSettings; label: string }[] = [
    { key: 'weight_building_change', label: t('constraints.wBuilding') },
    { key: 'weight_student_gaps', label: t('constraints.wGaps') },
    { key: 'weight_teacher_balance', label: t('constraints.wBalance') },
    { key: 'weight_repeat_day', label: t('constraints.wRepeat') },
    { key: 'weight_theory_practice_adjacent', label: t('constraints.wAdjacent') },
  ]

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-bold">{t('constraints.title')}</h2>
        <button onClick={handleSave} className="mono-btn-primary">
          <Save className="h-4 w-4" /> {t('common.save')}
        </button>
      </div>

      {/* Hard constraints & options */}
      <div className="mono-card p-5 space-y-4">
        <h3 className="text-base font-semibold">{t('constraints.hardSummaryTitle')}</h3>
        <ul className="list-disc space-y-1 pl-5 text-xs text-zinc-600 dark:text-zinc-400">
          <li>1. ครู ห้องเรียน และกลุ่มเรียน ห้ามมีคาบซ้อนทับกัน</li>
          <li>2. ครูต้องสอนตรงรายวิชาและแผนของกลุ่ม และใช้ครูคนเดียวตลอดสัปดาห์</li>
          <li>3. ห้องต้องอยู่ในรายการที่ใช้ได้ของวิชา และความจุไม่น้อยกว่าจำนวนผู้เรียน</li>
          <li>4. ปฏิบัติ &gt;= 3 ชม. จัดบล็อกละ 3–4 ชม., ปฏิบัติ 1–2 ชม. จัดบล็อกเดียว, ห้ามคร่อมพักเที่ยง</li>
          <li>5. กิจกรรมเสริมหลักสูตรจัดเฉพาะวันพุธ 14:00–16:00 ใช้รหัสพื้นที่กิจกรรมของกลุ่ม</li>
          <li>6. ครูสอนไม่เกินชั่วโมงสูงสุด และไม่สอนในเวลาที่ไม่ว่าง</li>
        </ul>

        <div className="grid grid-cols-1 gap-4 pt-2 md:grid-cols-3">
          <div>
            <label className="block text-xs font-medium mb-1">{t('constraints.practiceSplit')}</label>
            <select
              value={cfg.practice_6hr_split}
              onChange={(e) => setCfg({ ...cfg, practice_6hr_split: e.target.value })}
              className="mono-input"
            >
              <option value="3+3">{t('constraints.split33')}</option>
              <option value="6">{t('constraints.split6')}</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium mb-1">{t('constraints.timeLimit')}</label>
            <input
              type="number"
              min={5}
              max={600}
              value={cfg.solver_time_limit_sec}
              onChange={(e) => setCfg({ ...cfg, solver_time_limit_sec: Number(e.target.value) })}
              className="mono-input"
            />
          </div>

          <div className="flex items-end pb-2">
            <label className="flex cursor-pointer items-center gap-2 text-xs font-medium">
              <input
                type="checkbox"
                checked={cfg.allow_merge_activity_groups}
                onChange={(e) => setCfg({ ...cfg, allow_merge_activity_groups: e.target.checked })}
                className="h-4 w-4 accent-zinc-900 dark:accent-white"
              />
              <span>{t('constraints.mergeActivity')}</span>
            </label>
          </div>
        </div>
      </div>

      {/* Soft constraint weights */}
      <div className="mono-card p-5 space-y-4">
        <h3 className="text-base font-semibold">{t('constraints.softTitle')}</h3>
        <div className="space-y-4">
          {weightRows.map((row) => (
            <div key={row.key} className="grid grid-cols-1 items-center gap-3 sm:grid-cols-12">
              <div className="text-sm sm:col-span-6">{row.label}</div>
              <div className="sm:col-span-5">
                <input
                  type="range"
                  min={0}
                  max={50}
                  value={Number(cfg[row.key])}
                  onChange={(e) => setCfg({ ...cfg, [row.key]: Number(e.target.value) })}
                  className="w-full accent-zinc-900 dark:accent-white"
                />
              </div>
              <div className="text-right font-mono text-sm font-semibold sm:col-span-1">
                {String(cfg[row.key])}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
