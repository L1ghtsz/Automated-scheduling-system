import React, { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { apiFetch } from '../api/client'
import { formatCategory } from '../utils/category'

interface Course {
  course_key: string
  plan_course_code: string
  course_name: string
  category: string
  theory_hours: number
  practice_hours: number
  credits: number
  source_sheets: string[]
}

interface StudyPlan {
  id: number
  plan_sheet: string
  major: string
  vocational_year: string
  semester: string
  academic_year: string
  course_key: string
  plan_course_code: string
  course_name: string
  category: string
  theory_hours: number
  practice_hours: number
  credits: number
}

export const CATEGORY_BADGE: Record<string, string> = {
  สมรรถนะแกนกลาง: 'bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-200',
  สมรรถนะวิชาชีพพื้นฐาน: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200',
  สมรรถนะวิชาชีพเฉพาะ: 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-200',
  กิจกรรมเสริมหลักสูตร: 'bg-purple-100 text-purple-800 dark:bg-purple-950 dark:text-purple-200',
}

export const CoursesPlansPage: React.FC = () => {
  const { t } = useTranslation()
  const [tab, setTab] = useState<'courses' | 'plans'>('courses')
  const [courses, setCourses] = useState<Course[]>([])
  const [plans, setPlans] = useState<StudyPlan[]>([])
  const [search, setSearch] = useState('')
  const [planFilter, setPlanFilter] = useState('')
  const [termFilter, setTermFilter] = useState('')

  useEffect(() => {
    apiFetch<Course[]>('/api/courses').then(setCourses).catch(() => {})
    apiFetch<StudyPlan[]>('/api/study-plans').then(setPlans).catch(() => {})
  }, [])

  const uniqueSheets = Array.from(new Set(plans.map((p) => p.plan_sheet)))
  const uniqueTerms = Array.from(new Set(plans.map((p) => `${p.semester}/${p.academic_year}`)))

  const filteredCourses = courses.filter(
    (c) =>
      c.course_key.toLowerCase().includes(search.toLowerCase()) ||
      c.course_name.toLowerCase().includes(search.toLowerCase()) ||
      c.plan_course_code.toLowerCase().includes(search.toLowerCase())
  )

  const filteredPlans = plans.filter(
    (p) =>
      (!planFilter || p.plan_sheet === planFilter) &&
      (!termFilter || `${p.semester}/${p.academic_year}` === termFilter) &&
      (p.course_name.toLowerCase().includes(search.toLowerCase()) ||
        p.plan_course_code.toLowerCase().includes(search.toLowerCase()))
  )

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <h2 className="text-xl font-bold">{t('courses.title')}</h2>
        <div className="grid grid-cols-2 gap-2 sm:flex sm:items-center">
          <button
            onClick={() => setTab('courses')}
            className={tab === 'courses' ? 'mono-btn-primary text-xs sm:text-sm' : 'mono-btn-secondary text-xs sm:text-sm'}
          >
            {t('courses.tabCourses')} ({courses.length})
          </button>
          <button
            onClick={() => setTab('plans')}
            className={tab === 'plans' ? 'mono-btn-primary text-xs sm:text-sm' : 'mono-btn-secondary text-xs sm:text-sm'}
          >
            {t('courses.tabPlans')} ({plans.length})
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:flex sm:flex-wrap">
        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder={t('common.search')}
          className="mono-input sm:max-w-xs"
        />
        {tab === 'plans' && (
          <>
            <select value={termFilter} onChange={(e) => setTermFilter(e.target.value)} className="mono-input sm:max-w-xs">
              <option value="">ทุกภาคเรียน / ปีการศึกษา</option>
              {uniqueTerms.map((tm) => (
                <option key={tm} value={tm}>
                  ภาคเรียน {tm}
                </option>
              ))}
            </select>
            <select value={planFilter} onChange={(e) => setPlanFilter(e.target.value)} className="mono-input sm:max-w-xs">
              <option value="">ทุกแผ่นงานแผนการเรียน</option>
              {uniqueSheets.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </>
        )}
      </div>

      {tab === 'courses' ? (
        <>
          {/* Mobile Cards */}
          <div className="space-y-2.5 md:hidden">
            {filteredCourses.map((c) => (
              <div key={c.course_key} className="mono-card p-4 space-y-2 text-sm">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="font-mono text-xs text-zinc-500">
                      {c.plan_course_code} ({c.course_key})
                    </div>
                    <div className="font-semibold">{c.course_name}</div>
                  </div>
                  <span className="whitespace-nowrap font-mono text-xs font-semibold">
                    {c.theory_hours}-{c.practice_hours}-{c.credits}
                  </span>
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <span
                    className={`inline-block whitespace-nowrap rounded-full px-2.5 py-0.5 font-medium ${
                      CATEGORY_BADGE[c.category] || 'bg-zinc-100 text-zinc-800'
                    }`}
                  >
                    {formatCategory(c.category)}
                  </span>
                  {c.source_sheets.length > 0 && (
                    <span className="text-zinc-500">แผน: {c.source_sheets.join(', ')}</span>
                  )}
                </div>
              </div>
            ))}
          </div>

          {/* Desktop Table */}
          <div className="hidden md:block mono-card overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-zinc-200 bg-zinc-50 text-xs dark:border-zinc-800 dark:bg-zinc-900/50">
                <tr>
                  <th className="whitespace-nowrap px-4 py-3">คีย์รายวิชา</th>
                  <th className="whitespace-nowrap px-4 py-3">รหัสวิชา</th>
                  <th className="px-4 py-3">ชื่อรายวิชา</th>
                  <th className="whitespace-nowrap px-4 py-3">หมวดวิชา</th>
                  <th className="whitespace-nowrap px-4 py-3">ท-ป-น</th>
                  <th className="px-4 py-3">แผ่นงานต้นทาง</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-200 dark:divide-zinc-800">
                {filteredCourses.map((c) => (
                  <tr key={c.course_key}>
                    <td className="whitespace-nowrap px-4 py-2.5 font-mono text-xs">{c.course_key}</td>
                    <td className="whitespace-nowrap px-4 py-2.5 font-mono text-xs">{c.plan_course_code}</td>
                    <td className="px-4 py-2.5 font-medium">{c.course_name}</td>
                    <td className="whitespace-nowrap px-4 py-2.5">
                      <span
                        className={`inline-block whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-medium ${
                          CATEGORY_BADGE[c.category] || 'bg-zinc-100 text-zinc-800'
                        }`}
                      >
                        {formatCategory(c.category)}
                      </span>
                    </td>
                    <td className="whitespace-nowrap px-4 py-2.5 font-mono text-xs">
                      {c.theory_hours}-{c.practice_hours}-{c.credits}
                    </td>
                    <td className="px-4 py-2.5 text-xs text-zinc-500">{c.source_sheets.join(', ')}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      ) : (
        <>
          {/* Mobile Cards */}
          <div className="space-y-2.5 md:hidden">
            {filteredPlans.map((p) => (
              <div key={p.id} className="mono-card p-4 space-y-2 text-sm">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="font-mono text-xs text-zinc-500">
                      {p.plan_sheet} • {p.plan_course_code}
                    </div>
                    <div className="font-semibold">{p.course_name}</div>
                  </div>
                  <span className="whitespace-nowrap font-mono text-xs font-semibold">
                    {p.theory_hours}-{p.practice_hours}-{p.credits}
                  </span>
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <span
                    className={`inline-block whitespace-nowrap rounded-full px-2 py-0.5 ${
                      CATEGORY_BADGE[p.category] || 'bg-zinc-100 text-zinc-800'
                    }`}
                  >
                    {formatCategory(p.category)}
                  </span>
                  <span className="text-zinc-500">
                    {p.major} ({p.vocational_year}) • ภาค {p.semester}/{p.academic_year}
                  </span>
                </div>
              </div>
            ))}
          </div>

          {/* Desktop Table */}
          <div className="hidden md:block mono-card overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-zinc-200 bg-zinc-50 text-xs dark:border-zinc-800 dark:bg-zinc-900/50">
                <tr>
                  <th className="whitespace-nowrap px-4 py-3">แผ่นงานแผน</th>
                  <th className="px-4 py-3">สาขา / ชั้นปี</th>
                  <th className="whitespace-nowrap px-4 py-3">ภาค/ปี</th>
                  <th className="whitespace-nowrap px-4 py-3">รหัสวิชา</th>
                  <th className="px-4 py-3">รายวิชา</th>
                  <th className="whitespace-nowrap px-4 py-3">หมวดวิชา</th>
                  <th className="whitespace-nowrap px-4 py-3">ท-ป-น</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-200 dark:divide-zinc-800">
                {filteredPlans.map((p) => (
                  <tr key={p.id}>
                    <td className="whitespace-nowrap px-4 py-2.5 font-medium">{p.plan_sheet}</td>
                    <td className="px-4 py-2.5 text-xs">
                      {p.major} ({p.vocational_year})
                    </td>
                    <td className="whitespace-nowrap px-4 py-2.5 text-xs">
                      {p.semester}/{p.academic_year}
                    </td>
                    <td className="whitespace-nowrap px-4 py-2.5 font-mono text-xs">{p.plan_course_code}</td>
                    <td className="px-4 py-2.5">{p.course_name}</td>
                    <td className="whitespace-nowrap px-4 py-2.5">
                      <span
                        className={`inline-block whitespace-nowrap rounded-full px-2 py-0.5 text-xs ${
                          CATEGORY_BADGE[p.category] || 'bg-zinc-100 text-zinc-800'
                        }`}
                      >
                        {formatCategory(p.category)}
                      </span>
                    </td>
                    <td className="whitespace-nowrap px-4 py-2.5 font-mono text-xs">
                      {p.theory_hours}-{p.practice_hours}-{p.credits}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  )
}
