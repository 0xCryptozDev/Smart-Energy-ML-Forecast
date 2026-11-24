import { useEffect, useState } from 'react'
import { getLocations, postInvestmentEstimate } from '../services/api.js'
import DisclaimerNote from '../components/DisclaimerNote.jsx'
import { ChevronDownIcon } from '../components/Icons.jsx'
import InvestmentVisuals from '../components/InvestmentVisuals.jsx'
import ScenarioComparisonChart from '../components/ScenarioComparisonChart.jsx'
import { friendlyModelName } from '../utils/modelLabels.js'
import SolarCapacityInput from '../components/SolarCapacityInput.jsx'
import InvestmentScene3D from '../components/InvestmentScene3D.jsx'

const INITIAL_FORM = {
  province_code: '',
  system_capacity_kwp: 3,
  installation_cost_thb: 145000,
  monthly_electricity_bill_thb: 3200,
  electricity_rate_thb_per_kwh: 4.2,
  self_consumption_pct: 70,
  roof_shading_pct: 10,
  roof_orientation: 'south',
}

const ORIENTATIONS = [
  ['south', 'ทิศใต้'],
  ['east_west', 'ตะวันออก / ตะวันตก'],
  ['flat', 'หลังคาราบ'],
  ['north', 'ทิศเหนือ'],
]

function number(value, digits = 0) {
  return Number.isFinite(value)
    ? value.toLocaleString('th-TH', {
        minimumFractionDigits: digits,
        maximumFractionDigits: digits,
      })
    : '-'
}

export default function InvestmentEstimator() {
  const [locations, setLocations] = useState([])
  const [form, setForm] = useState(INITIAL_FORM)
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [scenarios, setScenarios] = useState([])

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
    const { name, value, type } = event.target
    setForm((current) => ({
      ...current,
      [name]: type === 'number' ? Number(value) : value,
    }))
  }

  async function submit(event) {
    event.preventDefault()
    setLoading(true)
    setError(null)
    try {
      const request = {
        ...form,
        system_capacity_kwp: Number(form.system_capacity_kwp),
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
          <span className="investment-hero-eyebrow"><i aria-hidden="true" /> Solar Investment Intelligence</span>
          <h1>ประเมินความคุ้มทุนติดโซลาร์บ้าน</h1>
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
        <form className="card investment-form" onSubmit={submit}>
          <div className="investment-form-header">
            <div>
              <span className="eyebrow">ข้อมูลสำหรับโมเดล</span>
              <h2>สร้างสถานการณ์ลงทุน</h2>
              <p>ใช้ข้อมูลจริงจากใบเสนอราคาและบิลค่าไฟ เพื่อให้ผลประเมินใกล้เคียงบ้านของคุณมากที่สุด</p>
            </div>
            <span className="investment-form-badge">3 ขั้นตอน</span>
          </div>

          <fieldset className="form-section">
            <legend><span>1</span> พื้นที่และขนาดระบบ</legend>
            <div className="form-grid form-grid-single">
              <label className="field">
                จังหวัด
                <span className="field-control">
                  <select name="province_code" value={form.province_code} onChange={update} required>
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
              onChange={(value) => setForm((current) => ({ ...current, system_capacity_kwp: value }))}
              min={1}
              max={6}
              disabled={loading}
              idPrefix="investment-capacity"
            />
          </fieldset>

          <fieldset className="form-section">
            <legend><span>2</span> ค่าใช้จ่ายและการใช้ไฟ</legend>
            <div className="form-grid">
              <NumberField label="ราคาติดตั้งรวม (บาท)" hint="จากใบเสนอราคารวมอุปกรณ์" name="installation_cost_thb" value={form.installation_cost_thb} min={37000} max={373000} step={1000} onChange={update} />
              <NumberField label="ค่าไฟเฉลี่ยต่อเดือน (บาท)" hint="ใช้ค่าเฉลี่ย 3–6 เดือน" name="monthly_electricity_bill_thb" value={form.monthly_electricity_bill_thb} min={800} max={12000} step={100} onChange={update} />
              <NumberField label="ค่าไฟต่อหน่วย (บาท/kWh)" hint="ดูจากบิลล่าสุด" name="electricity_rate_thb_per_kwh" value={form.electricity_rate_thb_per_kwh} min={3.2} max={6.5} step={0.1} onChange={update} />
              <NumberField label="สัดส่วนใช้ไฟเอง (%)" hint="สูงเมื่อใช้ไฟช่วงกลางวันมาก" name="self_consumption_pct" value={form.self_consumption_pct} min={30} max={95} step={1} onChange={update} />
            </div>
          </fieldset>

          <fieldset className="form-section">
            <legend><span>3</span> สภาพหลังคา</legend>
            <div className="form-grid">
              <NumberField label="เงาบังหลังคาโดยประมาณ (%)" hint="0% คือไม่มีเงาบัง" name="roof_shading_pct" value={form.roof_shading_pct} min={0} max={40} step={1} onChange={update} />
              <label className="field">
                ทิศหลังคาหลัก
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
          {error && <p className="state-error" role="alert">ประเมินไม่สำเร็จ: {error}</p>}
        </form>

        <section className="investment-results" aria-live="polite">
          {!result && !loading && (
            <div className="card investment-empty-state">
              <div className="empty-orbit" aria-hidden="true"><span>฿</span></div>
              <span className="eyebrow">รอข้อมูลจากคุณ</span>
              <h2>ผลประเมินจะแสดงตรงนี้</h2>
              <p>กรอกข้อมูลทั้ง 3 ขั้นตอนแล้วกด “ประเมินด้วยโมเดล ML” เพื่อดูผลผลิต เงินประหยัด และระยะคืนทุน</p>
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

function NumberField({ label, hint, ...props }) {
  return (
    <label className="field">
      {label}
      <span className="field-control"><input type="number" required {...props} /></span>
      {hint && <small className="field-hint">{hint}</small>}
    </label>
  )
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
