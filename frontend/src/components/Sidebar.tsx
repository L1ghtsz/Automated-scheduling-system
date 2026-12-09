import React from 'react'
import { useTranslation } from 'react-i18next'
import {
  BarChart3,
  BookOpen,
  Building2,
  Calendar,
  Cpu,
  GraduationCap,
  LayoutDashboard,
  Settings,
  Sliders,
  Upload,
  Users,
  X,
} from 'lucide-react'

export type NavKey =
  | 'dashboard'
  | 'import'
  | 'teachers'
  | 'courses'
  | 'rooms'
  | 'groups'
  | 'constraints'
  | 'scheduler'
  | 'timetable'
  | 'reports'
  | 'settings'

interface SidebarProps {
  active: NavKey
  onSelect: (key: NavKey) => void
  mobileOpen: boolean
  onCloseMobile: () => void
}

const NAV_ITEMS: { key: NavKey; icon: React.ComponentType<{ className?: string }> }[] = [
  { key: 'dashboard', icon: LayoutDashboard },
  { key: 'import', icon: Upload },
  { key: 'teachers', icon: Users },
  { key: 'courses', icon: BookOpen },
  { key: 'rooms', icon: Building2 },
  { key: 'groups', icon: GraduationCap },
  { key: 'constraints', icon: Sliders },
  { key: 'scheduler', icon: Cpu },
  { key: 'timetable', icon: Calendar },
  { key: 'reports', icon: BarChart3 },
  { key: 'settings', icon: Settings },
]

export const Sidebar: React.FC<SidebarProps> = ({ active, onSelect, mobileOpen, onCloseMobile }) => {
  const { t } = useTranslation()

  const content = (
    <div className="flex h-full flex-col border-r border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-950">
      <div className="flex items-center justify-between border-b border-zinc-200 px-5 py-4 dark:border-zinc-800">
        <div>
          <div className="text-base font-bold tracking-tight text-zinc-900 dark:text-white">
            {t('appTitle')}
          </div>
          <div className="text-xs text-zinc-500 dark:text-zinc-400">{t('appSubtitle')}</div>
        </div>
        <button onClick={onCloseMobile} className="rounded p-1 lg:hidden hover:bg-zinc-100 dark:hover:bg-zinc-800">
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto p-3">
        {NAV_ITEMS.map(({ key, icon: Icon }) => {
          const isActive = active === key
          return (
            <button
              key={key}
              onClick={() => {
                onSelect(key)
                onCloseMobile()
              }}
              className={`flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-sm font-medium transition ${
                isActive
                  ? 'bg-zinc-900 text-white dark:bg-white dark:text-zinc-900'
                  : 'text-zinc-700 hover:bg-zinc-100 dark:text-zinc-300 dark:hover:bg-zinc-900'
              }`}
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span className="truncate">{t(`nav.${key}`)}</span>
            </button>
          )
        })}
      </nav>
    </div>
  )

  return (
    <>
      <aside className="hidden w-64 shrink-0 lg:block">{content}</aside>
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div className="fixed inset-0 bg-black/50" onClick={onCloseMobile} />
          <div className="relative z-10 w-64">{content}</div>
        </div>
      )}
    </>
  )
}
