import { useEffect, useRef, useState } from 'react'
import {
  getLocations,
  getModelCapabilities,
  postForecast,
} from '../services/api.js'
import HourlyChart from '../components/HourlyChart.jsx'
import DailyChart from '../components/DailyChart.jsx'
import ProductionHeatmap from '../components/ProductionHeatmap.jsx'
import AverageDayProfile from '../components/AverageDayProfile.jsx'
import DisclaimerNote from '../components/DisclaimerNote.jsx'
import { Skeleton } from '../components/Skeleton.jsx'
import { normalizeRecommendations } from '../utils/recommendedHours.js'
import { useCountUp } from '../utils/useCountUp.js'
import { ChevronDownIcon, LockIcon, RefreshIcon } from '../components/Icons.jsx'
import SolarScene3D from '../components/SolarScene3D.jsx'
import SolarCapacityInput from '../components/SolarCapacityInput.jsx'
import SystemAlert from '../components/SystemAlert.jsx'
import { SAMPLE_FORECAST } from '../preview/sampleForecast.js'
import { friendlyModelName } from '../utils/modelLabels.js'

// แหล่งข้อมูลอากาศตามสเปก Project.md §3/§11 — backend ดึงพยากรณ์อากาศจาก Open-Meteo เสมอ
const WEATHER_SOURCE = 'Open-Meteo'

// capacity preset — docs/dataset.md §5 (ข้อสรุปตอบรีวิว PM 2026-10-26):
// โมเดลไม่รับ capacity เป็น feature จึงรองรับเฉพาะขนาดโรงอ้างอิงที่วัดได้จริง
// (ไม่ใช่ nameplate kWp — ห้ามกรอกอิสระตาม Project.md §19 ข้อ 8, ค่านอกรายการ backend ตอบ 422)
// TODO: ย้ายไปอ่านรายการนี้จาก API (artifact metadata) เมื่อ backend เปิด endpoint ให้
const SUPPORTED_CAPACITY_KWP = [23616, 27326]
const CAPACITY_DISCLAIMER =
  'โมเดลสำหรับบ้านฝึกจากข้อมูลวัดจริงของระบบโซลาร์ขนาดเล็กในสหรัฐฯ ' +
  'และยังต้องเก็บข้อมูลบ้านในประเทศไทยเพื่อยืนยันความแม่นยำ'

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

/** เลขมีคอมมาพัน + ทศนิยม 1 ตำแหน่ง (kW / kWh) */
function formatKw(value) {
  return Number.isFinite(value)
    ? value.toLocaleString('th-TH', {
        minimumFractionDigits: 1,
        maximumFractionDigits: 1,
      })
    : '-'
}

function formatKwh(value) {
  return formatKw(value)
}

/**
 * ภาพรวมพยากรณ์ (Project.md §10.1 · ดีไซน์ Figma "Solar-Energy-UI")
 * แสดงผลเฉพาะค่าที่ได้จาก API จริง (Project.md §19 — ห้าม mock ค่าพยากรณ์ใน UI)
 */
