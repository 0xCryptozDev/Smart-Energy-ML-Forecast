import { useEffect, useMemo, useState } from 'react'
import { ChevronDownIcon } from './Icons.jsx'

const PANEL_WATT_OPTIONS = [450, 500, 550]

const SIZE_PRESETS = [
  { kwp: 2, label: 'บ้านเล็ก', use: 'ใช้ไฟกลางวันน้อย', panels: 4 },
  { kwp: 3, label: 'บ้านทั่วไป', use: 'ใช้ไฟกลางวันปานกลาง', panels: 6, popular: true },
  { kwp: 5, label: 'บ้านใช้ไฟสูง', use: 'แอร์หรือปั๊มน้ำช่วงกลางวัน', panels: 10, popular: true },
  { kwp: 6, label: 'ระบบขนาดใหญ่', use: 'ควรตรวจอินเวอร์เตอร์และเฟสไฟ', panels: 12 },
]

function roundedCapacity(panelCount, panelWatt) {
  return Math.round((Number(panelCount) * Number(panelWatt)) / 10) / 100
}

function capacityText(value) {
  const number = Number(value)
  return Number.isFinite(number)
    ? number.toLocaleString('th-TH', { maximumFractionDigits: 2 })
    : '-'
}

export default function SolarCapacityInput({
  value,
  onChange,
  min = 1,
  max = 6,
  disabled = false,
  locked = false,
  invalid = false,
  idPrefix = 'solar-capacity',
}) {
  const [panelWatt, setPanelWatt] = useState(500)
  const [panelCount, setPanelCount] = useState(6)
  const numericValue = Number(value)

  useEffect(() => {
    if (!Number.isFinite(numericValue) || numericValue <= 0) return
    setPanelCount(Math.max(1, Math.round((numericValue * 1000) / panelWatt)))
  }, [numericValue, panelWatt])

  const calculatedKwp = useMemo(
    () => roundedCapacity(panelCount, panelWatt),
    [panelCount, panelWatt]
  )
  const inRange = calculatedKwp >= Number(min) && calculatedKwp <= Number(max)

  function updateFromPanels(nextCount, nextWatt = panelWatt) {
    setPanelCount(nextCount)
    const nextCapacity = roundedCapacity(nextCount, nextWatt)
    if (Number.isFinite(nextCapacity) && nextCapacity > 0) onChange(nextCapacity)
  }

  function selectPreset(preset) {
    setPanelWatt(500)
    setPanelCount(preset.panels)
    onChange(preset.kwp)
  }

  return (
    <section className="capacity-picker" aria-labelledby={`${idPrefix}-title`}>
      <div className="capacity-picker-head">
        <div>
          <span className="eyebrow"><b>2</b> ขนาดระบบที่ใช้พยากรณ์</span>
          <h2 id={`${idPrefix}-title`}>กรอกกำลังแผงโซลาร์รวม (DC) <span className="required-mark" aria-hidden="true">*</span></h2>
          <p>ดูคำว่า “PV capacity”, “DC size” หรือ “กำลังแผงรวม” ในใบเสนอราคา แผงบ้านรุ่นใหม่มักอยู่ราว 450–550 W ต่อแผง</p>
        </div>
        <div className="capacity-main-field">
          <label htmlFor={`${idPrefix}-kwp`}>ขนาดระบบ <span className="required-mark" aria-hidden="true">*</span></label>
          <span className="capacity-value-control">
            <input
              id={`${idPrefix}-kwp`}
              type="number"
              min={min}
              max={max}
              step="0.01"
              value={value}
              onChange={(event) => onChange(event.target.value)}
              disabled={disabled || locked}
              required
              aria-describedby={`${idPrefix}-range${invalid ? ` ${idPrefix}-error` : ''}`}
              aria-invalid={invalid || undefined}
            />
            <strong>kWp</strong>
          </span>
          <small id={`${idPrefix}-range`}>โมเดลรองรับ {min}–{max} kWp</small>
          {invalid && (
            <small className="field-error" id={`${idPrefix}-error`} role="alert">
              ขนาดระบบต้องอยู่ระหว่าง {min}–{max} kWp
            </small>
          )}
        </div>
      </div>

      <div className="capacity-presets" aria-label="ตัวอย่างขนาดระบบที่พบบ่อย">
        {SIZE_PRESETS.filter((preset) => preset.kwp >= min && preset.kwp <= max).map((preset) => (
          <button
            type="button"
            key={preset.kwp}
            className={Number(value) === preset.kwp ? 'is-active' : undefined}
            onClick={() => selectPreset(preset)}
            disabled={disabled || locked}
          >
            {preset.popular && <em>นิยม</em>}
            <strong>{preset.kwp} kWp</strong>
            <span>{preset.panels} แผง × 500 W</span>
            <small>{preset.label} · {preset.use}</small>
          </button>
        ))}
      </div>

      <details className="panel-calculator" open>
        <summary>ไม่ทราบค่า kWp? กรอกจากจำนวนแผงแทน</summary>
        <div className="panel-calculator-grid">
          <label className="field">
            จำนวนแผง
            <span className="field-control">
              <input
                type="number"
                min="2"
                max="20"
                step="1"
                value={panelCount}
                onChange={(event) => updateFromPanels(Number(event.target.value))}
                disabled={disabled || locked}
              />
            </span>
            <small className="field-hint">นับจากแบบติดตั้งหรือใบเสนอราคา</small>
          </label>
          <label className="field">
            กำลังต่อแผง (Wp)
            <span className="field-control">
              <select
                value={panelWatt}
                onChange={(event) => {
                  const nextWatt = Number(event.target.value)
                  setPanelWatt(nextWatt)
                  updateFromPanels(panelCount, nextWatt)
                }}
                disabled={disabled || locked}
              >
                {PANEL_WATT_OPTIONS.map((watt) => <option key={watt} value={watt}>{watt} W</option>)}
              </select>
              <span className="field-suffix" aria-hidden="true"><ChevronDownIcon size={14} /></span>
            </span>
            <small className="field-hint">ดูค่า Wp บนสเปกหรือด้านหลังแผง</small>
          </label>
          <div className={`capacity-calculated${inRange ? '' : ' is-warning'}`} aria-live="polite">
            <span>ขนาดที่ได้</span>
            <strong>{capacityText(calculatedKwp)} kWp</strong>
            <small>{inRange ? 'พร้อมใช้กับโมเดล' : `อยู่นอกช่วง ${min}–${max} kWp`}</small>
          </div>
        </div>
      </details>

      <aside className="capacity-help">
        <strong>ควรกรอกค่าไหน?</strong>
        <ul>
          <li>กรอกกำลังของแผงทุกแผ่นรวมกัน ไม่ใช่ค่าไฟรายเดือน</li>
          <li>อย่านำขนาดอินเวอร์เตอร์ AC มากรอกแทน หากใบเสนอราคาระบุทั้งสองค่า</li>
          <li>ตัวอย่าง: แผง 500 W จำนวน 10 แผง คือระบบ 5 kWp</li>
        </ul>
        <a href="https://www.pea.co.th/news/corporate-news/1855" target="_blank" rel="noreferrer">
          ดูแนวทางเลือกระบบโซลาร์บ้านจาก PEA
        </a>
      </aside>
    </section>
  )
}
