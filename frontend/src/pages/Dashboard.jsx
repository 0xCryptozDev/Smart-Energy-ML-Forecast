import { useEffect, useState } from 'react'
import { getLocations, getEgatCapacity, postForecast } from '../services/api.js'
import HourlyChart from '../components/HourlyChart.jsx'
import DailyChart from '../components/DailyChart.jsx'
import DisclaimerNote from '../components/DisclaimerNote.jsx'
import { normalizeRecommendations } from '../utils/recommendedHours.js'
import { SAMPLE_FORECAST } from '../preview/sampleForecast.js'

// แหล่งข้อมูลอากาศตามสเปก Project.md §3/§11 — backend ดึงพยากรณ์อากาศจาก Open-Meteo เสมอ
const WEATHER_SOURCE = 'Open-Meteo'

// capacity preset — docs/dataset.md §5 (ข้อสรุปตอบรีวิว PM 2026-10-26):
// โมเดลไม่รับ capacity เป็น feature จึงรองรับเฉพาะขนาดโรงอ้างอิงที่วัดได้จริง
// (ไม่ใช่ nameplate kWp — ห้ามกรอกอิสระตาม Project.md §19 ข้อ 8, ค่านอกรายการ backend ตอบ 422)
// TODO: ย้ายไปอ่านรายการนี้จาก API (artifact metadata) เมื่อ backend เปิด endpoint ให้
const SUPPORTED_CAPACITY_KWP = [23616, 27326]
const CAPACITY_DISCLAIMER =
  'ค่าพยากรณ์มาจากการจำลองด้วยโมเดล ML ที่ฝึกจากข้อมูลโรงไฟฟ้าในประเทศอินเดีย '
  + 'ไม่ได้มีการตรวจสอบในโรงไฟฟ้าจริงในประเทศไทย '
  + 'ซึ่งไม่ควรนำข้อมูลนี้ไประบุขนาดระบบ kWp ที่แท้จริงได้'

/** ส่วนวันที่ (YYYY-MM-DD) จาก ISO timestamp */
function dateOfIso(iso) {
  return typeof iso === 'string' ? iso.slice(0, 10) : ''
}

/** เวลา HH:MM น. แบบ Asia/Bangkok จาก ISO timestamp */
function timeLabel(iso) {
  if (typeof iso !== 'string') return '-'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return '-'
  return `${date.toLocaleTimeString('th-TH', {
    hour: '2-digit',
    minute: '2-digit',
    timeZone: 'Asia/Bangkok',
  })} น.`
}

function formatKwh(value) {
  return Number.isFinite(value) ? value.toFixed(1) : '-'
}

/**
 * ภาพรวมพยากรณ์ (Project.md §10.1 · ดีไซน์ Figma "Solar-Energy-UI")
 * แสดงผลเฉพาะค่าที่ได้จาก API จริง (Project.md §19 — ห้าม mock ค่าพยากรณ์ใน UI)
 */