export default function Dashboard({
  preview = false,
  onContinueInvestment,
}) {
  const [locations, setLocations] = useState([])
  const [locationsError, setLocationsError] = useState(null)
  const [provinceCode, setProvinceCode] = useState('')
  const [capacityKwp, setCapacityKwp] = useState(3)
  const [capabilities, setCapabilities] = useState(null)
  const [capabilitiesError, setCapabilitiesError] = useState(null)
  const [forecastDays, setForecastDays] = useState(3)

  // โหมดตัวอย่าง: เริ่มด้วยข้อมูลจำลอง (sampleForecast) — ปิดปุ่มส่งจริงไว้
  const [forecast, setForecast] = useState(preview ? SAMPLE_FORECAST : null)
  const [loading, setLoading] = useState(false)
  const [forecastError, setForecastError] = useState(null)
  const [invalidField, setInvalidField] = useState(null)
  const [formLocked, setFormLocked] = useState(false)
  // forecast_id ของรอบที่เพิ่งกดพยากรณ์ — ใช้เลือกว่าครั้งนี้ "มาถึง" ด้วยโมชันหรือไม่
  const [freshId, setFreshId] = useState(null)
  const firstChartRef = useRef(null)
  const shouldRevealResultRef = useRef(false)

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
    getModelCapabilities().then((data) => {
      if (cancelled) return
      setCapabilities(data)
      const range = data?.hourly_capacity_kwp_range
      if (data?.hourly_capacity_feature && Array.isArray(range) && range.length === 2) {
        setCapacityKwp(Number(data?.recommended_capacity_kwp ?? range[0]))
      }
    }).catch((err) => { if (!cancelled) setCapabilitiesError(err.message) })
    return () => { cancelled = true }
  }, [])

  const selectedProvince = locations.find(
    (item) => item.province_code === provinceCode
  )

  async function handleSubmit(event) {
    event.preventDefault()
    if (formLocked) return
    const capacity = Number(capacityKwp)
    const capacityMin = Number(capabilities?.hourly_capacity_kwp_range?.[0] ?? 1)
    const capacityMax = Number(capabilities?.hourly_capacity_kwp_range?.[1] ?? 6)

    if (!provinceCode) {
      setForecastError('กรุณาเลือกจังหวัดที่ต้องการพยากรณ์')
      setInvalidField('province')
      return
    }
    if (!Number.isFinite(capacity) || capacity < capacityMin || capacity > capacityMax) {
      setForecastError(`ขนาดระบบต้องอยู่ระหว่าง ${capacityMin}–${capacityMax} kWp`)
      setInvalidField('capacity')
      requestAnimationFrame(() => document.getElementById('forecast-capacity-kwp')?.focus())
      return
    }

    setLoading(true)
    setForecastError(null)
    setInvalidField(null)
    try {
      const result = await postForecast({
        province_code: provinceCode,
        system_capacity_kwp: capacity,
        forecast_days: forecastDays,
      })
      shouldRevealResultRef.current = true
      setForecast(result)
      setFormLocked(true)
      // ผลใหม่จากปุ่มเท่านั้นที่ "มาถึง" ด้วยโมชัน — เปิดหน้า/สลับแท็บไม่ฉาก
      setFreshId(result.forecast_id)
    } catch (err) {
      // คงผลรอบเดิมไว้บนจอ — error แสดงด้านบนชัดเจนว่า "รอบใหม่พลาด"
      // ไม่ลบข้อมูลเดิมที่ผู้ใช้ยังอ้างอิงอยู่ (app-screens §11)
      setForecastError(err.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (!forecast || !freshId || !shouldRevealResultRef.current) return undefined

    const frame = requestAnimationFrame(() => {
      firstChartRef.current?.scrollIntoView({
        behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches
          ? 'auto'
          : 'smooth',
        block: 'start',
      })
      shouldRevealResultRef.current = false
    })

    return () => cancelAnimationFrame(frame)
  }, [forecast, freshId])

  function handleNewForecast(event) {
    event?.preventDefault()
    event?.stopPropagation()
    shouldRevealResultRef.current = false
    setFormLocked(false)
    setForecast(null)
    setFreshId(null)
    setForecastError(null)
    setInvalidField(null)
    requestAnimationFrame(() => {
      document.getElementById('forecast-form')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    })
  }

  const hasResult = forecast !== null
  const hourly = hasResult ? (forecast.hourly ?? []) : []
  const daily = hasResult ? (forecast.daily ?? []) : []

  // "วันนี้" = วันแรกของผลรายวัน — peak คำนวณจากชั่วโมงของวันนั้นเท่านั้น
  const firstDate = daily[0]?.date ?? null
  const todayHourly = firstDate
    ? hourly.filter((row) => dateOfIso(row.time) === firstDate)
    : hourly
  const peakPoint = todayHourly.reduce(
    (best, row) => (best === null || row.power_kw > best.power_kw ? row : best),
    null
  )
  const recommendation = hasResult
    ? (normalizeRecommendations(forecast.recommended_hours)[0] ?? null)
    : null
  const tomorrowEnergy = daily[1] ?? null

  // รอบนี้ "มาถึง" จากการกดพยากรณ์พอดี — กราฟวาดตัวเอง + peak นับขึ้นหนึ่งครั้ง
  const isFresh =
    hasResult &&
    forecast?.forecast_id != null &&
    String(forecast.forecast_id) === String(freshId)
  const displayedPeak = useCountUp(peakPoint ? peakPoint.power_kw : 0, isFresh)

  // pill progress: กำลังผลิตสูงสุด ÷ กำลังติดตั้ง — ทั้งคู่มาจากผล API จริง (Project.md §19)
  const peakRatioPct =
    peakPoint &&
    Number.isFinite(forecast?.system_capacity_kwp) &&
    forecast.system_capacity_kwp > 0
      ? (peakPoint.power_kw / forecast.system_capacity_kwp) * 100
      : null
  const peakRatioLabel = peakRatioPct !== null
    ? peakRatioPct.toLocaleString('th-TH', {
        minimumFractionDigits: 1,
        maximumFractionDigits: 1,
      })
    : '-'
  const productionLevel = peakRatioPct === null
    ? '-'
    : peakRatioPct >= 80
      ? 'สูงมาก'
      : peakRatioPct >= 60
        ? 'สูง'
        : peakRatioPct >= 35
          ? 'ปานกลาง'
          : 'ต่ำ'

  // จังหวะการผลิตวันนี้ — จำนวนชั่วโมงที่ผลิตตั้งแต่ 50% ของ peak ของวันแรก
  const strongHours = peakPoint
    ? todayHourly.filter((row) => row.power_kw >= peakPoint.power_kw * 0.5)
        .length
    : 0

  return (
    <>
      {/* Hero: eyebrow จากข้อมูลจริงของหน้า + หัวเรื่องใหญ่ + ภาพประกอบโรงไฟฟ้า */}
      <header className="hero">
        <div className="hero-copy">
          <p className="hero-eyebrow"><span aria-hidden="true" /> Solar Intelligence สำหรับบ้านไทย</p>
          <h1 className="hero-title">
            <span>พยากรณ์ไฟฟ้าโซลาร์</span>
            <span>สำหรับบ้าน</span>
          </h1>
          <p className="hero-sub">
            ประเมินไฟที่บ้านผลิตได้ และเลือกเวลาใช้เครื่องใช้ไฟฟ้าให้เหมาะกับแดด
          </p>
          <div className="hero-trust" aria-label="ข้อมูลระบบ">
            <span>ข้อมูลอากาศ Open-Meteo</span>
            <span>เวลา Asia/Bangkok</span>
            <span>โมเดล ML ที่ตรวจสอบผลได้</span>
          </div>
        </div>
        <div className="hero-art">
          <SolarScene3D
            capacityKwp={Number(capacityKwp)}
            province={selectedProvince?.province_name_th ?? selectedProvince?.province ?? 'ประเทศไทย'}
          />
        </div>
      </header>

      <section className="card forecast-guide" aria-labelledby="forecast-guide-title">
        <div className="forecast-guide-heading">
          <div>
            <span className="eyebrow">คู่มือใช้งาน</span>
            <h2 id="forecast-guide-title">เริ่มพยากรณ์ใน 3 ขั้นตอน</h2>
          </div>
          <p>ใช้เวลาไม่ถึงหนึ่งนาที</p>
        </div>
        <ol className="start-steps">
          <li><span>1</span><div><strong>เลือกจังหวัด</strong><small>ใช้สภาพอากาศของพื้นที่</small></div></li>
          <li><span>2</span><div><strong>ระบุขนาดระบบ</strong><small>เลือกขนาดยอดนิยมหรือกรอกเอง</small></div></li>
          <li><span>3</span><div><strong>กดพยากรณ์</strong><small>ดูกราฟรายชั่วโมงและพลังงานรายวัน</small></div></li>
        </ol>
      </section>

      <form
        id="forecast-form"
        className={`card forecast-form${formLocked ? ' is-locked' : ''}`}
        onSubmit={handleSubmit}
        noValidate
      >
        <div className="forecast-form-title">
          <div>
            <span className="eyebrow">ตั้งค่าการพยากรณ์</span>
            <h2>ข้อมูลบ้านของคุณ</h2>
          </div>
          {formLocked ? (
            <div className="forecast-locked-status" role="status">
              <span className="forecast-lock-icon"><LockIcon size={16} /></span>
              <span>
                <strong>ข้อมูลรอบนี้ถูกล็อกแล้ว</strong>
                <small>กด “เริ่มพยากรณ์ใหม่” ก่อนแก้ไขข้อมูล</small>
              </span>
            </div>
          ) : (
            <p>กรอกเพียง 3 ส่วน ระบบจะใช้ข้อมูลอากาศและโมเดลที่ฝึกแล้วเพื่อสร้างผลพยากรณ์</p>
          )}
        </div>
        <div className="forecast-form-row">
          <label className="field">
            <span className="field-label"><b>1</b> จังหวัดที่ติดตั้ง</span>
            <span className="field-control">
              <select
                value={provinceCode}
                onChange={(event) => setProvinceCode(event.target.value)}
                disabled={loading || formLocked || locationsError !== null}
                aria-label="จังหวัด"
                aria-invalid={invalidField === 'province' || undefined}
              >
                {locationsError && (
                  <option value="">โหลดรายชื่อจังหวัดไม่สำเร็จ</option>
                )}
                {!locationsError && locations.length === 0 && (
                  <option value="">กำลังโหลด…</option>
                )}
                {locations.map((location) => (
                  <option
                    key={location.province_code}
                    value={location.province_code}
                  >
                    {location.province_name_th ??
                      location.province ??
                      location.province_code}
                  </option>
                ))}
              </select>
              <span className="field-suffix" aria-hidden="true"><ChevronDownIcon size={14} /></span>
            </span>
          </label>

        {!capabilities?.hourly_capacity_feature && (
          <label className="field">
            กำลังสูงสุดของโรงอ้างอิง (kW)
            <span className="field-control">
            <select
              value={capacityKwp}
              onChange={(event) => setCapacityKwp(Number(event.target.value))}
              disabled={loading || formLocked}
              aria-label="กำลังสูงสุดของโรงอ้างอิง"
            >
              {SUPPORTED_CAPACITY_KWP.map((kwp, index) => (
                <option key={kwp} value={kwp}>
                  {`โรงไฟฟ้าอ้างอิง ${String.fromCharCode(65 + index)} · ${kwp.toLocaleString('th-TH')} kW`}
                </option>
              ))}
            </select>
              <span className="field-suffix" aria-hidden="true"><ChevronDownIcon size={14} /></span>
            </span>
          </label>
        )}

        <label className="field">
          <span className="field-label"><b>3</b> ช่วงเวลาที่ต้องการดู</span>
          <span className="field-control">
            <select
              value={forecastDays}
              onChange={(event) => setForecastDays(Number(event.target.value))}
              disabled={loading || formLocked}
              aria-label="จำนวนวันพยากรณ์"
            >
              {[1, 2, 3, 4, 5, 6, 7].map((days) => (
                <option key={days} value={days}>
                  {days} วัน
                </option>
              ))}
            </select>
            <span className="field-suffix" aria-hidden="true">
              <ChevronDownIcon size={14} />
            </span>
          </span>
        </label>

        {formLocked ? (
          <button
            type="button"
            className="button-new-forecast"
            onClick={handleNewForecast}
          >
            <RefreshIcon size={17} />
            <span>เริ่มพยากรณ์ใหม่</span>
          </button>
        ) : (
          <button
            type="submit"
            className="button-primary"
            disabled={loading || preview || !capabilities}
            title={
              preview ? 'โหมดตัวอย่าง — ยังเรียกพยากรณ์จริงไม่ได้' : undefined
            }
          >
            <span className="btn-label">
              {loading
                ? 'กำลังพยากรณ์…'
                : preview
                  ? 'โหมดตัวอย่าง'
                  : 'พยากรณ์การผลิตไฟฟ้า'}
            </span>
          </button>
        )}
        </div>

        {capabilities?.hourly_capacity_feature && (
          <SolarCapacityInput
            value={capacityKwp}
            onChange={setCapacityKwp}
            min={capabilities.hourly_capacity_kwp_range?.[0] ?? 1}
            max={capabilities.hourly_capacity_kwp_range?.[1] ?? 6}
            disabled={loading || formLocked}
            invalid={invalidField === 'capacity'}
            idPrefix="forecast-capacity"
          />
        )}
      </form>

      {capabilitiesError && (
        <SystemAlert title="โหลดข้อมูลขนาดระบบไม่สำเร็จ">{capabilitiesError}</SystemAlert>
      )}

      <details className="model-note">
        <summary>ขอบเขตและข้อจำกัดของโมเดล</summary>
        <p>
          {capabilities?.disclaimer || CAPACITY_DISCLAIMER}{' '}
          {capabilities?.hourly_capacity_feature ? `รองรับระบบบ้าน ${capabilities.hourly_capacity_kwp_range?.[0]}–${capabilities.hourly_capacity_kwp_range?.[1]} kWp ตามช่วงข้อมูลวัดจริง` : 'ขนาดระบบรองรับเฉพาะสเกลโรงอ้างอิงที่มีข้อมูลวัดจริง ไม่ใช่ nameplate kWp'}
        </p>
      </details>

      {locationsError && (
        <SystemAlert title="โหลดรายชื่อจังหวัดไม่สำเร็จ">{locationsError}</SystemAlert>
      )}
      {forecastError && (
        <SystemAlert>{forecastError}</SystemAlert>
      )}
      {loading && !hasResult && (
        <div className="card results-skeleton" role="status">
          <span className="sr-only">กำลังประมวลผลพยากรณ์…</span>
          <div className="skel-meta">
            <Skeleton w="18%" h={12} />
            <Skeleton w="18%" h={12} />
            <Skeleton w="18%" h={12} />
            <Skeleton w="18%" h={12} />
          </div>
          <Skeleton h={216} />
        </div>
      )}
      {loading && hasResult && (
        <p className="state-loading" role="status">
          กำลังพยากรณ์รอบใหม่…
        </p>
      )}

      {hasResult && (
        <div className="results-flow">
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
              <strong>
                {Number.isFinite(forecast.system_capacity_kwp)
                  ? `${forecast.system_capacity_kwp.toLocaleString('th-TH')} kWp`
                  : '-'}
              </strong>
            </div>
            <div className="meta-cell">
              <small>โมเดล</small>
              <strong title={forecast.model_version ?? undefined}>
                {friendlyModelName(forecast.model_version)}
              </strong>
            </div>
          </div>

          {/* คอลัมน์หลัก: กราฟทั้งสอง · rail ขวา: ค่าสำคัญ + ข้อจำกัด (blueprint ของ overview) */}
          <div className="results-grid">
            <div className="results-main">
              <article className="card forecast-first-chart" ref={firstChartRef}>
                <div className="card-header">
                  <div>
                    <h2>กำลังผลิตรายชั่วโมง</h2>
                    <p className="card-sub">แนวโน้มกำลังผลิตที่คาดการณ์ (kW)</p>
                  </div>
                  <span className="badge">{forecastDays} วัน</span>
                </div>
                <div className="chart-stat">
                  <p className="side-label">กำลังผลิตสูงสุดวันนี้</p>
                  <div className="big-stat">
                    <span className="sr-only">
                      {peakPoint ? `${formatKw(peakPoint.power_kw)} kW` : '-'}
                    </span>
                    <span aria-hidden="true">
                      {peakPoint ? formatKw(displayedPeak) : '-'}
                      <span className="unit">kW</span>
                    </span>
                  </div>
                </div>
                <HourlyChart data={hourly} animate={isFresh} />
              </article>

              <article className="card forecast-next-step">
                <div>
                  <span className="eyebrow">ขั้นตอนถัดไป</span>
                  <h2>ดูต่อว่าระบบนี้คุ้มทุนหรือไม่</h2>
                  <p>
                    ระบบจะนำจังหวัด ขนาดโซลาร์ และรอบพยากรณ์นี้ไปให้ คุณกรอกค่าใช้จ่ายจริงเพิ่มเองในหน้าถัดไป
                  </p>
                </div>
                <button
                  type="button"
                  className="button-primary"
                  disabled={preview || typeof onContinueInvestment !== 'function'}
                  onClick={() => onContinueInvestment({
                    forecastId: forecast.forecast_id,
                    provinceCode,
                    provinceName: selectedProvince?.province_name_th ?? forecast.province,
                    capacityKwp: forecast.system_capacity_kwp,
                  })}
                >
                  ประเมินความคุ้มทุนต่อ
                </button>
              </article>

              <article className="card">
                <div className="card-header">
                  <div>
                    <h2>รูปทรงการผลิตในหนึ่งวัน</h2>
                    <p className="card-sub">ดูช่วงเช้า–เที่ยง–เย็นจากค่าเฉลี่ยทุกวัน</p>
                  </div>
                  <span className="badge">โปรไฟล์ 24 ชั่วโมง</span>
                </div>
                <AverageDayProfile data={hourly} />
              </article>

              <article className="card">
                <div className="card-header">
                  <div>
                    <h2>พลังงานรายวัน</h2>
                    <p className="card-sub">ผลจากโมเดลพยากรณ์รายวัน (kWh)</p>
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
                          <strong>
                            {formatKwh(tomorrowEnergy.energy_kwh)} kWh
                          </strong>
                          <small>{tomorrowEnergy.date}</small>
                        </div>
                      )}
                    </div>
                    <DailyChart data={daily} animate={isFresh} />
                  </>
                ) : (
                  <p className="state-empty">
                    ยังไม่มีข้อมูลพลังงานรายวันจาก API
                  </p>
                )}
              </article>

              <article className="card">
                <div className="card-header">
                  <div>
                    <h2>ช่วงเวลาที่ผลิตไฟได้ดี</h2>
                    <p className="card-sub">เปรียบเทียบความเข้มของกำลังผลิตในแต่ละชั่วโมง</p>
                  </div>
                  <span className="badge">วัน × ชั่วโมง</span>
                </div>
                <ProductionHeatmap data={hourly} />
              </article>
            </div>

            <div className="results-side">
              <article className="card">
                <div className="card-header">
                  <div>
                    <h2>อ่านค่าพยากรณ์</h2>
                    <p className="card-sub">สรุปค่าสำคัญของวันนี้</p>
                  </div>
                </div>

                {peakRatioPct !== null && (
                  <div className="gauge-block">
                    <p className="side-label">
                      กำลังผลิตสูงสุดเทียบกำลังติดตั้ง
                    </p>
                    <div
                      className="gauge-pill"
                      role="img"
                      aria-label={`กำลังผลิตสูงสุดคิดเป็น ${peakRatioLabel}% ของกำลังติดตั้ง`}
                    >
                      <div
                        className="gauge-fill"
                        style={{ width: `${Math.min(peakRatioPct, 100)}%` }}
                      >
                        {peakRatioPct >= 18 && (
                          <span className="num">{peakRatioLabel}%</span>
                        )}
                      </div>
                      {peakRatioPct < 18 && (
                        <span className="gauge-label-aside num">
                          {peakRatioLabel}%
                        </span>
                      )}
                    </div>
                  </div>
                )}

                {peakPoint && Number.isFinite(forecast?.system_capacity_kwp) && (
                  <>
                    <div className="kv-row">
                      <span>ค่าที่ใช้คำนวณ</span>
                      <strong>
                        {peakPoint.power_kw.toLocaleString('th-TH', {
                          minimumFractionDigits: 2,
                          maximumFractionDigits: 2,
                        })}{' '}
                        kW ÷ {forecast.system_capacity_kwp.toLocaleString('th-TH', {
                          minimumFractionDigits: 2,
                          maximumFractionDigits: 2,
                        })}{' '}
                        kWp
                      </strong>
                    </div>
                    <div className="kv-row">
                      <span>ระดับกำลังผลิตสูงสุด</span>
                      <strong>{productionLevel}</strong>
                    </div>
                  </>
                )}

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

                {strongHours > 0 && (
                  <div className="gauge-block">
                    <p className="side-label">จังหวะการผลิตวันนี้</p>
                    <div
                      className="tick-strip"
                      role="img"
                      aria-label={`ชั่วโมงที่กำลังผลิตตั้งแต่ 50% ของระดับสูงสุดวันนี้: ${strongHours} จาก ${todayHourly.length} ชั่วโมง`}
                    >
                      {todayHourly.map((row) => (
                        <span
                          key={row.time}
                          className={`tick${
                            peakPoint &&
                            row.power_kw >= peakPoint.power_kw * 0.5
                              ? ' on'
                              : ''
                          }`}
                        />
                      ))}
                    </div>
                    <p className="side-note">
                      แต่ละขีด = 1 ชั่วโมง · ขีดเข้ม = ผลิตตั้งแต่ 50%
                      ของระดับสูงสุด
                    </p>
                  </div>
                )}

                {recommendation && (
                  <div className="recommend-box">
                    <strong>
                      แนะนำใช้ไฟช่วง {recommendation.start}–{recommendation.end}{' '}
                      น.
                    </strong>
                    <small>
                      {recommendation.reason ??
                        'อิงกำลังผลิตรายชั่วโมงในช่วงเดียวกัน'}
                    </small>
                  </div>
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
                  <li>
                    โมเดลฝึกจากชุดข้อมูลโรงไฟฟ้าโซลาร์ในต่างประเทศ
                    ยังไม่ได้ยืนยันความแม่นยำกับระบบจริงในประเทศไทย
                  </li>
                  <li>
                    ค่าพลังงานรายวันมาจากโมเดลรายวันโดยตรง
                    อาจไม่รวมกับกราฟรายชั่วโมงพอดี
                  </li>
                  <li>
                    คำแนะนำช่วงเวลาใช้ไฟเป็นแนวทางวางแผน
                    ไม่ใช่การรับประกันว่าค่าไฟจะลดลงจริง
                  </li>
                </ul>
              </article>
            </div>
          </div>
        </div>
      )}
    </>
  )
}
