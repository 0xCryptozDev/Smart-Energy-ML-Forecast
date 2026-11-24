import { useRef } from 'react'

function compactMoney(value) {
  const number = Number(value)
  if (!Number.isFinite(number)) return '-'
  return new Intl.NumberFormat('th-TH', {
    notation: 'compact',
    maximumFractionDigits: 1,
  }).format(number)
}

export default function InvestmentScene3D({ form, result }) {
  const worldRef = useRef(null)

  function handlePointerMove(event) {
    const element = worldRef.current
    if (!element || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const rect = element.getBoundingClientRect()
    const x = (event.clientX - rect.left) / rect.width - 0.5
    const y = (event.clientY - rect.top) / rect.height - 0.5
    element.style.setProperty('--invest-ry', `${x * 7}deg`)
    element.style.setProperty('--invest-rx', `${y * -5}deg`)
  }

  function resetTilt() {
    const element = worldRef.current
    if (!element) return
    element.style.setProperty('--invest-ry', '0deg')
    element.style.setProperty('--invest-rx', '0deg')
  }

  const payback = Number.isFinite(result?.payback_years)
    ? `${result.payback_years.toLocaleString('th-TH', { maximumFractionDigits: 1 })} ปี`
    : 'รอผล ML'
  const probability = Number.isFinite(result?.worthwhile_probability)
    ? `${(result.worthwhile_probability * 100).toLocaleString('th-TH', { maximumFractionDigits: 1 })}%`
    : 'พร้อมประเมิน'

  return (
    <div
      className="investment-scene-3d"
      onPointerMove={handlePointerMove}
      onPointerLeave={resetTilt}
      aria-label={`ภาพจำลองการลงทุนระบบโซลาร์ ${form.system_capacity_kwp} กิโลวัตต์พีก`}
    >
      <div className="investment-scene-glow" aria-hidden="true" />
      <div className="investment-scene-world" ref={worldRef} aria-hidden="true">
        <svg viewBox="0 0 620 370" className="investment-scene-svg" role="presentation">
          <defs>
            <linearGradient id="investPlatform" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0" stopColor="#1e293b" />
              <stop offset="1" stopColor="#020617" />
            </linearGradient>
            <linearGradient id="investWall" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0" stopColor="#f8fafc" />
              <stop offset="1" stopColor="#94a3b8" />
            </linearGradient>
            <linearGradient id="investPanel" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0" stopColor="#60a5fa" />
              <stop offset="0.45" stopColor="#2563eb" />
              <stop offset="1" stopColor="#082f67" />
            </linearGradient>
            <linearGradient id="coinGold" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0" stopColor="#fde68a" />
              <stop offset="0.55" stopColor="#f59e0b" />
              <stop offset="1" stopColor="#c2410c" />
            </linearGradient>
            <filter id="investShadow" x="-40%" y="-40%" width="180%" height="200%">
              <feDropShadow dx="0" dy="18" stdDeviation="16" floodColor="#020617" floodOpacity="0.58" />
            </filter>
            <filter id="investGlow" x="-100%" y="-100%" width="300%" height="300%">
              <feGaussianBlur stdDeviation="5" result="blur" />
              <feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge>
            </filter>
          </defs>

          <g className="invest-orbits">
            <ellipse cx="317" cy="304" rx="257" ry="53" fill="none" stroke="#38bdf8" strokeOpacity="0.15" />
            <ellipse cx="317" cy="304" rx="206" ry="40" fill="none" stroke="#fb923c" strokeOpacity="0.22" />
          </g>

          <g className="invest-house" filter="url(#investShadow)">
            <polygon points="91,278 326,346 530,247 293,190" fill="url(#investPlatform)" stroke="#475569" strokeWidth="1.5" />
            <polygon points="160,169 338,194 338,291 160,266" fill="url(#investWall)" stroke="#cbd5e1" strokeWidth="1.5" />
            <polygon points="338,194 432,145 432,241 338,291" fill="#64748b" stroke="#94a3b8" strokeWidth="1.5" />
            <polygon points="137,170 274,75 453,119 338,198" fill="#111827" stroke="#64748b" strokeWidth="2" />

            <g className="invest-panel-grid" transform="translate(180 105) skewY(14) rotate(-35)">
              {Array.from({ length: 6 }, (_, index) => (
                <g key={index} transform={`translate(${(index % 3) * 55} ${Math.floor(index / 3) * 54})`}>
                  <rect width="48" height="48" rx="2" fill="url(#investPanel)" stroke="#93c5fd" />
                  <path d="M24 0V48M0 24H48" stroke="#bfdbfe" strokeOpacity="0.4" />
                </g>
              ))}
              <rect className="invest-panel-shine" x="-80" y="-35" width="44" height="190" fill="#fff" opacity="0.16" transform="rotate(-12)" />
            </g>

            <rect x="190" y="214" width="43" height="57" rx="3" fill="#1e293b" stroke="#64748b" strokeWidth="3" />
            <rect x="266" y="214" width="47" height="35" rx="4" fill="#0f172a" stroke="#64748b" strokeWidth="3" />
            <rect x="275" y="222" width="29" height="18" rx="2" fill="#38bdf8" opacity="0.3" />
          </g>

          <g className="coin-stack" filter="url(#investShadow)">
            {[0, 1, 2, 3].map((index) => (
              <g key={index} transform={`translate(440 ${269 - index * 13})`}>
                <ellipse cx="0" cy="9" rx="38" ry="13" fill="#92400e" opacity="0.7" />
                <rect x="-38" y="0" width="76" height="10" fill="#f59e0b" />
                <ellipse cx="0" cy="0" rx="38" ry="13" fill="url(#coinGold)" stroke="#fde68a" />
                <text x="0" y="5" textAnchor="middle">฿</text>
              </g>
            ))}
          </g>

          <g className="growth-bars" filter="url(#investGlow)">
            <rect x="491" y="252" width="16" height="34" rx="4" />
            <rect x="514" y="229" width="16" height="57" rx="4" />
            <rect x="537" y="194" width="16" height="92" rx="4" />
            <path d="M487 232C510 219 529 202 550 174" fill="none" stroke="#4ade80" strokeWidth="4" strokeLinecap="round" />
            <path d="m542 176 10-4-2 11" fill="none" stroke="#4ade80" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
          </g>

          <path className="invest-flow-base" d="M296 135 C350 137 391 168 422 215" />
          <path className="invest-flow-line" d="M296 135 C350 137 391 168 422 215" />

          <g className="flying-coins">
            <circle className="flying-coin coin-a" cx="348" cy="150" r="9" />
            <circle className="flying-coin coin-b" cx="384" cy="174" r="7" />
            <circle className="flying-coin coin-c" cx="412" cy="206" r="6" />
          </g>

          <g className="invest-scene-label label-cost">
            <rect x="58" y="62" width="137" height="34" rx="17" />
            <circle cx="76" cy="79" r="4" />
            <text x="89" y="84">เงินลงทุนเริ่มต้น</text>
          </g>
          <g className="invest-scene-label label-return">
            <rect x="424" y="94" width="140" height="34" rx="17" />
            <circle cx="442" cy="111" r="4" />
            <text x="455" y="116">ผลตอบแทนระยะยาว</text>
          </g>
        </svg>
      </div>

      <div className="investment-live-badge">
        <span aria-hidden="true" />
        <div><small>ML INVESTMENT</small><strong>{probability}</strong></div>
      </div>
      <div className="investment-scene-metric metric-cost">
        <small>ราคาติดตั้ง</small>
        <strong>฿{compactMoney(form.installation_cost_thb)}</strong>
      </div>
      <div className="investment-scene-metric metric-bill">
        <small>ค่าไฟเฉลี่ย</small>
        <strong>฿{compactMoney(form.monthly_electricity_bill_thb)}<span>/เดือน</span></strong>
      </div>
      <div className={`investment-scene-payback${result ? ' has-result' : ''}`}>
        <small>ระยะคืนทุน</small>
        <strong>{payback}</strong>
      </div>
    </div>
  )
}
