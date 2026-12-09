import React from 'react'
import { AlertCircle, AlertTriangle, CheckCircle2, Info, X } from 'lucide-react'
import { useNotifications } from '../contexts/NotificationContext'

const LEVEL_STYLES = {
  error:
    'border-red-500 bg-red-50 text-red-950 dark:border-red-700 dark:bg-red-950/90 dark:text-red-100',
  warning:
    'border-amber-500 bg-amber-50 text-amber-950 dark:border-amber-700 dark:bg-amber-950/90 dark:text-amber-100',
  success:
    'border-emerald-500 bg-emerald-50 text-emerald-950 dark:border-emerald-700 dark:bg-emerald-950/90 dark:text-emerald-100',
  info:
    'border-blue-500 bg-blue-50 text-blue-950 dark:border-blue-700 dark:bg-blue-950/90 dark:text-blue-100',
}

const LEVEL_ICON = {
  error: <AlertCircle className="h-5 w-5 shrink-0 text-red-600 dark:text-red-400" />,
  warning: <AlertTriangle className="h-5 w-5 shrink-0 text-amber-600 dark:text-amber-400" />,
  success: <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-600 dark:text-emerald-400" />,
  info: <Info className="h-5 w-5 shrink-0 text-blue-600 dark:text-blue-400" />,
}

export const ToastContainer: React.FC = () => {
  const { toasts, dismissToast } = useNotifications()

  if (!toasts.length) return null

  return (
    <div className="fixed right-4 top-4 z-50 flex w-full max-w-sm flex-col gap-2.5 pointer-events-none">
      {toasts.map((t) => (
        <div
          key={t.id}
          className={`pointer-events-auto flex items-start gap-3 rounded-xl border-l-4 p-3.5 shadow-lg backdrop-blur ${LEVEL_STYLES[t.level]}`}
        >
          {LEVEL_ICON[t.level]}
          <div className="min-w-0 flex-1 text-xs">
            <div className="font-semibold text-sm">{t.title}</div>
            <div className="mt-0.5 break-words opacity-90">{t.message}</div>
            {t.remedy && (
              <div className="mt-1.5 rounded bg-black/5 px-2 py-1 text-[11px] font-medium dark:bg-white/10">
                แนวทางแก้: {t.remedy}
              </div>
            )}
          </div>
          <button
            onClick={() => dismissToast(t.id)}
            className="rounded p-0.5 opacity-60 hover:opacity-100"
            aria-label="Close"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      ))}
    </div>
  )
}
