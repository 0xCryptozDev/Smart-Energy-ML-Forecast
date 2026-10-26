import { useEffect, useState } from 'react'
import { getLocations, postForecast } from '../services/api.js'
import HourlyChart from '../components/HourlyChart.jsx'
import DailyChart from '../components/DailyChart.jsx'
import RecommendationCard from '../components/RecommendationCard.jsx'
import DisclaimerNote from '../components/DisclaimerNote.jsx'

/**
 * Forecast Dashboard (Project.md §10.1)
 * - ฟอร์มเลือกจังหวัด + กำลังติดตั้ง (kWp) + ปุ่มพยากรณ์
 * - แสดงผลเฉพาะค่าที่ได้จาก API จริง (Project.md §19 — ห้าม mock ค่าพยากรณ์ใน UI)
 */
export default function Dashboard() {
  const [locations, setLocations] = useState([])
  const [locationsError, setLocationsError] = useState(null)
  const [provinceCode, setProvinceCode] = useState('')
  const [capacityKwp, setCapacityKwp] = useState('')
  const [forecastDays, setForecastDays] = useState(3)

  const [forecast, setForecast] = useState(null)
  const [loading, setLoading] = useState(false)
  const [forecastError, setForecastError] = useState(null)

  // โหลดรายชื่อจังหวัดจาก GET /api/v1/locations
  useEffect(() => {
    let cancelled = false
    getLocations()
      .then((data) => {
        if (cancelled) return
        // GET /locations ตอบ { locations: [...], count } (backend routes.py)
        const items = Array.isArray(data) ? data : (data?.locations ?? [])
        setLocations(items)
        if (items.length > 0) {
          setProvinceCode(items[0].province_code)
        }
      })
      .catch((err) => {
        if (!cancelled) setLocationsError(err.message)
      })
    return () => {
      cancelled = true
    }
  }, [])

  async function handleSubmit(event) {
    event.preventDefault()
    const capacity = Number(capacityKwp)

    if (!provinceCode) {
      setForecastError('กรุณาเลือกจังหวัด')
      return
    }
    if (!Number.isFinite(capacity) || capacity <= 0) {
      setForecastError('กรุณากรอกกำลังติดตั้งเป็นตัวเลขมากกว่า 0')
      return
    }

    setLoading(true)
    setForecastError(null)
    try {
      // TODO: ยืนยันกับ backend/Lead ว่ารองรับ forecast_days และ input capacity หลายขนาดจริง
      // (Project.md §19.8 — ห้ามอ้างว่าทำนายระบุขนาดได้หากไม่มีข้อมูลรองรับ)
      const result = await postForecast({
        province_code: provinceCode,
        system_capacity_kwp: capacity,
        forecast_days: forecastDays,
      })
      setForecast(result)
    } catch (err) {
      setForecast(null)
      setForecastError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const hasResult = forecast !== null && !forecastError

  // KPI คำนวณจากผล API เท่านั้น (Project.md §19 — ห้าม mock หรือใช้สูตรสร้างค่าพยากรณ์)
  const hourly = hasResult ? (forecast.hourly ?? []) : []
  const daily = hasResult ? (forecast.daily ?? []) : []

  const peakPoint = hourly.reduce(
    (best, row) => (best === null || row.power_kw > best.power_kw ? row : best),
    null,
  )

  const peakKw = peakPoint ? peakPoint.power_kw : null
  const peakHourLabel =
    peakPoint && typeof peakPoint.time === 'string' ? peakPoint.time.slice(11, 16) : null
  const todayEnergy = daily[0] ?? null
  const tomorrowEnergy = daily[1] ?? null

  function formatKwh(value) {
    return Number.isFinite(value) ? value.toFixed(1) : '—'
  }

  return (
    <section aria-labelledby="dashboard-title">
      <h2 id="dashboard-title">Forecast Dashboard</h2>

      <form className="forecast-form" onSubmit={handleSubmit}>
        <label>
          จังหวัด
          <select
            value={provinceCode}
            onChange={(event) => setProvinceCode(event.target.value)}
            disabled={loading || locationsError !== null}
          >
            {locationsError && <option value="">โหลดรายชื่อจังหวัดไม่สำเร็จ</option>}
            {!locationsError && locations.length === 0 && <option value="">กำลังโหลด…</option>}
            {locations.map((location) => (
              <option key={location.province_code} value={location.province_code}>
                {location.province_name_th ?? location.province ?? location.province_code}
              </option>
            ))}
          </select>
        </label>

        <label>
          กำลังติดตั้งโซลาร์เซลล์ (kWp)
          <input
            type="number"
            min="0.1"
            step="0.1"
            value={capacityKwp}
            onChange={(event) => setCapacityKwp(event.target.value)}
            placeholder="เช่น 5"
            disabled={loading}
          />
        </label>

        <label>
          จำนวนวันพยากรณ์ล่วงหน้า
          <select
            value={forecastDays}
            onChange={(event) => setForecastDays(Number(event.target.value))}
            disabled={loading}
          >
            {[1, 2, 3, 4, 5, 6, 7].map((days) => (
              <option key={days} value={days}>
                {days} วัน
              </option>
            ))}
          </select>
        </label>

        <button type="submit" disabled={loading}>
          {loading ? 'กำลังพยากรณ์…' : 'พยากรณ์การผลิตไฟฟ้า'}
        </button>
      </form>

      {locationsError && (
        <p role="alert" className="state-error">
          ไม่สามารถโหลดรายชื่อจังหวัดได้: {locationsError}
        </p>
      )}
      {forecastError && (
        <p role="alert" className="state-error">
          เกิดข้อผิดพลาด: {forecastError}
        </p>
      )}
      {loading && <p className="state-loading">กำลังประมวลผลพยากรณ์…</p>}

      {!loading && !hasResult && !forecastError && (
        <p className="state-empty">
          ยังไม่มีผลพยากรณ์ กรุณาเลือกจังหวัด กรอกกำลังติดตั้ง แล้วกด “พยากรณ์การผลิตไฟฟ้า”
        </p>
      )}

      {hasResult && (
        <div className="forecast-result">
          {/* TODO: แสดงเวลาพยากรณ์ล่าสุด (forecast_created_at) เมื่อ backend ส่ง field มา */}
          <p className="meta">
            รุ่นโมเดล (model_version): {forecast.model_version ?? 'ไม่ระบุ'} · timezone:{' '}
            {forecast.timezone ?? 'Asia/Bangkok'}
          </p>

          {/* KPI (Project.md §10.1) — คำนวณจาก forecast.hourly/daily ที่ได้จาก API เท่านั้น */}
          <div className="kpi-grid" data-testid="kpi-grid">
            <div className="kpi-card">
              <span className="kpi-label">กำลังผลิตสูงสุดที่คาดการณ์</span>
              <span className="kpi-value">
                {peakKw !== null ? `${peakKw.toFixed(2)} kW` : '—'}
              </span>
              {peakHourLabel && <span className="kpi-sub">ช่วง {peakHourLabel} น.</span>}
            </div>
            <div className="kpi-card">
              <span className="kpi-label">พลังงานวันนี้</span>
              <span className="kpi-value">
                {todayEnergy ? `${formatKwh(todayEnergy.energy_kwh)} kWh` : '—'}
              </span>
              {todayEnergy?.date && <span className="kpi-sub">as of {todayEnergy.date}</span>}
            </div>
            <div className="kpi-card">
              <span className="kpi-label">พลังงานพรุ่งนี้</span>
              <span className="kpi-value">
                {tomorrowEnergy ? `${formatKwh(tomorrowEnergy.energy_kwh)} kWh` : '—'}
              </span>
              {tomorrowEnergy?.date && (
                <span className="kpi-sub">as of {tomorrowEnergy.date}</span>
              )}
            </div>
            <div className="kpi-card">
              <span className="kpi-label">ชั่วโมงที่ผลิตสูงสุด</span>
              <span className="kpi-value">{peakHourLabel ? `${peakHourLabel} น.` : '—'}</span>
            </div>
          </div>

          <h3>กำลังผลิตรายชั่วโมง (kW)</h3>
          <HourlyChart data={forecast.hourly ?? []} />

          <h3>พลังงานรวมรายวัน (kWh)</h3>
          <DailyChart data={forecast.daily ?? []} />

          <RecommendationCard recommendations={forecast.recommended_hours ?? []} />

          <DisclaimerNote text={forecast.disclaimer} />
        </div>
      )}
    </section>
  )
}
