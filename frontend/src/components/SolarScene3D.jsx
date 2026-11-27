import { useRef } from 'react'
import solarHomeCutaway from '../assets/solar-home-cutaway-v2.png'

export default function SolarScene3D({ capacityKwp = 3, province = 'ประเทศไทย' }) {
  const stageRef = useRef(null)
  const capacity = Number(capacityKwp)
  const capacityLabel = Number.isFinite(capacity)
    ? capacity.toLocaleString('th-TH', { maximumFractionDigits: 2 })
    : '3'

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
      className="solar-scene-3d solar-render-scene"
      onPointerMove={handlePointerMove}
      onPointerLeave={resetTilt}
    >
      <div className="solar-render-stage" ref={stageRef}>
        <div className="solar-render-object">
          <img
            className="solar-home-render"
            src={solarHomeCutaway}
            width="1536"
            height="1024"
            fetchPriority="high"
            alt="แบบจำลองสามมิติบ้านติดโซลาร์ แสดงแผงบนหลังคา อินเวอร์เตอร์ แบตเตอรี่ มิเตอร์ และโครงข่ายไฟ"
          />
          <svg className="solar-flow-motion" viewBox="0 0 1536 1024" aria-hidden="true">
            <path
              className="solar-flow-route solar-flow-route-dc"
              d="M 905 162 C 996 196, 1036 273, 1048 372 C 1059 439, 1061 482, 1063 523"
            />
            <path
              className="solar-flow-route solar-flow-route-grid"
              d="M 1063 523 C 1168 520, 1248 460, 1320 370 C 1361 319, 1391 258, 1400 203"
            />
            <circle className="solar-flow-particle solar-flow-particle-dc" r="9">
              <animateMotion
                dur="2.8s"
                repeatCount="indefinite"
                path="M 905 162 C 996 196, 1036 273, 1048 372 C 1059 439, 1061 482, 1063 523"
              />
            </circle>
            <circle className="solar-flow-particle solar-flow-particle-grid" r="8">
              <animateMotion
                begin="0.7s"
                dur="3.2s"
                repeatCount="indefinite"
                path="M 1063 523 C 1168 520, 1248 460, 1320 370 C 1361 319, 1391 258, 1400 203"
              />
            </circle>
          </svg>
        </div>
      </div>

      <div className="solar-render-summary" aria-label="ระบบที่ใช้พยากรณ์">
        <div className="solar-render-live">
          <i aria-hidden="true" />
          <span><small>Energy flow</small><strong>พร้อมพยากรณ์</strong></span>
        </div>
        <div className="solar-render-system">
          <span><small>ขนาดระบบ</small><strong>{capacityLabel} <em>kWp</em></strong></span>
          <span><small>พื้นที่ติดตั้ง</small><strong>{province}</strong></span>
        </div>
      </div>
    </div>
  )
}
