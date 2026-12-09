import React, { useState } from 'react'
import { useTranslation } from 'react-i18next'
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
import { ReportsPage } from './pages/ReportsPage'
import { SettingsPage } from './pages/SettingsPage'

const AppShell: React.FC = () => {
  const { t } = useTranslation()
  const [activeNav, setActiveNav] = useState<NavKey>('dashboard')
  const [mobileOpen, setMobileOpen] = useState(false)
  const [latestRunId, setLatestRunId] = useState<number | null>(null)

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
          <div className="mx-auto max-w-7xl">
            {activeNav === 'dashboard' && <DashboardPage onNavigate={setActiveNav} />}
            {activeNav === 'import' && <ImportPage />}
            {activeNav === 'teachers' && <TeachersPage />}
            {activeNav === 'courses' && <CoursesPlansPage />}
            {activeNav === 'rooms' && <RoomsPage />}
            {activeNav === 'groups' && <GroupsPage />}
            {activeNav === 'constraints' && <ConstraintsPage />}
            {activeNav === 'scheduler' && <SchedulerPage onScheduleReady={handleScheduleReady} />}
            {activeNav === 'timetable' && <TimetablePage initialRunId={latestRunId} />}
            {activeNav === 'reports' && <ReportsPage initialRunId={latestRunId} />}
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
