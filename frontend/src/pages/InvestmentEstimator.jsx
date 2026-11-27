import { useEffect, useState } from 'react'
import { getLocations, postInvestmentEstimate } from '../services/api.js'
import DisclaimerNote from '../components/DisclaimerNote.jsx'
import { ChevronDownIcon } from '../components/Icons.jsx'
import InvestmentVisuals from '../components/InvestmentVisuals.jsx'
import ScenarioComparisonChart from '../components/ScenarioComparisonChart.jsx'
import { friendlyModelName } from '../utils/modelLabels.js'
import SolarCapacityInput from '../components/SolarCapacityInput.jsx'
import SelfConsumptionPicker from '../components/SelfConsumptionPicker.jsx'
import InvestmentScene3D from '../components/InvestmentScene3D.jsx'
import SystemAlert from '../components/SystemAlert.jsx'

const INITIAL_FORM = {
  province_code: '',
  system_capacity_kwp: 3,
  installation_cost_thb: '',
  monthly_electricity_bill_thb: '',
  electricity_rate_thb_per_kwh: '',
  self_consumption_pct: '',
  roof_shading_pct: '',
  roof_orientation: 'south',
}

const ORIENTATIONS = [
  ['south', 'ทิศใต้'],
  ['east_west', 'ตะวันออก / ตะวันตก'],
  ['flat', 'หลังคาราบ'],
  ['north', 'ทิศเหนือ'],
]

const REQUIRED_NUMBER_FIELDS = [
  ['system_capacity_kwp', 'ขนาดระบบ', 1, 6],
  ['installation_cost_thb', 'ราคาติดตั้งรวม', 37000, 373000],
  ['monthly_electricity_bill_thb', 'ค่าไฟเฉลี่ยต่อเดือน', 800, 12000],
  ['electricity_rate_thb_per_kwh', 'ค่าไฟต่อหน่วย', 3.2, 6.5],
  ['self_consumption_pct', 'สัดส่วนใช้ไฟเอง', 30, 95],
  ['roof_shading_pct', 'เงาบังหลังคา', 0, 40],
]

function number(value, digits = 0) {
  return Number.isFinite(value)
    ? value.toLocaleString('th-TH', {
        minimumFractionDigits: digits,
        maximumFractionDigits: digits,
      })
    : '-'
}

