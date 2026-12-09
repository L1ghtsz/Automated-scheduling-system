import React, { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { AlertTriangle, Loader2, RefreshCw } from 'lucide-react'
import { apiFetch, getApiBaseUrl } from './api/client'
import { ThemeProvider } from './contexts/ThemeContext'
import { NotificationProvider } from './contexts/NotificationContext'
import { Sidebar, type NavKey } from './components/Sidebar'
import { Topbar } from './components/Topbar'
import { ToastContainer } from './components/ToastContainer'
import { DashboardPage } from './pages/DashboardPage'
import { ImportPage } from './pages/ImportPage'
import { TeachersPage } from './pages/TeachersPage'
import { CoursesPlansPage } from './pages/CoursesPlansPage'
import { RoomsPage } from './pages/RoomsPage'
import { GroupsPage } from './pages/GroupsPage'
import { ConstraintsPage } from './pages/ConstraintsPage'
import { SchedulerPage } from './pages/SchedulerPage'
import { TimetablePage } from './pages/TimetablePage'
import { SettingsPage } from './pages/SettingsPage'

const AppShell: React.FC = () => {
  const { t } = useTranslation()
  const [activeNav, setActiveNav] = useState<NavKey>('dashboard')
  const [mobileOpen, setMobileOpen] = useState(false)
  const [latestRunId, setLatestRunId] = useState<number | null>(null)

  const [connState, setConnState] = useState<'checking' | 'connected' | 'waking' | 'error'>('checking')
  const [connError, setConnError] = useState('')
  const [quickUrl, setQuickUrl] = useState(() => getApiBaseUrl())

  const checkBackend = useCallback(async () => {
    setConnError('')
    const slowTimer = setTimeout(() => {
      setConnState((prev) => (prev === 'connected' ? 'connected' : 'waking'))
    }, 1800)

    try {
      await apiFetch<{ status: string }>('/api/health')
      clearTimeout(slowTimer)
      setConnState('connected')
    } catch (err: any) {
      clearTimeout(slowTimer)
      setConnState('error')
      setConnError(err?.message || 'ไม่สามารถเชื่อมต่อ Backend API ได้')
    }
  }, [])

  useEffect(() => {
    checkBackend()
  }, [checkBackend])

  const handleScheduleReady = (runId: number) => {
    setLatestRunId(runId)
    setActiveNav('timetable')
  }

  return (
    <div className="flex min-h-screen bg-zinc-50 text-zinc-900 dark:bg-zinc-950 dark:text-zinc-100">
      <Sidebar
        active={activeNav}
        onSelect={setActiveNav}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar title={t(`nav.${activeNav}`)} onOpenMobileMenu={() => setMobileOpen(true)} />
        <main className="flex-1 p-4 lg:p-6">
          <div className="mx-auto max-w-7xl space-y-4">
            {connState === 'waking' && (
              <div className="flex items-center gap-3 rounded-xl border border-amber-300 bg-amber-50 p-3.5 text-xs text-amber-900 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-200">
                <Loader2 className="h-4 w-4 shrink-0 animate-spin" />
                <div>
                  <span className="font-semibold">กำลังเชื่อมต่อเซิร์ฟเวอร์ Backend...</span>{' '}
                  หากใช้งานแพ็กเกจฟรีบน Cloud (เช่น Render) เซิร์ฟเวอร์อาจใช้เวลาตื่น 30–50 วินาทีในครั้งแรก
                </div>
              </div>
            )}

            {connState === 'error' && (
              <div className="rounded-xl border border-red-300 bg-red-50 p-4 text-xs text-red-900 dark:border-red-800 dark:bg-red-950/40 dark:text-red-200 space-y-2.5">
                <div className="flex items-start gap-2">
                  <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5 text-red-600 dark:text-red-400" />
                  <div>
                    <div className="font-semibold text-sm">ไม่สามารถดึงข้อมูลจาก Backend ได้ ({connError})</div>
                    <div className="mt-0.5 opacity-85">
                      หากเพิ่งเปิดเว็บออนไลน์ ให้ตรวจสอบว่าได้ตั้งค่า URL ของ Backend ถูกต้อง หรือรอ Backend ตื่นแล้วกดลองใหม่
                    </div>
                  </div>
                </div>
                <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
                  <input
                    type="url"
                    value={quickUrl}
                    onChange={(e) => setQuickUrl(e.target.value)}
                    placeholder="วาง URL ของ Backend เช่น https://your-api.onrender.com"
                    className="mono-input max-w-md py-1.5 text-xs"
                  />
                  <button
                    onClick={() => {
                      localStorage.setItem('api_base_url', quickUrl.trim().replace(/\/+$/, ''))
                      window.location.reload()
                    }}
                    className="mono-btn-primary py-1.5 text-xs"
                  >
                    บันทึก URL &amp; รีโหลด
                  </button>
                  <button onClick={checkBackend} className="mono-btn-secondary py-1.5 text-xs">
                    <RefreshCw className="h-3.5 w-3.5" /> ลองใหม่
                  </button>
                </div>
              </div>
            )}

            {activeNav === 'dashboard' && (
              <DashboardPage onNavigate={setActiveNav} initialRunId={latestRunId} />
            )}
            {activeNav === 'import' && <ImportPage />}
            {activeNav === 'teachers' && <TeachersPage />}
            {activeNav === 'courses' && <CoursesPlansPage />}
            {activeNav === 'rooms' && <RoomsPage />}
            {activeNav === 'groups' && <GroupsPage />}
            {activeNav === 'constraints' && <ConstraintsPage />}
            {activeNav === 'scheduler' && <SchedulerPage onScheduleReady={handleScheduleReady} />}
            {activeNav === 'timetable' && <TimetablePage initialRunId={latestRunId} />}
            {activeNav === 'settings' && <SettingsPage />}
          </div>
        </main>
      </div>

      <ToastContainer />
    </div>
  )
}

export default function App() {
  return (
    <ThemeProvider>
      <NotificationProvider>
        <AppShell />
      </NotificationProvider>
    </ThemeProvider>
  )
}
