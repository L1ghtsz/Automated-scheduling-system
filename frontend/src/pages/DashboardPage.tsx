import React, { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { BookOpen, Building2, Calendar, CheckCircle2, Cpu, GraduationCap, Upload, Users, AlertCircle } from 'lucide-react'
import { apiFetch } from '../api/client'
import type { NavKey } from '../components/Sidebar'

interface DashboardSummary {
  teachers_count: number
  courses_count: number
  rooms_count: number
  groups_count: number
  groups_by_year?: Record<string, number>
  study_plans_count: number
  available_terms: { semester: string; academic_year: string }[]
  latest_run: {
    id: number
    semester: string
    academic_year: string
    status: string
    solve_time_sec: number
    hard_constraints_passed: boolean
    created_at: string
  } | null
}

export const DashboardPage: React.FC<{ onNavigate: (k: NavKey) => void }> = ({ onNavigate }) => {
  const { t } = useTranslation()
  const [data, setData] = useState<DashboardSummary | null>(null)

  useEffect(() => {
    apiFetch<DashboardSummary>('/api/dashboard/summary')
      .then(setData)
      .catch(() => {})
  }, [])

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

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold">{t('dashboard.title')}</h2>
        <p className="text-sm text-zinc-500 dark:text-zinc-400">{t('dashboard.subtitle')}</p>
      </div>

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

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="mono-card p-5 lg:col-span-2">
          <div className="text-base font-semibold">{t('dashboard.latestRun')}</div>
          {data?.latest_run ? (
            <div className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-4 text-sm">
              <div>
                <div className="text-xs text-zinc-500">{t('common.semester')} / {t('common.academicYear')}</div>
                <div className="mt-1 font-semibold">
                  {data.latest_run.semester} / {data.latest_run.academic_year}
                </div>
              </div>
              <div>
                <div className="text-xs text-zinc-500">{t('dashboard.status')}</div>
                <div className="mt-1 font-semibold uppercase">{data.latest_run.status}</div>
              </div>
              <div>
                <div className="text-xs text-zinc-500">{t('dashboard.solveTime')}</div>
                <div className="mt-1 font-semibold">{data.latest_run.solve_time_sec} s</div>
              </div>
              <div>
                <div className="text-xs text-zinc-500">{t('dashboard.hardConstraints')}</div>
                <div className="mt-1 flex items-center gap-1.5 font-semibold">
                  {data.latest_run.hard_constraints_passed ? (
                    <>
                      <CheckCircle2 className="h-4 w-4 text-emerald-600" /> PASS
                    </>
                  ) : (
                    <>
                      <AlertCircle className="h-4 w-4 text-red-600" /> FAIL
                    </>
                  )}
                </div>
              </div>
            </div>
          ) : (
            <div className="mt-4 text-sm text-zinc-500">{t('dashboard.noRunYet')}</div>
          )}
        </div>

        <div className="mono-card flex flex-col justify-between gap-2.5 p-5">
          <button onClick={() => onNavigate('import')} className="mono-btn-secondary w-full justify-start">
            <Upload className="h-4 w-4" /> {t('dashboard.goImport')}
          </button>
          <button onClick={() => onNavigate('scheduler')} className="mono-btn-primary w-full justify-start">
            <Cpu className="h-4 w-4" /> {t('dashboard.goScheduler')}
          </button>
          <button onClick={() => onNavigate('timetable')} className="mono-btn-secondary w-full justify-start">
            <Calendar className="h-4 w-4" /> {t('dashboard.goTimetable')}
          </button>
        </div>
      </div>
    </div>
  )
}
