/**
 * Heatmap กำลังผลิตรายชั่วโมง แยกแถวตามวัน
 * ใช้เฉพาะค่าจาก hourly forecast ที่ API ส่งกลับมา ไม่ประมาณค่าชั่วโมงที่ขาดหาย
 */
export default function ProductionHeatmap({ data = [] }) {
  if (!Array.isArray(data) || data.length === 0) {
    return <p className="state-empty">ยังไม่มีข้อมูลสำหรับแผนที่การผลิต</p>
  }

  const validRows = data.filter(
    (row) => typeof row?.time === 'string' && Number.isFinite(row?.power_kw)
  )
  const peak = Math.max(0, ...validRows.map((row) => row.power_kw))
  const days = new Map()

  validRows.forEach((row) => {
    const date = row.time.slice(0, 10)
    const hour = Number(
      new Intl.DateTimeFormat('en-GB', {
        hour: '2-digit',
        hourCycle: 'h23',
        timeZone: 'Asia/Bangkok',
      }).format(new Date(row.time))
    )
    if (!days.has(date)) days.set(date, new Map())
    days.get(date).set(hour, row)
  })

  return (
    <div className="heatmap-wrap">
      <div className="heatmap" role="table" aria-label="กำลังผลิตแยกตามวันและชั่วโมง">
        <div className="heatmap-row heatmap-axis" role="row">
          <span role="columnheader" aria-label="วันที่" />
          {Array.from({ length: 24 }, (_, hour) => (
            <span role="columnheader" key={hour}>
              {hour % 3 === 0 ? String(hour).padStart(2, '0') : ''}
            </span>
          ))}
        </div>

        {[...days.entries()].map(([date, hours]) => (
          <div className="heatmap-row" role="row" key={date}>
            <strong role="rowheader">
              {new Date(`${date}T12:00:00+07:00`).toLocaleDateString('th-TH', {
                day: 'numeric',
                month: 'short',
                timeZone: 'Asia/Bangkok',
              })}
            </strong>
            {Array.from({ length: 24 }, (_, hour) => {
              const point = hours.get(hour)
              const intensity = point && peak > 0 ? point.power_kw / peak : 0
              const value = point
                ? point.power_kw.toLocaleString('th-TH', { maximumFractionDigits: 1 })
                : null
              return (
                <span
                  className={`heatmap-cell${point ? '' : ' is-missing'}`}
                  role="cell"
                  key={hour}
                  style={{ '--heat': intensity }}
                  title={point ? `${date} ${String(hour).padStart(2, '0')}:00 · ${value} kW` : `${date} ${String(hour).padStart(2, '0')}:00 · ไม่มีข้อมูล`}
                  aria-label={point ? `${date} เวลา ${hour} นาฬิกา ${value} กิโลวัตต์` : `${date} เวลา ${hour} นาฬิกา ไม่มีข้อมูล`}
                />
              )
            })}
          </div>
        ))}
      </div>

      <div className="heatmap-legend" aria-hidden="true">
        <span>ผลิตน้อย</span>
        <span className="heatmap-gradient" />
        <span>ผลิตมาก</span>
      </div>
      <p className="meta heatmap-note">แต่ละช่องแทน 1 ชั่วโมง · แตะหรือชี้เพื่อดูค่ากำลังผลิต</p>
    </div>
  )
}
