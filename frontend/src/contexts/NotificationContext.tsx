import React, { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { apiFetch } from '../api/client'

export type AlertLevel = 'error' | 'warning' | 'success' | 'info'

export interface ToastItem {
  id: string
  level: AlertLevel
  title: string
  message: string
  remedy?: string
  createdAt: string
  read?: boolean
}

interface NotificationContextValue {
  toasts: ToastItem[]
  history: ToastItem[]
  unreadCount: number
  notify: (level: AlertLevel, title: string, message: string, remedy?: string) => void
  dismissToast: (id: string) => void
  markAllRead: () => void
  clearHistory: () => void
  refreshFromServer: () => void
}

const NotificationContext = createContext<NotificationContextValue>({
  toasts: [],
  history: [],
  unreadCount: 0,
  notify: () => {},
  dismissToast: () => {},
  markAllRead: () => {},
  clearHistory: () => {},
  refreshFromServer: () => {},
})

export const NotificationProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [toasts, setToasts] = useState<ToastItem[]>([])
  const [history, setHistory] = useState<ToastItem[]>([])

  const refreshFromServer = useCallback(async () => {
    try {
      const serverLogs = await apiFetch<
        { id: number; level: AlertLevel; title: string; message: string; remedy: string; is_read: boolean; created_at: string }[]
      >('/api/notifications')
      setHistory(
        serverLogs.map((n) => ({
          id: `srv-${n.id}`,
          level: n.level,
          title: n.title,
          message: n.message,
          remedy: n.remedy,
          createdAt: n.created_at,
          read: n.is_read,
        }))
      )
    } catch {
      // Offline / backend not running yet
    }
  }, [])

  useEffect(() => {
    refreshFromServer()
  }, [refreshFromServer])

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id))
  }, [])

  const notify = useCallback(
    (level: AlertLevel, title: string, message: string, remedy?: string) => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`
      const item: ToastItem = {
        id,
        level,
        title,
        message,
        remedy,
        createdAt: new Date().toISOString(),
        read: false,
      }
      setToasts((prev) => [item, ...prev].slice(0, 5))
      setHistory((prev) => [item, ...prev].slice(0, 100))
      const duration = level === 'error' ? 9000 : 5000
      setTimeout(() => {
        setToasts((prev) => prev.filter((t) => t.id !== id))
      }, duration)
    },
    []
  )

  const markAllRead = useCallback(async () => {
    setHistory((prev) => prev.map((h) => ({ ...h, read: true })))
    try {
      await apiFetch('/api/notifications/read-all', { method: 'POST' })
    } catch {
      // ignore
    }
  }, [])

  const clearHistory = useCallback(async () => {
    setHistory([])
    try {
      await apiFetch('/api/notifications', { method: 'DELETE' })
    } catch {
      // ignore
    }
  }, [])

  const unreadCount = history.filter((h) => !h.read).length

  return (
    <NotificationContext.Provider
      value={{
        toasts,
        history,
        unreadCount,
        notify,
        dismissToast,
        markAllRead,
        clearHistory,
        refreshFromServer,
      }}
    >
      {children}
    </NotificationContext.Provider>
  )
}

export const useNotifications = () => useContext(NotificationContext)
