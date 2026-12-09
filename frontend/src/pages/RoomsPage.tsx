import React, { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { apiFetch } from '../api/client'

interface Room {
  room_id: string
  room_name: string
  caretaker_dept: string
  building: string
  room_type: string
  capacity: number
  equipment: string
}

export const RoomsPage: React.FC = () => {
  const { t } = useTranslation()
  const [rooms, setRooms] = useState<Room[]>([])
  const [typeFilter, setTypeFilter] = useState('')
  const [bldgFilter, setBldgFilter] = useState('')
  const [search, setSearch] = useState('')

  useEffect(() => {
    apiFetch<Room[]>('/api/rooms').then(setRooms).catch(() => {})
  }, [])

  // Dynamic room types & buildings read from DB (never hardcoded)
  const roomTypes = Array.from(new Set(rooms.map((r) => r.room_type).filter(Boolean)))
  const buildings = Array.from(new Set(rooms.map((r) => r.building).filter(Boolean)))

  const filtered = rooms.filter(
    (r) =>
      (!typeFilter || r.room_type === typeFilter) &&
      (!bldgFilter || r.building === bldgFilter) &&
      (r.room_id.toLowerCase().includes(search.toLowerCase()) ||
        r.room_name.toLowerCase().includes(search.toLowerCase()))
  )

  return (
    <div className="space-y-5">
      <h2 className="text-xl font-bold">{t('rooms.title')}</h2>

      <div className="grid grid-cols-1 gap-3 sm:flex sm:flex-wrap">
        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder={t('common.search')}
          className="mono-input sm:max-w-xs"
        />
        <select value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)} className="mono-input sm:max-w-xs">
          <option value="">{t('rooms.allTypes')}</option>
          {roomTypes.map((rt) => (
            <option key={rt} value={rt}>
              {rt}
            </option>
          ))}
        </select>
        <select value={bldgFilter} onChange={(e) => setBldgFilter(e.target.value)} className="mono-input sm:max-w-xs">
          <option value="">{t('rooms.allBuildings')}</option>
          {buildings.map((b) => (
            <option key={b} value={b}>
              {b}
            </option>
          ))}
        </select>
      </div>

      {/* Mobile Cards */}
      <div className="space-y-2.5 md:hidden">
        {filtered.map((r) => (
          <div key={r.room_id} className="mono-card p-4 space-y-2 text-sm">
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="font-mono text-xs text-zinc-500">{r.room_id}</div>
                <div className="font-semibold">{r.room_name}</div>
              </div>
              <span className="whitespace-nowrap rounded border border-zinc-300 px-2 py-0.5 text-xs dark:border-zinc-700">
                {r.room_type}
              </span>
            </div>
            <div className="grid grid-cols-2 gap-1 text-xs text-zinc-600 dark:text-zinc-400">
              <div>อาคาร: {r.building}</div>
              <div>ความจุ: <strong className="text-zinc-900 dark:text-white">{r.capacity} คน</strong></div>
              {r.caretaker_dept && <div className="col-span-2">ผู้ดูแล: {r.caretaker_dept}</div>}
              {r.equipment && <div className="col-span-2 opacity-80">อุปกรณ์: {r.equipment}</div>}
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
              <th className="whitespace-nowrap px-4 py-3">รหัสห้อง</th>
              <th className="px-4 py-3">ชื่อห้องหรือพื้นที่</th>
              <th className="px-4 py-3">อาคารหรือพื้นที่</th>
              <th className="whitespace-nowrap px-4 py-3">ประเภทห้อง</th>
              <th className="whitespace-nowrap px-4 py-3">ความจุ (คน)</th>
              <th className="px-4 py-3">แผนกผู้ดูแล</th>
              <th className="px-4 py-3">อุปกรณ์/ลักษณะ</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-200 dark:divide-zinc-800">
            {filtered.map((r) => (
              <tr key={r.room_id}>
                <td className="whitespace-nowrap px-4 py-2.5 font-mono text-xs">{r.room_id}</td>
                <td className="px-4 py-2.5 font-medium">{r.room_name}</td>
                <td className="px-4 py-2.5">{r.building}</td>
                <td className="whitespace-nowrap px-4 py-2.5">
                  <span className="whitespace-nowrap rounded border border-zinc-300 px-2 py-0.5 text-xs dark:border-zinc-700">
                    {r.room_type}
                  </span>
                </td>
                <td className="whitespace-nowrap px-4 py-2.5 font-semibold">{r.capacity}</td>
                <td className="px-4 py-2.5 text-xs">{r.caretaker_dept}</td>
                <td className="px-4 py-2.5 text-xs text-zinc-500">{r.equipment}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
