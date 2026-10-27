import { useEffect, useState } from 'react'
import Dashboard from './pages/Dashboard.jsx'
import History from './pages/History.jsx'
import ModelEvaluation from './pages/ModelEvaluation.jsx'
import { getHealth } from './services/api.js'
import PreviewBanner from './preview/PreviewBanner.jsx'

const NAV = [
  { id: 'dashboard', icon: '⌂', label: 'ภาพรวมพยากรณ์' },
  { id: 'history', icon: '◷', label: 'ประวัติพยากรณ์' },
  { id: 'evaluation', icon: '▥', label: 'ประเมินโมเดล' },
]

const HEALTH_TEXT = {
  ok: 'ระบบพยากรณ์พร้อมใช้งาน',
  degraded: 'โหลดโมเดลไม่ครบ',
  down: 'เชื่อมต่อเซิร์ฟเวอร์ไม่ได้',
  checking: 'กำลังตรวจสอบสถานะ…',
}

export default function App() {
  // โหมดตัวอย่าง UI (?preview=1) — แสดงข้อมูลจำลองเพื่อดูดีไซน์เท่านั้น (ดู preview/sampleForecast.js)
  const [isPreview] = useState(
    () => new URLSearchParams(window.location.search).get('preview') === '1',
  )
  const [activeTab, setActiveTab] = useState('dashboard')
  const [health, setHealth] = useState('checking')

  // สถานะจาก GET /health จริง — ไม่อ้างว่าพร้อมใช้งานเองโดยไม่ตรวจ
  useEffect(() => {
    getHealth()
      .then((data) =>
        setHealth(data?.status === 'ok' && data?.models_loaded ? 'ok' : 'degraded'),
      )
      .catch(() => setHealth('down'))
  }, [])

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="sidebar-brand">
          <span className="brand-icon" aria-hidden="true">☀</span>
          <div className="brand-text">
            <strong>Solar Energy</strong>
            <small>ML FORECAST</small>
          </div>
        </div>

        <p className="sidebar-label">พื้นที่ทำงาน</p>
        <nav className="sidebar-nav" aria-label="เมนูหลัก">
          {NAV.map((item) => (
            <button
              key={item.id}
              type="button"
              className={`nav-item${activeTab === item.id ? ' active' : ''}`}
              onClick={() => setActiveTab(item.id)}
            >
              <span className="nav-icon" aria-hidden="true">{item.icon}</span>
              {item.label}
            </button>
          ))}
        </nav>

        <div className={`sidebar-status status-${health}`}>
          <span className="status-dot" aria-hidden="true" />
          {HEALTH_TEXT[health]}
        </div>
      </aside>

      <div className="main-wrap">
        <header className="topbar">
          <span className="topbar-title">
            ระบบพยากรณ์การผลิตไฟฟ้าจากโซลาร์เซลล์ด้วย Machine Learning
          </span>
        </header>

        {isPreview && <PreviewBanner />}

        <main className="main">
          {activeTab === 'dashboard' && <Dashboard preview={isPreview} />}
          {activeTab === 'history' && <History />}
          {activeTab === 'evaluation' && <ModelEvaluation />}
        </main>
      </div>
    </div>
  )
}
