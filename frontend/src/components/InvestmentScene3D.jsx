import { useRef } from 'react'
import solarHomeCutaway from '../assets/solar-home-cutaway-v2.png'

function compactMoney(value) {
  if (value === '' || value === null || value === undefined) return '-'
  const number = Number(value)
  if (!Number.isFinite(number)) return '-'
  return new Intl.NumberFormat('th-TH', {
    notation: 'compact',
    maximumFractionDigits: 1,
  }).format(number)
}

export default function InvestmentScene3D({ form, result }) {
  const stageRef = useRef(null)
  const payback = Number.isFinite(result?.payback_years)
    ? `${result.payback_years.toLocaleString('th-TH', { maximumFractionDigits: 1 })} ปี`
    : 'รอผล ML'
  const probability = Number.isFinite(result?.worthwhile_probability)
    ? `${(result.worthwhile_probability * 100).toLocaleString('th-TH', { maximumFractionDigits: 1 })}%`
    : 'พร้อมประเมิน'

  function handlePointerMove(event) {
    const stage = stageRef.current
    if (!stage || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const rect = stage.getBoundingClientRect()
    const x = (event.clientX - rect.left) / rect.width - 0.5
    const y = (event.clientY - rect.top) / rect.height - 0.5
    stage.style.setProperty('--render-ry', `${x * 3}deg`)
    stage.style.setProperty('--render-rx', `${y * -2}deg`)
  }

  function resetTilt() {
    const stage = stageRef.current
    if (!stage) return
    stage.style.setProperty('--render-ry', '0deg')
    stage.style.setProperty('--render-rx', '0deg')
  }

  return (
    <div
      className="investment-scene-3d investment-render-scene"
      onPointerMove={handlePointerMove}
      onPointerLeave={resetTilt}
    >
      <div className="solar-render-stage investment-render-stage" ref={stageRef}>
        <div className="solar-render-object investment-render-object">
          <img
            className="solar-home-render"
            src={solarHomeCutaway}
            width="1536"
            height="1024"
            fetchPriority="high"
            alt="แบบจำลองสามมิติบ้านติดโซลาร์ แสดงอุปกรณ์ที่ใช้ประกอบการประเมินความคุ้มทุน"
          />
          <svg className="investment-return-motion" viewBox="0 0 1536 1024" aria-hidden="true">
            <path
              className="investment-return-track"
              d="M 1125 655 C 1190 647, 1250 614, 1300 559 C 1336 519, 1369 468, 1398 411"
            />
            <path
              className="investment-return-arrow"
              d="M 1360 422 L 1398 411 L 1401 451"
            />
            <g className="investment-return-bars">
              <rect x="1200" y="647" width="34" height="62" rx="10" />
              <rect x="1252" y="611" width="34" height="98" rx="10" />
              <rect x="1304" y="559" width="34" height="150" rx="10" />
            </g>
            <circle className="investment-return-particle" r="9">
              <animateMotion
                dur="3.6s"
                repeatCount="indefinite"
                path="M 1125 655 C 1190 647, 1250 614, 1300 559 C 1336 519, 1369 468, 1398 411"
              />
            </circle>
          </svg>
        </div>
      </div>

      <div className="investment-render-summary" aria-label="ข้อมูลสถานการณ์ลงทุน">
        <span>
          <small>ขนาดระบบ</small>
          <strong>{form.system_capacity_kwp} <em>kWp</em></strong>
        </span>
        <span>
          <small>ราคาติดตั้ง</small>
          <strong>฿{compactMoney(form.installation_cost_thb)}</strong>
        </span>
        <span>
          <small>ความคุ้มทุน</small>
          <strong>{probability}</strong>
        </span>
        <span className={result ? 'has-result' : undefined}>
          <small>ระยะคืนทุน</small>
          <strong>{payback}</strong>
        </span>
      </div>
    </div>
  )
}