export default function InvestmentEstimator({ initialContext = null }) {
  const [locations, setLocations] = useState([])
  const [form, setForm] = useState(INITIAL_FORM)
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [invalidField, setInvalidField] = useState(null)
  const [scenarios, setScenarios] = useState([])
  const linkedToForecast = Boolean(initialContext?.forecastId)

  useEffect(() => {
    if (!linkedToForecast) return
    setForm({
      ...INITIAL_FORM,
      province_code: initialContext.provinceCode ?? '',
      system_capacity_kwp: initialContext.capacityKwp ?? 3,
    })
    setResult(null)
    setScenarios([])
    setError(null)
    setInvalidField(null)
  }, [initialContext?.handoffKey, linkedToForecast])

  useEffect(() => {
    let cancelled = false
    getLocations()
      .then((data) => {
        if (cancelled) return
        const items = Array.isArray(data) ? data : (data?.locations ?? [])
        setLocations(items)
        if (items.length > 0) {
          setForm((current) => ({
            ...current,
            province_code: current.province_code || items[0].province_code,
          }))
        }
      })
      .catch((reason) => !cancelled && setError(reason.message))
    return () => { cancelled = true }
  }, [])

  function update(event) {
    const { name, value } = event.target
    setForm((current) => ({
      ...current,
      [name]: value,
    }))
    if (invalidField === name) setInvalidField(null)
  }

  async function submit(event) {
    event.preventDefault()
    if (!form.province_code) {
      setInvalidField('province_code')
      setError('กรุณาเลือกจังหวัดที่ติดตั้ง')
      return
    }
    for (const [name, label, min, max] of REQUIRED_NUMBER_FIELDS) {
      const rawValue = form[name]
      const value = Number(rawValue)
      if (rawValue === '' || !Number.isFinite(value)) {
        setInvalidField(name)
        setError(`กรุณากรอก${label}`)
        requestAnimationFrame(() => {
          const target = name === 'system_capacity_kwp'
            ? document.getElementById('investment-capacity-kwp')
            : document.querySelector(`[name="${name}"]`)
          target?.focus()
        })
        return
      }
      if (value < min || value > max) {
        setInvalidField(name)
        setError(`${label}ต้องอยู่ระหว่าง ${min.toLocaleString('th-TH')}–${max.toLocaleString('th-TH')}`)
        requestAnimationFrame(() => {
          const target = name === 'system_capacity_kwp'
            ? document.getElementById('investment-capacity-kwp')
            : document.querySelector(`[name="${name}"]`)
          target?.focus()
        })
        return
      }
    }
    setLoading(true)
    setError(null)
    setInvalidField(null)
    try {
      const request = {
        forecast_id: initialContext?.forecastId ?? null,
        province_code: form.province_code,
        system_capacity_kwp: Number(form.system_capacity_kwp),
        installation_cost_thb: Number(form.installation_cost_thb),
        monthly_electricity_bill_thb: Number(form.monthly_electricity_bill_thb),
        electricity_rate_thb_per_kwh: Number(form.electricity_rate_thb_per_kwh),
        self_consumption_pct: Number(form.self_consumption_pct),
        roof_shading_pct: Number(form.roof_shading_pct),
        roof_orientation: form.roof_orientation,
      }
      const nextResult = await postInvestmentEstimate(request)
      setResult(nextResult)
      setScenarios((current) => {
        const next = [
          ...current,
          {
            ...nextResult,
            id: `${Date.now()}-${current.length}`,
            label: `แบบ ${current.length + 1}`,
            capacity_kwp: form.system_capacity_kwp,
            installation_cost_thb: form.installation_cost_thb,
          },
        ]
        return next.slice(-4).map((scenario, index) => ({
          ...scenario,
          label: `แบบ ${index + 1}`,
        }))
      })
    } catch (reason) {
      setError(reason.message)
    } finally {
      setLoading(false)
    }
  }

  const selectedLocation = locations.find((location) => location.province_code === form.province_code)

  return (
    <>
      <section className="investment-hero-3d">
        <div className="investment-hero-copy">
          <span className="investment-hero-eyebrow"><i aria-hidden="true" /> แบบจำลองการลงทุนโซลาร์สำหรับบ้าน</span>
          <h1>
            <span>ประเมินความคุ้มทุน</span>
            <span>ติดโซลาร์บ้าน</span>
          </h1>
          <p>
            กรอกข้อมูลจากบิลค่าไฟและใบเสนอราคา แล้วให้โมเดล ML ทำนายผลผลิต เงินประหยัด และปีคืนทุน
          </p>
          <div className="investment-hero-chips">
            <span>โมเดล ML ที่ตรวจสอบได้</span>
            <span>เปรียบเทียบได้สูงสุด 4 แบบ</span>
            <span>{selectedLocation?.province_name_th ?? 'เลือกจังหวัด'}</span>
          </div>
        </div>
        <InvestmentScene3D form={form} result={result} />
      </section>

      <div className="investment-layout">
        <form className="card investment-form" onSubmit={submit} noValidate>
          <div className="investment-form-header">
            <div>
              <span className="eyebrow">ข้อมูลสำหรับโมเดล</span>
              <h2>สร้างสถานการณ์ลงทุน</h2>
              <p>ใช้ข้อมูลจริงจากใบเสนอราคาและบิลค่าไฟ เพื่อให้ผลประเมินใกล้เคียงบ้านของคุณมากที่สุด</p>
            </div>
            <span className="investment-form-badge">3 ขั้นตอน</span>
          </div>

          {linkedToForecast && (
            <div className="investment-handoff-note" role="status">
              <span>ต่อจากผลพยากรณ์รอบ #{initialContext.forecastId}</span>
              <strong>
                {initialContext.provinceName ?? selectedLocation?.province_name_th ?? 'จังหวัดเดิม'} ·{' '}
                {Number(initialContext.capacityKwp).toLocaleString('th-TH')} kWp
              </strong>
              <small>จังหวัดและขนาดระบบถูกยึดตามรอบพยากรณ์ ค่าใช้จ่ายด้านล่างให้กรอกจากข้อมูลจริงของคุณ</small>
            </div>
          )}

          <p className="required-note"><span aria-hidden="true">*</span> จำเป็นต้องกรอก</p>

          <fieldset className="form-section">
            <legend><span>1</span> พื้นที่และขนาดระบบ</legend>
            <div className="form-grid form-grid-single">
              <label className="field">
                <span>จังหวัด <RequiredMark /></span>
                <span className="field-control">
                  <select name="province_code" value={form.province_code} onChange={update} required disabled={linkedToForecast || loading} aria-invalid={invalidField === 'province_code' || undefined}>
                    {locations.map((location) => (
                      <option key={location.province_code} value={location.province_code}>
                        {location.province_name_th}
                      </option>
                    ))}
                  </select>
                  <span className="field-suffix"><ChevronDownIcon size={14} /></span>
                </span>
              </label>
            </div>
            <SolarCapacityInput
              value={form.system_capacity_kwp}
              onChange={(value) => {
                setForm((current) => ({ ...current, system_capacity_kwp: value }))
                if (invalidField === 'system_capacity_kwp') setInvalidField(null)
              }}
              min={1}
              max={6}
              disabled={loading}
              locked={linkedToForecast}
              invalid={invalidField === 'system_capacity_kwp'}
              idPrefix="investment-capacity"
            />
          </fieldset>

          <fieldset className="form-section">
            <legend><span>2</span> ค่าใช้จ่ายและการใช้ไฟ</legend>
            <div className="form-grid">
              <NumberField invalid={invalidField === 'installation_cost_thb'} label="ราคาติดตั้งรวม (บาท)" hint="จากใบเสนอราคารวมอุปกรณ์" placeholder="เช่น 145000" name="installation_cost_thb" value={form.installation_cost_thb} min={37000} max={373000} step={1000} onChange={update} />
              <NumberField invalid={invalidField === 'monthly_electricity_bill_thb'} label="ค่าไฟเฉลี่ยต่อเดือน (บาท)" hint="ใช้ค่าเฉลี่ย 3–6 เดือน" placeholder="เช่น 3200" name="monthly_electricity_bill_thb" value={form.monthly_electricity_bill_thb} min={800} max={12000} step={100} onChange={update} />
              <NumberField invalid={invalidField === 'electricity_rate_thb_per_kwh'} label="ค่าไฟต่อหน่วย (บาท/kWh)" hint="ดูจากบิลล่าสุด" placeholder="เช่น 4.20" name="electricity_rate_thb_per_kwh" value={form.electricity_rate_thb_per_kwh} min={3.2} max={6.5} step={0.1} onChange={update} />
            </div>
            <SelfConsumptionPicker
              value={form.self_consumption_pct}
              invalid={invalidField === 'self_consumption_pct'}
              disabled={loading}
              onChange={(value) => {
                setForm((current) => ({ ...current, self_consumption_pct: value }))
                if (invalidField === 'self_consumption_pct') setInvalidField(null)
              }}
            />
          </fieldset>

          <fieldset className="form-section">
            <legend><span>3</span> สภาพหลังคา</legend>
            <div className="form-grid">
              <NumberField invalid={invalidField === 'roof_shading_pct'} label="เงาบังหลังคาโดยประมาณ (%)" hint="0% คือไม่มีเงาบัง" placeholder="เช่น 10" name="roof_shading_pct" value={form.roof_shading_pct} min={0} max={40} step={1} onChange={update} />
              <label className="field">
                <span>ทิศหลังคาหลัก <RequiredMark /></span>
                <span className="field-control">
                  <select name="roof_orientation" value={form.roof_orientation} onChange={update}>
                    {ORIENTATIONS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                  </select>
                  <span className="field-suffix"><ChevronDownIcon size={14} /></span>
                </span>
                <small className="field-hint">เลือกด้านที่ติดตั้งแผงส่วนใหญ่</small>
              </label>
            </div>
          </fieldset>

          <button className="button-primary" type="submit" disabled={loading || !form.province_code}>
            {loading ? 'โมเดลกำลังประเมิน…' : 'ประเมินด้วยโมเดล ML'}
          </button>
          {error && <SystemAlert>{error}</SystemAlert>}
        </form>

        <section className={`investment-results${result ? '' : ' is-empty'}`} aria-live="polite">
          {!result && !loading && (
            <div className="card investment-empty-state">
              <div className="empty-orbit" aria-hidden="true"><span>฿</span></div>
              <span className="eyebrow">รอข้อมูลจากคุณ</span>
              <h2>ผลประเมินจะแสดงตรงนี้</h2>
              <p>กรอกข้อมูลทั้ง 3 ขั้นตอนแล้วกด “ประเมินด้วยโมเดล ML” เพื่อดูผลผลิต เงินประหยัด และระยะคืนทุน</p>
              <ul className="empty-prep-list">
                <li><strong>ใบเสนอราคา</strong><small>ราคาติดตั้งรวมและขนาดแผงรวม (kWp)</small></li>
                <li><strong>บิลค่าไฟ</strong><small>ค่าเฉลี่ย 3–6 เดือนล่าสุด และค่าไฟต่อหน่วย</small></li>
                <li><strong>บ้านของคุณ</strong><small>ลักษณะใช้ไฟกลางวัน ทิศหลังคา และเงาบัง</small></li>
              </ul>
              <div className="empty-result-list">
                <span>ผลผลิตต่อปี</span>
                <span>เงินประหยัด</span>
                <span>ระยะคืนทุน</span>
              </div>
            </div>
          )}
          {result && (
            <>
              <article className={`card verdict-card ${result.is_worthwhile ? 'is-positive' : 'is-caution'}`}>
                <span className="eyebrow">ผลจำแนกจากโมเดล</span>
                <h2>{result.is_worthwhile ? 'มีแนวโน้มคุ้มทุนในเกณฑ์อ้างอิง' : 'ควรทบทวนราคาและรูปแบบการใช้ไฟ'}</h2>
                <p>ความน่าจะเป็นความคุ้มทุน {number(result.worthwhile_probability * 100, 1)}%</p>
              </article>
              <div className="investment-kpis">
                <Kpi label="ผลิตไฟต่อปี" value={number(result.annual_generation_kwh, 0)} unit="kWh/ปี" />
                <Kpi label="ประหยัดต่อปี" value={number(result.annual_savings_thb, 0)} unit="บาท/ปี" />
                <Kpi label="ระยะคืนทุน" value={number(result.payback_years, 1)} unit="ปี" />
              </div>
              <InvestmentVisuals result={result} />
              {scenarios.length === 1 && (
                <p className="compare-hint">
                  อยากเห็นความต่าง? ลองเปลี่ยนขนาดระบบ ราคา หรือสัดส่วนใช้ไฟเอง แล้วกดประเมินอีกครั้ง
                </p>
              )}
              <article className="card">
                <div className="info-kv"><strong>จังหวัด</strong><span>{result.province}</span></div>
                <div className="info-kv">
                  <strong>โมเดลที่ใช้</strong>
                  <span title={`${result.model_name} · ${result.model_version}`}>
                    {friendlyModelName(`${result.model_name}|${result.model_version}`)}
                  </span>
                </div>
                <DisclaimerNote text={result.disclaimer} />
              </article>
            </>
          )}
        </section>
      </div>

      {scenarios.length > 1 && (
        <section className="scenario-section">
          <div className="scenario-section-head">
            <div>
              <h2>ลองปรับตัวเลขแล้วเปรียบเทียบ</h2>
              <p>แก้ข้อมูลด้านบนและประเมินซ้ำ ระบบจะเก็บสูงสุด 4 ทางเลือกล่าสุดไว้เทียบกัน</p>
            </div>
            <button type="button" className="button-secondary" onClick={() => setScenarios([])}>
              ล้างการเปรียบเทียบ
            </button>
          </div>
          <ScenarioComparisonChart scenarios={scenarios} />
        </section>
      )}
    </>
  )
}

function NumberField({ label, hint, invalid = false, ...props }) {
  return (
    <label className="field">
      <span>{label} <RequiredMark /></span>
      <span className="field-control"><input type="number" required aria-invalid={invalid || undefined} {...props} /></span>
      {hint && <small className="field-hint">{hint}</small>}
    </label>
  )
}

function RequiredMark() {
  return <span className="required-mark" aria-hidden="true">*</span>
}

function Kpi({ label, value, unit }) {
  return (
    <article className="card investment-kpi">
      <span>{label}</span>
      <strong className="num">{value}</strong>
      <small>{unit}</small>
    </article>
  )
}
