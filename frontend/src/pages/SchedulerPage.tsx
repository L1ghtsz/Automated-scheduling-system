import React, { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { CheckCircle2, Cpu, Play, ShieldCheck, XCircle } from 'lucide-react'
import { apiFetch } from '../api/client'
import { useNotifications } from '../contexts/NotificationContext'

interface FeasibilityItem {
  passed: boolean
  code: string
  title: string
  detail: string
  remedy: string
}

interface FeasibilityReport {
  feasible: boolean
  semester: string
  academic_year: string
  checks: FeasibilityItem[]
  stats: Record<string, number>
}

interface JobStatus {
  job_id: string
  status: string
  phase: string
  solutions_found: number
  elapsed_sec: number
  objective?: number
  message: string
  run_id?: number
  run_status?: string
}

export const SchedulerPage: React.FC<{ onScheduleReady: (runId: number) => void }> = ({
  onScheduleReady,
}) => {
  const { t } = useTranslation()
  const { notify, refreshFromServer } = useNotifications()
  const [semester, setSemester] = useState('2')
  const [academicYear, setAcademicYear] = useState('2569')
  const [terms, setTerms] = useState<{ semester: string; academic_year: string }[]>([])
  const [feas, setFeas] = useState<FeasibilityReport | null>(null)
  const [job, setJob] = useState<JobStatus | null>(null)
  const [running, setRunning] = useState(false)

  useEffect(() => {
    apiFetch<{ available_terms: { semester: string; academic_year: string }[] }>('/api/dashboard/summary')
      .then((res) => {
        if (res.available_terms?.length) {
          setTerms(res.available_terms)
          setSemester(res.available_terms[0].semester)
          setAcademicYear(res.available_terms[0].academic_year)
        }
      })
      .catch(() => {})
  }, [])

  const handleFeasibility = async () => {
    try {
      const rep = await apiFetch<FeasibilityReport>(
        `/api/schedule/feasibility?semester=${encodeURIComponent(semester)}&academic_year=${encodeURIComponent(academicYear)}`
      )
      setFeas(rep)
      if (rep.feasible) {
        notify('success', 'ผ่านการตรวจความเป็นไปได้เบื้องต้น', 'สามารถเริ่มจัดตารางสอนอัตโนมัติได้')
      } else {
        const bad = rep.checks.find((c) => !c.passed)
        notify('warning', 'พบจุดเสี่ยงก่อนจัดตาราง', bad?.detail || 'ตรวจสอบรายละเอียดด้านล่าง', bad?.remedy)
      }
    } catch (e: any) {
      notify('error', 'ตรวจสอบไม่สำเร็จ', e.message)
    }
  }

  const handleRun = async () => {
    setRunning(true)
    try {
      const { job_id } = await apiFetch<{ job_id: string }>('/api/schedule/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ semester, academic_year: academicYear }),
      })

      const timer = setInterval(async () => {
        try {
          const st = await apiFetch<JobStatus>(`/api/schedule/jobs/${job_id}`)
          setJob(st)
          if (st.status === 'completed' || st.status === 'error') {
            clearInterval(timer)
            setRunning(false)
            refreshFromServer()
            if (st.run_status === 'optimal' || st.run_status === 'feasible') {
              notify('success', 'จัดตารางสอนสำเร็จ', st.message)
              if (st.run_id) onScheduleReady(st.run_id)
            } else {
              notify('error', 'จัดตารางสอนไม่สำเร็จ', st.message)
            }
          }
        } catch {
          clearInterval(timer)
          setRunning(false)
        }
      }, 600)
    } catch (e: any) {
      setRunning(false)
      notify('error', 'ไม่สามารถเริ่มจัดตารางได้', e.message)
    }
  }

  return (
    <div className="space-y-6">
      <h2 className="text-xl font-bold">{t('scheduler.title')}</h2>

      <div className="mono-card p-5 space-y-4">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
          {terms.length > 0 && (
            <div className="sm:col-span-2">
              <label className="block text-xs font-medium mb-1">{t('scheduler.selectTerm')}</label>
              <select
                value={`${semester}|${academicYear}`}
                onChange={(e) => {
                  const [s, y] = e.target.value.split('|')
                  setSemester(s)
                  setAcademicYear(y)
                  setFeas(null)
                }}
                className="mono-input"
              >
                {terms.map((tm) => (
                  <option key={`${tm.semester}|${tm.academic_year}`} value={`${tm.semester}|${tm.academic_year}`}>
                    ภาคเรียนที่ {tm.semester} ปีการศึกษา {tm.academic_year}
                  </option>
                ))}
              </select>
            </div>
          )}
          <div>
            <label className="block text-xs font-medium mb-1">{t('common.semester')}</label>
            <input value={semester} onChange={(e) => setSemester(e.target.value)} className="mono-input" />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">{t('common.academicYear')}</label>
            <input value={academicYear} onChange={(e) => setAcademicYear(e.target.value)} className="mono-input" />
          </div>
        </div>

        <div className="flex flex-wrap gap-3 pt-2">
          <button onClick={handleFeasibility} disabled={running} className="mono-btn-secondary">
            <ShieldCheck className="h-4 w-4" /> {t('scheduler.checkFeasibility')}
          </button>
          <button onClick={handleRun} disabled={running} className="mono-btn-primary">
            <Play className="h-4 w-4" /> {running ? t('scheduler.running') : t('scheduler.runScheduler')}
          </button>
        </div>
      </div>

      {feas && (
        <div className="mono-card p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-semibold">{t('scheduler.preflightTitle')}</h3>
            <span
              className={`rounded-full px-3 py-0.5 text-xs font-semibold ${
                feas.feasible
                  ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200'
                  : 'bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-200'
              }`}
            >
              {feas.feasible ? 'FEASIBLE' : 'ISSUES FOUND'}
            </span>
          </div>

          <div className="space-y-2">
            {feas.checks.map((c) => (
              <div
                key={c.code}
                className={`flex items-start gap-3 rounded-lg border p-3 text-xs ${
                  c.passed
                    ? 'border-zinc-200 dark:border-zinc-800'
                    : 'border-red-300 bg-red-50/70 dark:border-red-800 dark:bg-red-950/30'
                }`}
              >
                {c.passed ? (
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600 mt-0.5" />
                ) : (
                  <XCircle className="h-4 w-4 shrink-0 text-red-600 mt-0.5" />
                )}
                <div>
                  <div className="font-semibold">{c.title}</div>
                  <div className="mt-0.5 opacity-80">{c.detail}</div>
                  {c.remedy && <div className="mt-1 font-medium text-red-700 dark:text-red-300">แนวทางแก้: {c.remedy}</div>}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {job && (
        <div className="mono-card p-5 space-y-3">
          <div className="flex items-center gap-2 font-semibold">
            <Cpu className={`h-4 w-4 ${running ? 'animate-spin' : ''}`} />
            <span>{t('scheduler.progressTitle')}</span>
          </div>
          <div className="text-sm">{job.message}</div>
          <div className="grid grid-cols-3 gap-4 text-xs pt-2">
            <div className="rounded-lg border border-zinc-200 p-3 dark:border-zinc-800">
              <div className="text-zinc-500">{t('scheduler.solutionsFound')}</div>
              <div className="mt-1 text-lg font-bold">{job.solutions_found ?? 0}</div>
            </div>
            <div className="rounded-lg border border-zinc-200 p-3 dark:border-zinc-800">
              <div className="text-zinc-500">{t('scheduler.elapsed')}</div>
              <div className="mt-1 text-lg font-bold">{job.elapsed_sec ?? 0} s</div>
            </div>
            <div className="rounded-lg border border-zinc-200 p-3 dark:border-zinc-800">
              <div className="text-zinc-500">{t('scheduler.objective')}</div>
              <div className="mt-1 text-lg font-bold">{job.objective ?? '-'}</div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
