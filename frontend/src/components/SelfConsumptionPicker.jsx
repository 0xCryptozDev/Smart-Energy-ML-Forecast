/**
 * ตารางเลือก "สัดส่วนใช้ไฟเอง (%)" — ผู้ใช้กดแถวตามลักษณะการใช้ไฟในบ้าน
 * ระบบเติมค่ากลางของช่วงให้อัตโนมัติ และยังปรับเองได้ด้วยช่องตัวเลขด้านล่าง
 * (แนวทางค่าอ้างอิงตามพฤติกรรมการใช้ไฟกลางวันของบ้าน ไม่ใช่ค่าวัดจริงรายบ้าน)
 */
const USAGE_PATTERNS = [
  {
    value: 40,
    range: [30, 50],
    icon: '🌙',
    title: 'กลางวันบ้านว่าง',
    desc: 'ทำงานนอกบ้านทั้งวัน ใช้ไฟหลักช่วงกลางคืน',
  },
  {
    value: 60,
    range: [50, 70],
    icon: '🏡',
    title: 'มีคนอยู่บ้านบ้าง',
    desc: 'เปิดแอร์หรือซักผ้าช่วงบ่ายเป็นบางวัน',
  },
  {
    value: 78,
    range: [70, 85],
    icon: '👨‍👩‍👧',
    title: 'อยู่บ้านทั้งวัน / ทำงานที่บ้าน / ร้านค้า',
    desc: 'ใช้ไฟกลางวันต่อเนื่อง ตรงกับช่วงแดดแรงพอดี',
  },
  {
    value: 90,
    range: [80, 95],
    icon: '🔋',
    title: 'ติดแบตเตอรี่เก็บไฟ',
    desc: 'เก็บไฟส่วนเกินกลางวันไว้ใช้ต่อช่วงกลางคืน',
  },
]

export default function SelfConsumptionPicker({
  value,
  onChange,
  invalid = false,
  disabled = false,
  inputName = 'self_consumption_pct',
}) {
  const numericValue = Number(value)
  const hasValue = Number.isFinite(numericValue) && value !== ''
  const selectedPattern = hasValue
    ? USAGE_PATTERNS.find((pattern) => pattern.value === numericValue)
    : null
  const isCustom = hasValue && selectedPattern == null

  function selectPattern(pattern) {
    onChange(pattern.value)
  }

  return (
    <div className={`self-cons-picker${invalid ? ' is-invalid' : ''}`}>
      <div className="self-cons-head">
        <span className="self-cons-label">
          สัดส่วนใช้ไฟเอง (%) <span className="required-mark" aria-hidden="true">*</span>
        </span>
        <small className="field-hint">เลือกตามลักษณะการใช้ไฟกลางวันของบ้าน แล้วปรับตัวเลขได้ละเอียดทีหลัง</small>
      </div>

      <div className="self-cons-table" role="group" aria-label="ลักษณะการใช้ไฟในบ้าน">
        <div className="self-cons-table-head" aria-hidden="true">
          <span>ลักษณะการใช้ไฟในบ้าน</span>
          <span>ค่าที่ใช้</span>
        </div>
        {USAGE_PATTERNS.map((pattern) => {
          const active = hasValue && selectedPattern === pattern
          return (
            <button
              type="button"
              key={pattern.value}
              className={`self-cons-row${active ? ' is-active' : ''}`}
              aria-pressed={active}
              disabled={disabled}
              onClick={() => selectPattern(pattern)}
            >
              <span className="self-cons-icon" aria-hidden="true">{pattern.icon}</span>
              <span className="self-cons-copy">
                <strong>{pattern.title}</strong>
                <small>{pattern.desc}</small>
              </span>
              <span className="self-cons-range">{pattern.range[0]}–{pattern.range[1]}%</span>
              <span className="self-cons-check" aria-hidden="true">
                {active ? '✓' : ''}
              </span>
            </button>
          )
        })}
      </div>

      <label className="self-cons-custom">
        <span>ค่าที่ใช้จริง (%){hasValue && isCustom ? ' · ค่าที่กำหนดเอง' : ''}</span>
        <span className="self-cons-custom-control">
          <input
            type="number"
            name={inputName}
            min={30}
            max={95}
            step={1}
            required
            disabled={disabled}
            placeholder="เช่น 70"
            value={value}
            onChange={(event) => onChange(event.target.value)}
            aria-invalid={invalid || undefined}
          />
          <strong>%</strong>
        </span>
        <small className="field-hint">ระบบเติมค่ากลางของแถวที่เลือกให้แล้ว — ปรับได้ในช่วง 30–95</small>
      </label>
    </div>
  )
}
