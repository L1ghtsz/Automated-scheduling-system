export const CATEGORY_DISPLAY: Record<string, string> = {
  สมรรถนะแกนกลาง: 'วิชาสามัญพื้นฐาน',
  สมรรถนะวิชาชีพพื้นฐาน: 'วิชาพื้นฐานวิชาชีพ',
  สมรรถนะวิชาชีพเฉพาะ: 'วิชาเฉพาะสาขา',
  กิจกรรมเสริมหลักสูตร: 'กิจกรรมเสริมหลักสูตร',
}

export function formatCategory(category: string): string {
  return CATEGORY_DISPLAY[category] || category
}

export const CATEGORY_COLOR_HEX: Record<string, string> = {
  สมรรถนะแกนกลาง: '#3b82f6',
  สมรรถนะวิชาชีพพื้นฐาน: '#10b981',
  สมรรถนะวิชาชีพเฉพาะ: '#f59e0b',
  กิจกรรมเสริมหลักสูตร: '#8b5cf6',
}
