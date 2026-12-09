import React, { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Save } from 'lucide-react'
import { apiFetch } from '../api/client'
import { useNotifications } from '../contexts/NotificationContext'
import type { SystemSettings } from './ConstraintsPage'

export const SettingsPage: React.FC = () => {
  const { t } = useTranslation()
  const { notify } = useNotifications()
  const [cfg, setCfg] = useState<SystemSettings | null>(null)
  const [applyAll, setApplyAll] = useState(false)
  const [apiBase, setApiBase] = useState(() => localStorage.getItem('api_base_url') || '')

  useEffect(() => {
    apiFetch<SystemSettings>('/api/settings').then(setCfg).catch(() => {})
  }, [])

  const handleSave = async () => {
    localStorage.setItem('api_base_url', apiBase.trim())
    if (!cfg) {
      notify('success', 'บันทึก Backend URL แล้ว', 'รีเฟรชหน้าเพื่อเชื่อมต่อ Backend ใหม่')
      return
    }
    try {
      const updated = await apiFetch<SystemSettings>(
        `/api/settings?apply_max_hours_to_all=${applyAll ? 'true' : 'false'}`,
        {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(cfg),
        }
      )
      setCfg(updated)
      notify('success', 'บันทึกการตั้งค่าระบบแล้ว', 'ค่าคาบเวลาและชั่วโมงสอนถูกอัปเดตเรียบร้อย')
    } catch (e: any) {
      notify('error', 'บันทึกไม่สำเร็จ', e.message)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-bold">{t('settings.title')}</h2>
        <button onClick={handleSave} className="mono-btn-primary">
          <Save className="h-4 w-4" /> {t('common.save')}
        </button>
      </div>

      {cfg && (
        <div className="mono-card p-5 space-y-5">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label className="block text-xs font-medium mb-1">{t('settings.startHour')}</label>
              <input
                type="number"
                value={cfg.start_hour}
                onChange={(e) => setCfg({ ...cfg, start_hour: Number(e.target.value) })}
                className="mono-input"
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">{t('settings.endHour')}</label>
              <input
                type="number"
                value={cfg.end_hour}
                onChange={(e) => setCfg({ ...cfg, end_hour: Number(e.target.value) })}
                className="mono-input"
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">{t('settings.lunchStart')}</label>
              <input
                type="number"
                value={cfg.lunch_start_hour}
                onChange={(e) => setCfg({ ...cfg, lunch_start_hour: Number(e.target.value) })}
                className="mono-input"
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">{t('settings.lunchEnd')}</label>
              <input
                type="number"
                value={cfg.lunch_end_hour}
                onChange={(e) => setCfg({ ...cfg, lunch_end_hour: Number(e.target.value) })}
                className="mono-input"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium mb-1">{t('settings.defaultMaxHours')}</label>
              <input
                type="number"
                value={cfg.default_max_teacher_hours}
                onChange={(e) => setCfg({ ...cfg, default_max_teacher_hours: Number(e.target.value) })}
                className="mono-input"
              />
              <label className="mt-2 flex cursor-pointer items-center gap-2 text-xs">
                <input
                  type="checkbox"
                  checked={applyAll}
                  onChange={(e) => setApplyAll(e.target.checked)}
                  className="accent-zinc-900 dark:accent-white"
                />
                {t('settings.applyAllTeachers')}
              </label>
            </div>
          </div>
        </div>
      )}

      <div className="mono-card p-5 space-y-2">
        <label className="block text-xs font-semibold">{t('settings.apiBaseUrl')}</label>
        <input
          type="url"
          value={apiBase}
          onChange={(e) => setApiBase(e.target.value)}
          placeholder="เช่น https://your-backend.onrender.com (เว้นว่างไว้ถ้าใช้งาน Localhost)"
          className="mono-input"
        />
        <p className="text-xs text-zinc-500">
          หากเปิดเว็บผ่าน GitHub Pages ให้กรอก URL ของ Backend API (FastAPI) ที่ Deploy บน Render/Railway
        </p>
      </div>
    </div>
  )
}