export default function Dashboard({ preview = false }) {
  const [locations, setLocations] = useState([])
  const [egatCapacity, setEgatCapacity] = useState(null)
  const [locationsError, setLocationsError] = useState(null)
  const [provinceCode, setProvinceCode] = useState('')
  const [capacityKwp, setCapacityKwp] = useState(SUPPORTED_CAPACITY_KWP[0])
  const [forecastDays, setForecastDays] = useState(3)

  // โหมดตัวอย่าง: เริ่มด้วยข้อมูลจำลอง (sampleForecast) — ปิดปุ่มส่งจริงไว้
  const [forecast, setForecast] = useState(preview ? SAMPLE_FORECAST : null)
  const [loading, setLoading] = useState(false)
  const [forecastError, setForecastError] = useState(null)

  // โหลดรายชื่อจังหวัดจาก GET /api/v1/locations
  useEffect(() => {
    let cancelled = false
    getLocations()
      .then((data) => {
        if (cancelled) return
        const items = Array.isArray(data) ? data : (data?.locations ?? [])
        setLocations(items)
        if (items.length > 0 && !provinceCode) {
          setProvinceCode(items[0].province_code)
        }
      })
      .catch((err) => {
        if (!cancelled) setLocationsError(err.message)
      })
    return () => {
      cancelled = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    let cancelled = false
    getEgatCapacity()
      .then((data) => { if (!cancelled) setEgatCapacity(data) })
      .catch(() => { /* Reference data is optional context; forecasts remain independent. */ })
    return () => { cancelled = true }
  }, [])

  const selectedProvince = locations.find((item) => item.province_code === provinceCode)

  async function handleSubmit(event) {
    event.preventDefault()
    const capacity = Number(capacityKwp)

    if (!provinceCode) {
      setForecastError('กรุณาเลือกจังหวัด')
      return
    }
    if (!Number.isFinite(capacity) || capacity <= 0) {
      setForecastError('กรุณาเลือกขนาดระบบจากรายการที่รองรับ')
      return
    }

    setLoading(true)
    setForecastError(null)
    try {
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
  const hourly = hasResult ? (forecast.hourly ?? []) : []
  const daily = hasResult ? (forecast.daily ?? []) : []

  // "วันนี้" = วันแรกของผลรายวัน — peak คำนวณจากชั่วโมงของวันนั้นเท่านั้น
  const firstDate = daily[0]?.date ?? null
  const todayHourly = firstDate
    ? hourly.filter((row) => dateOfIso(row.time) === firstDate)
    : hourly
  const peakPoint = todayHourly.reduce(
    (best, row) => (best === null || row.power_kw > best.power_kw ? row : best),
    null,
  )
  const recommendation = hasResult
    ? normalizeRecommendations(forecast.recommended_hours)[0] ?? null
    : null
  const tomorrowEnergy = daily[1] ?? null

  return (
    <>
      <div className="page-header">
        <div>
          <h1>ภาพรวมพยากรณ์</h1>
          <p className="page-sub">
            ดูแนวโน้มกำลังผลิตและเลือกช่วงเวลาใช้ไฟฟ้าที่เหมาะกับแดด
          </p>
        </div>
        <span className="page-header-meta">เขตเวลา Asia/Bangkok · UTC+7</span>
      </div>

      <form className="card filter-bar" onSubmit={handleSubmit}>
        <label className="field">
          จังหวัด
          <span className="field-control">
            <select
              value={provinceCode}
              onChange={(event) => setProvinceCode(event.target.value)}
              disabled={loading || locationsError !== null}
              aria-label="จังหวัด"
            >
              {locationsError && <option value="">โหลดรายชื่อจังหวัดไม่สำเร็จ</option>}
              {!locationsError && locations.length === 0 && <option value="">กำลังโหลด…</option>}
              {locations.map((location) => (
                <option key={location.province_code} value={location.province_code}>
                  {location.province_name_th ?? location.province ?? location.province_code}
                </option>
              ))}
            </select>
            <span className="field-suffix" aria-hidden="true">⌄</span>
          </span>
        </label>

        <label className="field">
          กำลังสูงสุดของโรงอ้างอิง (kW)
          <span className="field-control">
            <select
              value={capacityKwp}
              onChange={(event) => setCapacityKwp(Number(event.target.value))}
              disabled={loading}
              aria-label="กำลังสูงสุดของโรงอ้างอิง"
            >
              {SUPPORTED_CAPACITY_KWP.map((kwp, index) => (
                <option key={kwp} value={kwp}>
                  {`โรงไฟฟ้าอ้างอิง ${String.fromCharCode(65 + index)} · ${kwp.toLocaleString('th-TH')} kW`}
                </option>
              ))}
            </select>
            <span className="field-suffix" aria-hidden="true">⌄</span>
          </span>
        </label>

        <label className="field">
          จำนวนวันพยากรณ์
          <span className="field-control">
            <select
              value={forecastDays}
              onChange={(event) => setForecastDays(Number(event.target.value))}
              disabled={loading}
              aria-label="จำนวนวันพยากรณ์"
            >
              {[1, 2, 3, 4, 5, 6, 7].map((days) => (
                <option key={days} value={days}>
                  {days} วัน
                </option>
              ))}
            </select>
            <span className="field-suffix" aria-hidden="true">⌄</span>
          </span>
        </label>

        <button
          type="submit"
          className="button-primary"
          disabled={loading || preview}
          title={preview ? 'โหมดตัวอย่าง — ยังเรียกพยากรณ์จริงไม่ได้' : undefined}
        >
          {loading ? 'กำลังพยากรณ์…' : preview ? 'โหมดตัวอย่าง' : 'พยากรณ์การผลิตไฟฟ้า'}
        </button>
      </form>

      <p className="meta" style={{ margin: '0 0 14px' }}>
        ⚠ {CAPACITY_DISCLAIMER} ขนาดระบบรองรับเฉพาะสเกลโรงอ้างอิงที่มีข้อมูลวัดจริง ไม่ใช่ nameplate kWp
      </p>

      {egatCapacity?.annual?.length > 0 && (() => {
        const latest = egatCapacity.annual[egatCapacity.annual.length - 1]
        return (
          <p className="meta" style={{ margin: '0 0 14px' }}>
            ข้อมูลประกอบจาก กฟผ. ปี {latest.year_be}: กำลังผลิตตามสัญญาของระบบไฟฟ้าทั้งประเทศ{' '}
            {latest.total_mw.toLocaleString('th-TH')} MW (หมวดพลังงานทดแทน{' '}
            {latest.renewable_mw?.toLocaleString('th-TH') ?? '-'} MW) — ไม่ใช่กำลังผลิตโซลาร์รายจังหวัดและไม่ได้ใช้คำนวณผลพยากรณ์
          </p>
        )
      })()}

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
        <>
          {/* แถบ metadata ของผลพยากรณ์ (FR-08: แสดงแหล่งข้อมูล/เวลา/โมเดล) */}
          <div className="card meta-strip">
            <div className="meta-cell">
              <small>แหล่งข้อมูลอากาศ</small>
              <strong>{WEATHER_SOURCE}</strong>
            </div>
            <div className="meta-cell">
              <small>พื้นที่พยากรณ์</small>
              <strong>
                {selectedProvince?.province_name_th ?? forecast.province ?? '-'}
              </strong>
            </div>
            <div className="meta-cell">
              <small>กำลังติดตั้ง</small>
              <strong>{forecast.system_capacity_kwp ?? '-'} kWp</strong>
            </div>
            <div className="meta-cell">
              <small>โมเดล</small>
              <strong>{forecast.model_version ?? 'ไม่ระบุ'}</strong>
            </div>
          </div>

          <div className="grid-chart-side">
            <article className="card">
              <div className="card-header">
                <div>
                  <h2>กำลังผลิตรายชั่วโมง</h2>
                  <p className="card-sub">แนวโน้มกำลังผลิตที่คาดการณ์ · kW</p>
                </div>
                <span className="badge">{forecastDays} วัน</span>
              </div>
              <HourlyChart data={hourly} />
            </article>

            <article className="card">
              <div className="card-header">
                <div>
                  <h2>อ่านค่าพยากรณ์</h2>
                  <p className="card-sub">สรุปค่าสำคัญของวันนี้</p>
                </div>
              </div>

              <p className="side-label">กำลังผลิตสูงสุดวันนี้</p>
              <div className="big-stat">
                {peakPoint ? peakPoint.power_kw.toFixed(1) : '-'}
                <span className="unit">kW</span>
              </div>
              <p className="side-note">กำลังผลิต ณ ชั่วโมงที่คาดว่าสูงสุด</p>

              <div className="kv-row">
                <span>เวลาสูงสุด</span>
                <strong>{peakPoint ? timeLabel(peakPoint.time) : '-'}</strong>
              </div>
              <div className="kv-row">
                <span>พลังงานวันนี้</span>
                <strong>
                  {daily[0] ? `${formatKwh(daily[0].energy_kwh)} kWh` : '-'}
                </strong>
              </div>
              {tomorrowEnergy && (
                <div className="kv-row">
                  <span>พลังงานพรุ่งนี้</span>
                  <strong>{formatKwh(tomorrowEnergy.energy_kwh)} kWh</strong>
                </div>
              )}

              {recommendation && (
                <div className="recommend-box">
                  <span className="rec-icon" aria-hidden="true">☀</span>
                  <div>
                    <strong>
                      แนะนำใช้ไฟช่วง {recommendation.start}–{recommendation.end} น.
                    </strong>
                    <small>
                      {recommendation.reason ?? 'อิงกำลังผลิตรายชั่วโมงในช่วงเดียวกัน'}
                    </small>
                  </div>
                </div>
              )}
            </article>
          </div>

          <div className="grid-two">
            <article className="card">
              <div className="card-header">
                <div>
                  <h2>พลังงานรายวัน</h2>
                  <p className="card-sub">ผลจากโมเดลพยากรณ์รายวัน · kWh</p>
                </div>
                <span className="badge">โมเดลแยก</span>
              </div>

              {daily.length > 0 ? (
                <>
                  <div className="energy-today-tomorrow">
                    <div className="energy-cell">
                      <strong>{formatKwh(daily[0]?.energy_kwh)} kWh</strong>
                      <small>{daily[0]?.date ?? 'วันนี้'}</small>
                    </div>
                    {tomorrowEnergy && (
                      <div className="energy-cell">
                        <strong>{formatKwh(tomorrowEnergy.energy_kwh)} kWh</strong>
                        <small>{tomorrowEnergy.date}</small>
                      </div>
                    )}
                  </div>
                  <DailyChart data={daily} />
                </>
              ) : (
                <p className="state-empty">ยังไม่มีข้อมูลพลังงานรายวันจาก API</p>
              )}
            </article>

            <article className="card">
              <div className="card-header">
                <div>
                  <h2>เกี่ยวกับผลพยากรณ์</h2>
                  <p className="card-sub">ข้อจำกัดที่ควรทราบก่อนใช้งาน</p>
                </div>
              </div>
              <DisclaimerNote text={forecast.disclaimer} />
              <ul className="about-list">
                <li>โมเดลฝึกจากชุดข้อมูลโรงไฟฟ้าโซลาร์ในต่างประเทศ ยังไม่ได้ยืนยันความแม่นยำกับระบบจริงในประเทศไทย</li>
                <li>ค่าพลังงานรายวันมาจากโมเดลรายวันโดยตรง อาจไม่รวมกับกราฟรายชั่วโมงพอดี</li>
                <li>คำแนะนำช่วงเวลาใช้ไฟเป็นแนวทางวางแผน ไม่ใช่การรับประกันว่าค่าไฟจะลดลงจริง</li>
              </ul>
            </article>
          </div>
        </>
      )}
    </>
  )
}
