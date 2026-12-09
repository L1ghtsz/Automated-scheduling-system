import React, { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { apiFetch } from '../api/client'

interface StudentGroup {
  group_id: string
  major: string
  vocational_year: string
  group_no: string
  student_count: number
  plan_sheet: string
  activity_room_id: string
}

export const GroupsPage: React.FC = () => {
  const { t } = useTranslation()
  const [groups, setGroups] = useState<StudentGroup[]>([])

  useEffect(() => {
    apiFetch<StudentGroup[]>('/api/groups').then(setGroups).catch(() => {})
  }, [])

  return (
    <div className="space-y-5">
      <h2 className="text-xl font-bold">{t('groups.title')}</h2>

      {/* Mobile Cards */}
      <div className="space-y-2.5 md:hidden">
        {groups.map((g) => (
          <div key={g.group_id} className="mono-card p-4 space-y-1.5 text-sm">
            <div className="flex items-center justify-between">
              <span className="font-mono font-bold">{g.group_id}</span>
              <span className="rounded bg-zinc-100 px-2 py-0.5 text-xs font-semibold dark:bg-zinc-800">
                {g.student_count} คน
              </span>
            </div>
            <div className="text-xs text-zinc-600 dark:text-zinc-400">
              {g.major} • {g.vocational_year.includes('ปวช') || g.vocational_year.includes('ปวส') ? g.vocational_year : `ปวช.${g.vocational_year}`} (กลุ่ม {g.group_no})
            </div>
            <div className="flex flex-wrap gap-3 text-xs text-zinc-500">
              <span>แผน: {g.plan_sheet}</span>
              <span>พื้นที่กิจกรรม: {g.activity_room_id}</span>
            </div>
          </div>
        ))}
        {groups.length === 0 && (
          <div className="mono-card p-6 text-center text-sm text-zinc-500">{t('common.noData')}</div>
        )}
      </div>

      {/* Desktop Table */}
      <div className="hidden md:block mono-card overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-zinc-200 bg-zinc-50 text-xs dark:border-zinc-800 dark:bg-zinc-900/50">
            <tr>
              <th className="whitespace-nowrap px-4 py-3">รหัสกลุ่มเรียน</th>
              <th className="px-4 py-3">สาขาวิชา</th>
              <th className="whitespace-nowrap px-4 py-3">ระดับ / ชั้นปี</th>
              <th className="whitespace-nowrap px-4 py-3">กลุ่มที่</th>
              <th className="whitespace-nowrap px-4 py-3">จำนวนผู้เรียน (คน)</th>
              <th className="px-4 py-3">แผ่นงานแผนการเรียน</th>
              <th className="px-4 py-3">{t('groups.activityRoom')}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-200 dark:divide-zinc-800">
            {groups.map((g) => (
              <tr key={g.group_id}>
                <td className="whitespace-nowrap px-4 py-2.5 font-mono text-xs font-semibold">{g.group_id}</td>
                <td className="px-4 py-2.5">{g.major}</td>
                <td className="whitespace-nowrap px-4 py-2.5">{g.vocational_year}</td>
                <td className="whitespace-nowrap px-4 py-2.5">{g.group_no}</td>
                <td className="whitespace-nowrap px-4 py-2.5 font-semibold">{g.student_count}</td>
                <td className="px-4 py-2.5 font-mono text-xs">{g.plan_sheet}</td>
                <td className="px-4 py-2.5 font-mono text-xs">{g.activity_room_id}</td>
              </tr>
            ))}
            {groups.length === 0 && (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center text-zinc-500">
                  {t('common.noData')}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
