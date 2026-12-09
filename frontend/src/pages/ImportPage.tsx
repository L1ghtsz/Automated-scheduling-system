import React, { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import {
  AlertCircle,
  CheckCircle2,
  Download,
  Eye,
  FileSpreadsheet,
  FolderUp,
  RotateCcw,
  Trash2,
  Upload,
  XCircle,
} from 'lucide-react'
import { apiFetch, apiUrl } from '../api/client'
import { useNotifications } from '../contexts/NotificationContext'

interface ValidationIssue {
  file: string
  row: number | null
  severity: 'error' | 'warning'
  message: string
  remedy: string
}

interface FileStatus {
  file_key: string
  filename: string
  status: 'complete' | 'missing' | 'error'
  row_count: number
  preview_columns: string[]
  preview_rows: Record<string, string>[]
  issues: ValidationIssue[]
}

interface ValidationReport {
  valid: boolean
  files: FileStatus[]
  issues: ValidationIssue[]
  summary: Record<string, number>
}

const FILE_SLOTS = [
  { key: 'teachers', filename: 'teachers.csv', labelTh: 'ข้อมูลครูผู้สอน', required: true },
  { key: 'teacher_courses', filename: 'teacher_courses.csv', labelTh: 'วิชาที่ครูสอนได้', required: true },
  { key: 'courses', filename: 'courses.csv', labelTh: 'รายวิชาทั้งหมด', required: true },
  { key: 'study_plans', filename: 'study_plans.csv', labelTh: 'แผนการเรียนรายภาคเรียน', required: true },
  { key: 'student_groups', filename: 'student_groups.csv', labelTh: 'ข้อมูลกลุ่มเรียน', required: true },
  { key: 'rooms', filename: 'rooms.csv', labelTh: 'ห้องเรียนและอาคาร', required: true },
  { key: 'course_rooms', filename: 'course_rooms.csv', labelTh: 'ห้องที่ใช้ได้ของแต่ละวิชา', required: true },
  { key: 'teacher_settings', filename: 'teacher_settings.csv', labelTh: 'ชั่วโมงสอนสูงสุดรายคน', required: false },
  { key: 'teacher_unavailable', filename: 'teacher_unavailable.csv', labelTh: 'เวลาที่ไม่ว่างของครู', required: false },
]

async function readCsvHeaders(file: File): Promise<string[]> {
  const slice = file.slice(0, 8192)
  const buf = await slice.arrayBuffer()
  let text = ''
  try {
    text = new TextDecoder('utf-8', { fatal: true }).decode(buf)
  } catch {
    try {
      text = new TextDecoder('windows-874').decode(buf)
    } catch {
      text = new TextDecoder('utf-8').decode(buf)
    }
  }
  text = text.replace(/^\uFEFF/, '')
  const firstLine = text.split(/\r?\n/)[0] || ''
  return firstLine
    .split(',')
    .map((h) => h.replace(/^"|"$/g, '').trim())
    .filter(Boolean)
}

function detectFileKey(headers: string[], filename: string): string | null {
  const has = (col: string) => headers.includes(col)

  // Check most specific header combinations first
  if (has('แผ่นงานแผนการเรียน') && (has('ภาคเรียน') || has('ปีการศึกษา'))) return 'study_plans'
  if (has('รหัสกลุ่มเรียน') && has('รหัสพื้นที่กิจกรรม')) return 'student_groups'
  if (has('แผนที่สอนได้') && has('คีย์รายวิชา')) return 'teacher_courses'
  if (has('คีย์รายวิชา') && has('รหัสห้อง') && !has('แผนที่สอนได้')) return 'course_rooms'
  if (has('คีย์รายวิชา') && has('หมวดวิชา') && !has('แผ่นงานแผนการเรียน')) return 'courses'
  if (has('รหัสครู') && has('แผนกวิชา') && has('จำนวนวิชาที่สอนได้') && !has('คีย์รายวิชา')) return 'teachers'
  if (has('รหัสห้อง') && (has('อาคารหรือพื้นที่') || has('ประเภทห้อง') || has('ความจุ (คน)'))) return 'rooms'
  if (has('รหัสครู') && has('ชั่วโมงสอนสูงสุดต่อสัปดาห์')) return 'teacher_settings'
  if (has('รหัสครู') && has('วัน') && has('เวลาเริ่ม')) return 'teacher_unavailable'

  // Fallback by filename if headers had typos
  const lower = filename.toLowerCase()
  const byName = FILE_SLOTS.find((s) => lower === s.filename.toLowerCase() || lower.includes(s.key))
  return byName ? byName.key : null
}

export const ImportPage: React.FC = () => {
  const { t } = useTranslation()
  const { notify, refreshFromServer } = useNotifications()
  const multiInputRef = useRef<HTMLInputElement | null>(null)

  const [filesMap, setFilesMap] = useState<Record<string, File>>({})
  const [mode, setMode] = useState<'replace' | 'append'>('replace')
  const [report, setReport] = useState<ValidationReport | null>(null)
  const [previewKey, setPreviewKey] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [isDragging, setIsDragging] = useState(false)
  const [resetModalOpen, setResetModalOpen] = useState(false)

  const runValidation = async (targetFiles: Record<string, File>, targetMode: 'replace' | 'append') => {
    if (Object.keys(targetFiles).length === 0) return
    setLoading(true)
    try {
      const fd = new FormData()
      fd.append('mode', targetMode)
      for (const [k, f] of Object.entries(targetFiles)) {
        fd.append(k, f)
      }
      const res = await apiFetch<ValidationReport>('/api/import/validate', {
        method: 'POST',
        body: fd,
      })
      setReport(res)
      const firstPreview = res.files.find((f) => f.preview_rows.length > 0)
      if (firstPreview && !previewKey) setPreviewKey(firstPreview.file_key)

      const warnings = res.issues.filter((i) => i.severity === 'warning')
      const errors = res.issues.filter((i) => i.severity === 'error')

      if (res.valid) {
        if (warnings.length > 0) {
          notify('warning', `ผ่านแบบมีคำเตือน (${warnings.length} รายการ)`, warnings[0].message, warnings[0].remedy)
        } else {
          notify('success', 'ตรวจสอบไฟล์ CSV ผ่านทั้งหมด', 'พร้อมกดปุ่ม "ยืนยันนำเข้าสู่ฐานข้อมูล" ด้านบน')
        }
      } else {
        const missingCount = res.files.filter((f) => f.status === 'missing' && FILE_SLOTS.find((s) => s.key === f.file_key)?.required).length
        const firstErr = errors[0]
        if (missingCount > 0 && errors.length === missingCount) {
          notify('info', `ตรวจรับไฟล์แล้ว (${Object.keys(targetFiles).length} ไฟล์)`, `ยังขาดอีก ${missingCount} ไฟล์หลัก สามารถลากมาเพิ่มได้เลย`)
        } else if (firstErr) {
          notify('error', `พบข้อผิดพลาด ${errors.length} จุด`, firstErr.message, firstErr.remedy)
        }
      }
      refreshFromServer()
    } catch (err: any) {
      notify('error', 'ตรวจสอบไม่สำเร็จ', err.message || 'ไม่สามารถเชื่อมต่อ Backend ได้')
    } finally {
      setLoading(false)
    }
  }

  const processIncomingFiles = async (incoming: File[]) => {
    const csvFiles = incoming.filter((f) => f.name.toLowerCase().endsWith('.csv'))
    if (csvFiles.length === 0) {
      notify('warning', 'ไม่พบไฟล์ .csv', 'กรุณาเลือกไฟล์นามสกุล .csv เท่านั้น')
      return
    }

    const next = { ...filesMap }
    const matchedLabels: string[] = []
    const unknownNames: string[] = []

    for (const file of csvFiles) {
      const headers = await readCsvHeaders(file)
      const key = detectFileKey(headers, file.name)
      if (key) {
        next[key] = file
        const slot = FILE_SLOTS.find((s) => s.key === key)
        matchedLabels.push(slot ? slot.labelTh : key)
      } else {
        unknownNames.push(file.name)
      }
    }

    setFilesMap(next)

    if (unknownNames.length > 0) {
      notify(
        'warning',
        `ไม่สามารถระบุประเภทของ ${unknownNames.length} ไฟล์`,
        `ไฟล์ที่ไม่ตรงหัวคอลัมน์ระบบ: ${unknownNames.join(', ')}`,
        'ตรวจสอบหัวคอลัมน์แถวแรกให้ตรงตาม CSV ต้นแบบ'
      )
    } else if (matchedLabels.length > 0) {
      notify('info', `อ่านและแยกไฟล์สำเร็จ ${matchedLabels.length} ไฟล์`, matchedLabels.join(', '))
    }

    await runValidation(next, mode)
  }

  const handleBulkDrop = async (e: React.DragEvent) => {
    e.preventDefault()
    setIsDragging(false)
    await processIncomingFiles(Array.from(e.dataTransfer.files))
  }

  const handleCommit = async () => {
    setLoading(true)
    try {
      const fd = new FormData()
      fd.append('mode', mode)
      for (const [k, f] of Object.entries(filesMap)) {
        fd.append(k, f)
      }
      const res = await apiFetch<{ success: boolean; counts: Record<string, number> }>('/api/import/commit', {
        method: 'POST',
        body: fd,
      })
      notify('success', t('import.importSuccess'), `บันทึกข้อมูล ${Object.keys(res.counts).length} ตารางเรียบร้อย`)
      refreshFromServer()
    } catch (err: any) {
      const firstIssue = err.detail?.issues?.[0]
      notify(
        'error',
        'นำเข้าไม่สำเร็จ',
        firstIssue?.message || err.message,
        firstIssue?.remedy || t('import.importBlocked')
      )
    } finally {
      setLoading(false)
    }
  }

  const handleClear = () => {
    setFilesMap({})
    setReport(null)
    setPreviewKey(null)
  }

  const handleResetDatabase = async () => {
    setLoading(true)
    try {
      await apiFetch('/api/import/reset', { method: 'DELETE' })
      handleClear()
      setResetModalOpen(false)
      notify('success', 'ล้างข้อมูลทั้งหมดแล้ว', 'ข้อมูลที่นำเข้าและประวัติตารางสอนถูกล้างเรียบร้อย')
      refreshFromServer()
    } catch (err: any) {
      notify('error', 'ล้างข้อมูลไม่สำเร็จ', err.message)
    } finally {
      setLoading(false)
    }
  }

  const requiredUploadedCount = FILE_SLOTS.filter((s) => s.required && filesMap[s.key]).length
  const previewFile = report?.files.find((f) => f.file_key === previewKey)

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold">{t('import.title')}</h2>
          <p className="text-sm text-zinc-500 dark:text-zinc-400">{t('import.subtitle')}</p>
        </div>

        <div className="flex flex-wrap gap-2">
          <a href={apiUrl('/api/templates-zip')} className="mono-btn-secondary">
            <Download className="h-4 w-4" /> {t('import.downloadTemplates')}
          </a>
          <a href={apiUrl('/api/export/csv-zip')} className="mono-btn-secondary">
            <Download className="h-4 w-4" /> {t('import.exportCurrent')}
          </a>
          <button
            onClick={() => setResetModalOpen(true)}
            disabled={loading}
            className="inline-flex items-center justify-center gap-2 rounded-lg border border-red-300 bg-red-50 px-4 py-2 text-sm font-medium text-red-700 transition hover:bg-red-100 dark:border-red-800 dark:bg-red-950/40 dark:text-red-300 dark:hover:bg-red-950"
          >
            <Trash2 className="h-4 w-4" /> ล้างข้อมูลทั้งหมด
          </button>
        </div>
      </div>

      {/* Confirm Reset Database Modal */}
      {resetModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="mono-card w-full max-w-md p-6 space-y-4">
            <div className="flex items-center gap-2 text-red-600 dark:text-red-400 font-bold text-base">
              <AlertCircle className="h-5 w-5 shrink-0" />
              <span>ยืนยันการล้างข้อมูลทั้งหมด</span>
            </div>
            <p className="text-sm text-zinc-600 dark:text-zinc-300">
              ข้อมูลครู รายวิชา แผนการเรียน กลุ่มเรียน ห้องเรียน และประวัติตารางสอนที่เคยจัดไว้ทั้งหมดจะถูกลบออกจากระบบอย่างถาวร
            </p>
            <div className="flex justify-end gap-2 pt-2">
              <button onClick={() => setResetModalOpen(false)} className="mono-btn-secondary">
                {t('common.cancel')}
              </button>
              <button
                onClick={handleResetDatabase}
                disabled={loading}
                className="inline-flex items-center justify-center gap-2 rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white hover:bg-red-700 disabled:opacity-50"
              >
                <Trash2 className="h-4 w-4" /> ยืนยันลบทั้งหมด
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Big Single Smart Dropzone */}
      <div
        onDragOver={(e) => {
          e.preventDefault()
          setIsDragging(true)
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleBulkDrop}
        onClick={() => multiInputRef.current?.click()}
        className={`mono-card flex cursor-pointer flex-col items-center justify-center border-2 border-dashed p-6 text-center transition sm:p-10 ${
          isDragging
            ? 'border-zinc-900 bg-zinc-100 dark:border-white dark:bg-zinc-800'
            : 'border-zinc-300 hover:border-zinc-900 hover:bg-zinc-50 dark:border-zinc-700 dark:hover:border-white dark:hover:bg-zinc-900/70'
        }`}
      >
        <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-sm dark:border-zinc-700 dark:bg-zinc-800">
          <FolderUp className="h-10 w-10 text-zinc-900 dark:text-white" />
        </div>
        <div className="mt-4 text-base font-bold text-zinc-900 dark:text-white sm:text-lg">
          {t('import.dropHint')}
        </div>
        <p className="mt-1.5 max-w-xl text-sm text-zinc-500 dark:text-zinc-400">
          {t('import.dropSubHint')}
        </p>
        <div className="mt-4 inline-flex items-center gap-2 rounded-lg bg-zinc-900 px-5 py-2.5 text-sm font-medium text-white dark:bg-white dark:text-zinc-900">
          <Upload className="h-4 w-4" /> เลือกไฟล์ CSV จากเครื่อง
        </div>
        <input
          ref={multiInputRef}
          type="file"
          multiple
          accept=".csv"
          className="hidden"
          onChange={async (e) => {
            const picked = Array.from(e.target.files || [])
            e.target.value = ''
            await processIncomingFiles(picked)
          }}
        />
      </div>

      {/* Mode & Action Bar */}
      <div className="mono-card flex flex-col gap-4 p-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex flex-col gap-2 text-sm sm:flex-row sm:flex-wrap sm:items-center sm:gap-4">
          <span className="rounded-lg bg-zinc-100 px-3 py-1.5 font-semibold dark:bg-zinc-800">
            ไฟล์หลักที่ตรวจพบ: {requiredUploadedCount} / 7
          </span>
          <label className="flex cursor-pointer items-center gap-2 font-medium">
            <input
              type="radio"
              checked={mode === 'replace'}
              onChange={() => setMode('replace')}
              className="accent-zinc-900 dark:accent-white"
            />
            {t('import.modeReplace')}
          </label>
          <label className="flex cursor-pointer items-center gap-2 font-medium">
            <input
              type="radio"
              checked={mode === 'append'}
              onChange={() => setMode('append')}
              className="accent-zinc-900 dark:accent-white"
            />
            {t('import.modeAppend')}
          </label>
        </div>

        <div className="grid grid-cols-1 gap-2 sm:flex sm:flex-wrap">
          {Object.keys(filesMap).length > 0 && (
            <button onClick={handleClear} disabled={loading} className="mono-btn-secondary">
              <RotateCcw className="h-4 w-4" /> {t('import.clearAll')}
            </button>
          )}
          <button
            onClick={() => runValidation(filesMap, mode)}
            disabled={loading || Object.keys(filesMap).length === 0}
            className="mono-btn-secondary"
          >
            <Eye className="h-4 w-4" /> {t('import.validateBtn')}
          </button>
          <button
            onClick={handleCommit}
            disabled={loading || !report?.valid}
            className="mono-btn-primary text-base px-5 py-2.5"
          >
            <Upload className="h-4 w-4" /> {t('import.commitBtn')}
          </button>
        </div>
      </div>

      {/* Compact Checklist of Auto-Detected Files */}
      <div className="mono-card overflow-hidden">
        <div className="border-b border-zinc-200 px-5 py-3 text-sm font-semibold dark:border-zinc-800">
          รายการไฟล์ที่ระบบแยกให้อัตโนมัติ (7 ไฟล์หลัก + 2 ไฟล์เสริม)
          <div className="mt-0.5 text-xs font-normal text-zinc-500">
            ชื่อไฟล์ของคุณไม่จำเป็นต้องตรงกับที่แสดง ระบบดูจากหัวคอลัมน์แถวแรกในไฟล์
          </div>
        </div>
        <div className="divide-y divide-zinc-200 dark:divide-zinc-800">
          {FILE_SLOTS.map((slot) => {
            const picked = filesMap[slot.key]
            const st = report?.files.find((f) => f.file_key === slot.key)
            const status = st?.status ?? (picked ? 'complete' : 'missing')

            return (
              <div
                key={slot.key}
                className="flex flex-col gap-2 px-4 py-3 text-sm sm:flex-row sm:items-center sm:justify-between sm:gap-3 sm:px-5"
              >
                <div className="flex items-start gap-3 min-w-0">
                  <FileSpreadsheet className="mt-0.5 h-5 w-5 shrink-0 text-zinc-500" />
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                      <span className="text-base font-semibold sm:text-sm">{slot.labelTh}</span>
                      <span className="hidden font-mono text-xs text-zinc-500 sm:inline">({slot.filename})</span>
                      <span
                        className={`rounded px-1.5 py-0.5 text-[11px] font-medium ${
                          slot.required
                            ? 'bg-zinc-900 text-white dark:bg-white dark:text-zinc-900'
                            : 'bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300'
                        }`}
                      >
                        {slot.required ? t('import.required') : t('import.optional')}
                      </span>
                    </div>
                    {picked && (
                      <div className="mt-0.5 text-xs text-zinc-500 truncate">
                        {t('import.detectedAs')} {picked.name}
                        {st?.row_count ? ` • ${st.row_count} แถว` : ''}
                      </div>
                    )}
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2 pl-8 sm:pl-0">
                  {status === 'complete' && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-1 text-xs font-medium text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
                      <CheckCircle2 className="h-3.5 w-3.5" /> {t('import.statusComplete')}
                    </span>
                  )}
                  {status === 'missing' && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-zinc-100 px-2.5 py-1 text-xs font-medium text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300">
                      {t('import.statusMissing')}
                    </span>
                  )}
                  {status === 'error' && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-red-100 px-2.5 py-1 text-xs font-medium text-red-700 dark:bg-red-950 dark:text-red-300">
                      <XCircle className="h-3.5 w-3.5" /> {t('import.statusError')}
                    </span>
                  )}

                  {st && st.preview_rows.length > 0 && (
                    <button
                      onClick={() => setPreviewKey(slot.key)}
                      className="mono-btn-secondary px-2.5 py-1 text-xs"
                    >
                      ดูตัวอย่าง
                    </button>
                  )}
                  <a
                    href={apiUrl(`/api/templates/${slot.key}`)}
                    title="ดาวน์โหลดไฟล์ CSV เปล่าที่มีหัวคอลัมน์ถูกต้อง"
                    className="text-xs underline opacity-70 hover:opacity-100 px-1"
                  >
                    ต้นแบบ
                  </a>
                </div>
              </div>
            )
          })}
        </div>
      </div>

      {/* Validation Errors List */}
      {report && !report.valid && report.issues.some((i) => i.severity === 'error' && !i.message.includes('ยังไม่ได้อัปโหลดไฟล์ที่จำเป็น')) && (
        <div className="mono-card border-red-400 p-4 dark:border-red-800">
          <div className="flex items-center gap-2 font-semibold text-red-700 dark:text-red-400">
            <AlertCircle className="h-5 w-5" />
            <span>
              {t('import.validationErrors')} ({report.issues.filter((i) => i.severity === 'error').length}) — {t('import.importBlocked')}
            </span>
          </div>
          <div className="mt-3 max-h-64 space-y-2 overflow-y-auto text-xs">
            {report.issues
              .filter((i) => i.severity === 'error')
              .map((iss, idx) => (
                <div key={idx} className="rounded-lg bg-red-50 p-2.5 dark:bg-red-950/40">
                  <div className="font-semibold text-red-900 dark:text-red-200">{iss.message}</div>
                  {iss.remedy && <div className="mt-0.5 text-red-700 dark:text-red-300">วิธีแก้: {iss.remedy}</div>}
                </div>
              ))}
          </div>
        </div>
      )}

      {/* Validation Warnings List (Non-blocking) */}
      {report && report.issues.some((i) => i.severity === 'warning') && (
        <div className="mono-card border-amber-400 p-4 dark:border-amber-700">
          <div className="flex items-center gap-2 font-semibold text-amber-800 dark:text-amber-300">
            <AlertCircle className="h-5 w-5" />
            <span>
              คำเตือน ({report.issues.filter((i) => i.severity === 'warning').length} รายการ) — สามารถนำเข้าได้ แต่ควรตรวจสอบ
            </span>
          </div>
          <div className="mt-3 max-h-56 space-y-2 overflow-y-auto text-xs">
            {report.issues
              .filter((i) => i.severity === 'warning')
              .map((iss, idx) => (
                <div key={idx} className="rounded-lg bg-amber-50 p-2.5 dark:bg-amber-950/40">
                  <div className="font-semibold text-amber-900 dark:text-amber-200">{iss.message}</div>
                  {iss.remedy && <div className="mt-0.5 text-amber-800 dark:text-amber-300">หมายเหตุ: {iss.remedy}</div>}
                </div>
              ))}
          </div>
        </div>
      )}

      {/* Preview Table */}
      {previewFile && previewFile.preview_rows.length > 0 && (
        <div className="mono-card overflow-hidden">
          <div className="flex items-center justify-between border-b border-zinc-200 px-4 py-3 dark:border-zinc-800">
            <div className="text-sm font-semibold">
              {t('import.previewTitle')}: {previewFile.filename} ({previewFile.row_count} แถว)
            </div>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-zinc-100 dark:bg-zinc-800">
                <tr>
                  {previewFile.preview_columns.map((c) => (
                    <th key={c} className="whitespace-nowrap px-3 py-2 font-semibold">
                      {c}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-200 dark:divide-zinc-800">
                {previewFile.preview_rows.map((r, i) => (
                  <tr key={i}>
                    {previewFile.preview_columns.map((c) => (
                      <td key={c} className="whitespace-nowrap px-3 py-2">
                        {r[c]}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}
