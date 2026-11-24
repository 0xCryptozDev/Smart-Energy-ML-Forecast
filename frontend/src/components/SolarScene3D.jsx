import { useRef } from 'react'

export default function SolarScene3D({ capacityKwp = 3, province = 'ประเทศไทย' }) {
  const worldRef = useRef(null)

  function handlePointerMove(event) {
    const element = worldRef.current
    if (!element || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const rect = element.getBoundingClientRect()
    const x = (event.clientX - rect.left) / rect.width - 0.5
    const y = (event.clientY - rect.top) / rect.height - 0.5
    element.style.setProperty('--scene-ry', `${x * 7}deg`)
    element.style.setProperty('--scene-rx', `${y * -5}deg`)
  }

  function resetTilt() {
    const element = worldRef.current
    if (!element) return
    element.style.setProperty('--scene-ry', '0deg')
    element.style.setProperty('--scene-rx', '0deg')
  }

  const capacityLabel = Number.isFinite(capacityKwp)
    ? capacityKwp.toLocaleString('th-TH', { maximumFractionDigits: 2 })
    : '3'

  return (
    <div
      className="solar-scene-3d solar-cutaway-scene"
      onPointerMove={handlePointerMove}
      onPointerLeave={resetTilt}
      aria-label={`ภาพจำลองการไหลของพลังงานในระบบโซลาร์ ${capacityLabel} กิโลวัตต์พีก จังหวัด${province}`}
    >
      <div className="scene-aurora" aria-hidden="true" />
      <div className="scene-world cutaway-world" ref={worldRef} aria-hidden="true">
        <svg className="solar-system-svg" viewBox="0 0 600 390" role="presentation">
          <defs>
            <linearGradient id="skyGlow" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0" stopColor="#38bdf8" stopOpacity="0.14" />
              <stop offset="0.58" stopColor="#2563eb" stopOpacity="0.04" />
              <stop offset="1" stopColor="#f97316" stopOpacity="0.14" />
            </linearGradient>
            <linearGradient id="roofGradient" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0" stopColor="#334155" />
              <stop offset="1" stopColor="#0f172a" />
            </linearGradient>
            <linearGradient id="wallFront" x1="0" y1="0" x2="0.8" y2="1">
              <stop offset="0" stopColor="#f8fafc" />
              <stop offset="1" stopColor="#94a3b8" />
            </linearGradient>
            <linearGradient id="wallSide" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0" stopColor="#cbd5e1" stopOpacity="0.94" />
              <stop offset="1" stopColor="#64748b" stopOpacity="0.78" />
            </linearGradient>
            <linearGradient id="panelGradient" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0" stopColor="#60a5fa" />
              <stop offset="0.35" stopColor="#2563eb" />
              <stop offset="1" stopColor="#082f67" />
            </linearGradient>
            <linearGradient id="groundGradient" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0" stopColor="#334155" stopOpacity="0.86" />
              <stop offset="1" stopColor="#0f172a" stopOpacity="0.96" />
            </linearGradient>
            <filter id="sceneShadow" x="-40%" y="-40%" width="180%" height="200%">
              <feDropShadow dx="0" dy="18" stdDeviation="16" floodColor="#020617" floodOpacity="0.54" />
            </filter>
            <filter id="softGlow" x="-100%" y="-100%" width="300%" height="300%">
              <feGaussianBlur stdDeviation="6" result="blur" />
              <feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge>
            </filter>
            <clipPath id="roofClip">
              <polygon points="128,180 275,70 473,121 344,205" />
            </clipPath>
          </defs>

          <rect x="12" y="8" width="576" height="366" rx="34" fill="url(#skyGlow)" />

          <g className="scene-particles">
            <circle className="particle particle-1" cx="72" cy="88" r="2" />
            <circle className="particle particle-2" cx="520" cy="142" r="2.5" />
            <circle className="particle particle-3" cx="448" cy="42" r="1.8" />
            <circle className="particle particle-4" cx="96" cy="254" r="1.6" />
          </g>

          <g className="animated-sun">
            <circle cx="506" cy="66" r="44" fill="#f97316" opacity="0.12" />
            <circle cx="506" cy="66" r="29" fill="#fb923c" filter="url(#softGlow)" />
            <circle cx="497" cy="57" r="9" fill="#fff7ed" opacity="0.7" />
          </g>

          <g className="energy-rings">
            <ellipse cx="310" cy="320" rx="250" ry="51" fill="none" stroke="#38bdf8" strokeOpacity="0.15" />
            <ellipse cx="310" cy="320" rx="198" ry="38" fill="none" stroke="#f97316" strokeOpacity="0.2" />
          </g>

          <g className="house-float" filter="url(#sceneShadow)">
            <polygon points="92,303 328,363 510,274 270,222" fill="url(#groundGradient)" stroke="#475569" strokeWidth="1.5" />
            <polyline points="112,300 327,349 487,273" fill="none" stroke="#64748b" strokeDasharray="5 8" opacity="0.45" />

            <polygon points="154,180 344,205 344,318 154,290" fill="url(#wallFront)" stroke="#cbd5e1" strokeWidth="1.5" />
            <polygon points="344,205 444,151 444,264 344,318" fill="url(#wallSide)" stroke="#94a3b8" strokeWidth="1.5" />

            <polygon points="128,180 275,70 473,121 344,205" fill="url(#roofGradient)" stroke="#64748b" strokeWidth="2" />
            <polygon points="275,70 473,121 444,151 344,205" fill="#0b1220" opacity="0.9" />

            <g className="panel-array" clipPath="url(#roofClip)">
              {Array.from({ length: 8 }, (_, index) => {
                const col = index % 4
                const row = Math.floor(index / 4)
                const x = 168 + col * 55 - row * 25
                const y = 101 + col * 14 + row * 42
                return (
                  <g key={index} className={`roof-panel panel-${index + 1}`} transform={`translate(${x} ${y}) skewY(14) rotate(-35)`}>
                    <rect width="48" height="48" rx="2" fill="url(#panelGradient)" stroke="#93c5fd" strokeWidth="1" />
                    <path d="M24 0V48M0 24H48" stroke="#bfdbfe" strokeOpacity="0.42" strokeWidth="0.8" />
                  </g>
                )
              })}
              <rect className="panel-shine" x="105" y="45" width="58" height="235" fill="#fff" opacity="0.14" transform="rotate(-22 105 45)" />
            </g>

            <rect x="178" y="225" width="48" height="70" rx="3" fill="#1e293b" stroke="#64748b" strokeWidth="3" />
            <rect x="252" y="218" width="55" height="42" rx="4" fill="#0f172a" stroke="#64748b" strokeWidth="3" />
            <rect x="262" y="228" width="35" height="22" rx="2" fill="#38bdf8" opacity="0.28" />

            <g className="cutaway-room">
              <polygon points="352,216 432,174 432,251 352,293" fill="#0f172a" fillOpacity="0.55" stroke="#94a3b8" strokeOpacity="0.5" />
              <rect x="365" y="226" width="34" height="48" rx="6" fill="#f8fafc" stroke="#cbd5e1" strokeWidth="2" />
              <rect x="373" y="237" width="18" height="9" rx="3" fill="#22c55e" className="inverter-screen" />
              <path d="M374 257H390" stroke="#64748b" strokeWidth="2" strokeLinecap="round" />
              <rect x="409" y="218" width="17" height="26" rx="3" fill="#cbd5e1" />
              <circle cx="417.5" cy="230" r="4" fill="#38bdf8" />
            </g>
          </g>

          <g className="grid-pole">
            <path d="M516 118V272" stroke="#94a3b8" strokeWidth="7" strokeLinecap="round" />
            <path d="M487 130H548M496 145H540" stroke="#cbd5e1" strokeWidth="4" strokeLinecap="round" />
            <path d="M492 130C504 148 530 148 543 130" fill="none" stroke="#64748b" strokeWidth="2" />
            <circle cx="516" cy="119" r="7" fill="#38bdf8" className="grid-node" />
          </g>

          <g className="energy-flow-lines">
            <path className="flow-base flow-dc-base" d="M282 130 C310 153 338 166 373 186 L382 228" />
            <path className="flow-line flow-dc" d="M282 130 C310 153 338 166 373 186 L382 228" />
            <path className="flow-base flow-ac-base" d="M389 250 C430 247 468 226 500 200 L516 154" />
            <path className="flow-line flow-ac" d="M389 250 C430 247 468 226 500 200 L516 154" />
            <path className="flow-base flow-home-base" d="M382 250 C354 262 326 268 295 258" />
            <path className="flow-line flow-home" d="M382 250 C354 262 326 268 295 258" />
          </g>

          <g className="scene-label label-panel">
            <rect x="92" y="66" width="114" height="30" rx="15" />
            <circle cx="108" cy="81" r="4" className="label-dot label-dot-blue" />
            <text x="120" y="86">แผงโซลาร์</text>
          </g>
          <g className="scene-label label-inverter">
            <rect x="346" y="282" width="106" height="30" rx="15" />
            <circle cx="362" cy="297" r="4" className="label-dot label-dot-green" />
            <text x="374" y="302">อินเวอร์เตอร์</text>
          </g>
          <g className="scene-label label-grid">
            <rect x="472" y="88" width="108" height="30" rx="15" />
            <circle cx="488" cy="103" r="4" className="label-dot label-dot-cyan" />
            <text x="500" y="108">โครงข่ายไฟ</text>
          </g>
        </svg>
      </div>

      <div className="scene-live-pill">
        <div className="scene-flow-status">
          <span aria-hidden="true" />
          <div className="scene-flow-copy">
            <small>ENERGY FLOW</small>
            <strong>กำลังจำลองแบบเรียลไทม์</strong>
          </div>
        </div>
        <div className="scene-system-inline">
          <small>ระบบที่เลือก</small>
          <strong>{capacityLabel}<span> kWp</span></strong>
          <em>{province}</em>
        </div>
      </div>
      <div className="scene-legend">
        <span><i className="legend-dc" /> DC จากแผง</span>
        <span><i className="legend-ac" /> AC ใช้งาน/ส่งคืน</span>
      </div>
    </div>
  )
}
