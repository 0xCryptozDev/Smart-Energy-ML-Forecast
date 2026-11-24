// API client — ใช้ VITE_API_BASE_URL (เช่น http://localhost:8000 จาก .env / docker-compose)
// หากไม่ตั้งค่า จะ fallback ไป Vite dev proxy (/api → http://localhost:8000)
const API_HOST = import.meta.env.VITE_API_BASE_URL
  ? import.meta.env.VITE_API_BASE_URL.replace(/\/+$/, '')
  : ''
const BASE_URL = `${API_HOST}/api/v1`

/**
 * ตัวช่วยเรียก API พร้อมจัดการ error กลาง
 * คืนค่า JSON หากสำเร็จ, throw Error พร้อม message จาก backend หากล้มเหลว
 */
async function request(path, options = {}) {
  let response
  try {
    response = await fetch(`${BASE_URL}${path}`, {
      headers: { 'Content-Type': 'application/json', ...options.headers },
      ...options,
    })
  } catch {
    throw new Error('ไม่สามารถเชื่อมต่อกับเซิร์ฟเวอร์ได้ กรุณาลองใหม่ภายหลัง')
  }

  if (!response.ok) {
    let message = `คำขอล้มเหลว (HTTP ${response.status})`
    try {
      const body = await response.json()
      if (body && typeof body.detail === 'string') {
        message = body.detail
      } else if (body && Array.isArray(body.detail)) {
        // 422 ของ FastAPI: detail เป็น list ของ object (เช่น validation/capacity error)
        // — ดึง msg แต่ละรายการมาแสดงให้ผู้ใช้เห็นสาเหตุจริง (docs/api.md)
        const msgs = body.detail
          .map((item) => (item && typeof item.msg === 'string' ? item.msg : null))
          .filter(Boolean)
        if (msgs.length > 0) message = msgs.join(' · ')
      }
    } catch {
      // response ไม่ใช่ JSON — ใช้ message ตั้งต้น
    }
    throw new Error(message)
  }

  return response.json()
}

/** GET /api/v1/locations — รายชื่อจังหวัดและพิกัดที่รองรับ */
export function getLocations() {
  return request('/locations')
}

/** EGAT national annual contracted capacity; context only, not an ML input. */
export function getEgatCapacity() {
  return request('/reference/egat-capacity')
}

export function getModelCapabilities() {
  return request('/models/capabilities')
}

/** POST /api/v1/forecasts — สร้างผลพยากรณ์ */
export function postForecast(body) {
  return request('/forecasts', {
    method: 'POST',
    body: JSON.stringify(body),
  })
}

/** GET /api/v1/forecasts/{id} — ดูผลพยากรณ์ตาม ID */
export function getForecast(id) {
  return request(`/forecasts/${encodeURIComponent(id)}`)
}

/** GET /api/v1/forecasts — ดูประวัติพยากรณ์ (รองรับ pagination) */
export function getForecastHistory(params = {}) {
  const query = new URLSearchParams(
    Object.entries(params).map(([key, value]) => [key, String(value)]),
  ).toString()
  return request(`/forecasts${query ? `?${query}` : ''}`)
}

/** GET /api/v1/models/metrics — ผลประเมินโมเดล (MAE/RMSE/R²) */
export function getModelMetrics() {
  return request('/models/metrics')
}

/** GET /api/v1/models/evaluation — benchmark แบบเต็มทุก candidate/task */
export function getModelEvaluation() {
  return request('/models/evaluation')
}

/** POST /api/v1/investment/estimate — ทุกผลลัพธ์มาจาก investment model */
export function postInvestmentEstimate(body) {
  return request('/investment/estimate', {
    method: 'POST',
    body: JSON.stringify(body),
  })
}

/** GET /health — สถานะ backend (root path ไม่อยู่ใต้ /api/v1) ใช้แสดงจุดสถานะใน sidebar
 * ใช้ API_HOST เดียวกับ endpoint อื่น — โหมด compose ที่ยิงข้าม origin ตรงเข้า backend
 * ไม่งั้น /health จะโดน frontend server ตอบเอง */
export async function getHealth() {
  let response
  try {
    response = await fetch(`${API_HOST}/health`, { headers: { 'Content-Type': 'application/json' } })
  } catch {
    throw new Error('ไม่สามารถเชื่อมต่อกับเซิร์ฟเวอร์ได้ กรุณาลองใหม่ภายหลัง')
  }
  if (!response.ok) {
    throw new Error(`คำขอล้มเหลว (HTTP ${response.status})`)
  }
  return response.json()
}
