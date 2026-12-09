import React, { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Bell, CheckCheck, Languages, Menu, Moon, Sun, Trash2, X } from 'lucide-react'
import { useTheme } from '../contexts/ThemeContext'
import { useNotifications } from '../contexts/NotificationContext'

interface TopbarProps {
  title: string
  onOpenMobileMenu: () => void
}

export const Topbar: React.FC<TopbarProps> = ({ title, onOpenMobileMenu }) => {
  const { t, i18n } = useTranslation()
  const { theme, toggleTheme } = useTheme()
  const { history, unreadCount, markAllRead, clearHistory } = useNotifications()
  const [drawerOpen, setDrawerOpen] = useState(false)

  const toggleLanguage = () => {
    const next = i18n.language === 'th' ? 'en' : 'th'
    i18n.changeLanguage(next)
    localStorage.setItem('app_lang', next)
  }

  return (
    <>
      <header className="flex h-14 items-center justify-between border-b border-zinc-200 bg-white px-4 dark:border-zinc-800 dark:bg-zinc-950 lg:px-6">
        <div className="flex items-center gap-3">
          <button
            onClick={onOpenMobileMenu}
            className="rounded-lg border border-zinc-200 p-2 lg:hidden dark:border-zinc-800"
            aria-label="Menu"
          >
            <Menu className="h-4 w-4" />
          </button>
          <h1 className="text-base font-semibold text-zinc-900 dark:text-white lg:text-lg truncate">
            {title}
          </h1>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={toggleLanguage}
            className="mono-btn-secondary px-2.5 py-1.5 text-xs"
            title="Switch Language"
          >
            <Languages className="h-4 w-4" />
            <span>{i18n.language === 'th' ? 'ไทย / EN' : 'EN / ไทย'}</span>
          </button>

          <button
            onClick={toggleTheme}
            className="mono-btn-secondary px-2.5 py-1.5 text-xs"
            title={theme === 'light' ? t('common.darkMode') : t('common.lightMode')}
          >
            {theme === 'light' ? <Moon className="h-4 w-4" /> : <Sun className="h-4 w-4" />}
          </button>

          <button
            onClick={() => setDrawerOpen(true)}
            className="mono-btn-secondary relative px-2.5 py-1.5"
            title={t('common.notifications')}
          >
            <Bell className="h-4 w-4" />
            {unreadCount > 0 && (
              <span className="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-red-600 px-1 text-[10px] font-bold text-white">
                {unreadCount > 99 ? '99+' : unreadCount}
              </span>
            )}
          </button>
        </div>
      </header>

      {drawerOpen && (
        <div className="fixed inset-0 z-50 flex justify-end">
          <div className="fixed inset-0 bg-black/40" onClick={() => setDrawerOpen(false)} />
          <div className="relative z-10 flex h-full w-full max-w-md flex-col border-l border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-950">
            <div className="flex items-center justify-between border-b border-zinc-200 px-4 py-3 dark:border-zinc-800">
              <div className="font-semibold">{t('common.notifications')}</div>
              <div className="flex items-center gap-2">
                <button onClick={markAllRead} className="mono-btn-secondary px-2 py-1 text-xs">
                  <CheckCheck className="h-3.5 w-3.5" /> {t('common.markAllRead')}
                </button>
                <button onClick={clearHistory} className="mono-btn-secondary px-2 py-1 text-xs">
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
                <button onClick={() => setDrawerOpen(false)} className="rounded p-1 hover:bg-zinc-100 dark:hover:bg-zinc-800">
                  <X className="h-4 w-4" />
                </button>
              </div>
            </div>
            <div className="flex-1 space-y-2 overflow-y-auto p-4">
              {history.length === 0 ? (
                <div className="py-12 text-center text-sm text-zinc-500">{t('common.noNotifications')}</div>
              ) : (
                history.map((item) => (
                  <div
                    key={item.id}
                    className={`rounded-lg border p-3 text-xs ${
                      item.level === 'error'
                        ? 'border-red-300 bg-red-50/60 dark:border-red-900 dark:bg-red-950/30'
                        : item.level === 'warning'
                        ? 'border-amber-300 bg-amber-50/60 dark:border-amber-900 dark:bg-amber-950/30'
                        : item.level === 'success'
                        ? 'border-emerald-300 bg-emerald-50/60 dark:border-emerald-900 dark:bg-emerald-950/30'
                        : 'border-zinc-200 bg-zinc-50 dark:border-zinc-800 dark:bg-zinc-900'
                    }`}
                  >
                    <div className="flex items-center justify-between font-semibold">
                      <span>{item.title}</span>
                      <span className="text-[10px] opacity-60">
                        {new Date(item.createdAt).toLocaleTimeString()}
                      </span>
                    </div>
                    <p className="mt-1 opacity-90">{item.message}</p>
                    {item.remedy && (
                      <p className="mt-1 font-medium opacity-75">
                        {t('common.remedy')}: {item.remedy}
                      </p>
                    )}
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}
    </>
  )
}
