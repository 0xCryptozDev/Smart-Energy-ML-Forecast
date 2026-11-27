import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { getHealth } from './services/api.js'
import PreviewBanner from './preview/PreviewBanner.jsx'
import {
  ChartIcon,
  ClockIcon,
  HomeIcon,
  SunIcon,
} from './components/Icons.jsx'

// แยกโหลดเป็นรายหน้า — หน้าประเมินโมเดลไม่พึ่ง recharts จึงไม่ต้องโหลดกราฟ
const Dashboard = lazy(() => import('./pages/Dashboard.jsx'))
const History = lazy(() => import('./pages/History.jsx'))
const ModelEvaluation = lazy(() => import('./pages/ModelEvaluation.jsx'))
const InvestmentEstimator = lazy(() => import('./pages/InvestmentEstimator.jsx'))

const NAV = [
  { id: 'dashboard', Icon: HomeIcon, label: 'ภาพรวมพยากรณ์' },
  { id: 'investment', Icon: SunIcon, label: 'ประเมินความคุ้มทุน' },
  { id: 'history', Icon: ClockIcon, label: 'ประวัติผลลัพธ์' },
  { id: 'evaluation', Icon: ChartIcon, label: 'ประเมินโมเดล' },
]

const HEALTH_TEXT = {
  ok: 'ระบบพยากรณ์พร้อมใช้งาน',
  degraded: 'โหลดโมเดลไม่ครบ',
  down: 'เชื่อมต่อเซิร์ฟเวอร์ไม่ได้',
  checking: 'กำลังตรวจสอบสถานะ…',
}

/** ปุ่มเมนูหลัก — ใช้ทั้งในแถบบนเดสก์ท็อปและชีตมือถือ */
function NavList({ activeTab, onSelect }) {
  return (
    <nav className="topnav-menu" aria-label="เมนูหลัก">
      {NAV.map((item) => (
        <button
          key={item.id}
          type="button"
          className={`nav-item${activeTab === item.id ? ' active' : ''}`}
          aria-current={activeTab === item.id ? 'page' : undefined}
          onClick={() => onSelect(item.id)}
        >
          <span className="nav-icon" aria-hidden="true">
            <item.Icon size={16} />
          </span>
          {item.label}
        </button>
      ))}
    </nav>
  )
}

/** สถานะระบบ — pill ขาวมุมขวาบน (ข้อความซ่อนบนจอแคบ เหลือจุดสถานะ) */
function StatusPill({ health }) {
  return (
    <div className={`topnav-status status-${health}`}>
      <span className="status-dot" aria-hidden="true" />
      <span className="nav-status-text" aria-hidden="true">
        {HEALTH_TEXT[health]}
      </span>
      <span className="sr-only">{HEALTH_TEXT[health]}</span>
    </div>
  )
}

function AnimatedMenuIcon({ open }) {
  return (
    <span className={`hamburger-icon${open ? ' is-open' : ''}`} aria-hidden="true">
      <i />
      <i />
      <i />
    </span>
  )
}

export default function App() {
  // โหมดตัวอย่าง UI (?preview=1) — แสดงข้อมูลจำลองเพื่อดูดีไซน์เท่านั้น (ดู preview/sampleForecast.js)
  const [isPreview] = useState(
    () => new URLSearchParams(window.location.search).get('preview') === '1'
  )
  const [activeTab, setActiveTab] = useState('dashboard')
  const [investmentContext, setInvestmentContext] = useState(null)
  const [menuOpen, setMenuOpen] = useState(false)
  const [health, setHealth] = useState('checking')
  const sheetCloseRef = useRef(null)
  const menuButtonRef = useRef(null)

  // ชีตเปิด: โฟกัสเข้าปุ่มปิด + Escape ปิดแล้วส่งโฟกัสกลับปุ่มเมนู
  useEffect(() => {
    if (!menuOpen) return
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    sheetCloseRef.current?.focus()
    const onKey = (event) => {
      if (event.key === 'Escape') {
        setMenuOpen(false)
        menuButtonRef.current?.focus()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => {
      document.body.style.overflow = previousOverflow
      window.removeEventListener('keydown', onKey)
    }
  }, [menuOpen])

  // สถานะจาก GET /health จริง — ไม่อ้างว่าพร้อมใช้งานเองโดยไม่ตรวจ
  useEffect(() => {
    getHealth()
      .then((data) =>
        setHealth(
          data?.status === 'ok' && data?.models_loaded ? 'ok' : 'degraded'
        )
      )
      .catch(() => setHealth('down'))
  }, [])

  function selectTab(id) {
    if (id === 'investment') setInvestmentContext(null)
    setActiveTab(id)
    setMenuOpen(false)
  }

  function continueToInvestment(context) {
    setInvestmentContext({ ...context, handoffKey: Date.now() })
    setActiveTab('investment')
    setMenuOpen(false)
  }

  useEffect(() => {
    window.scrollTo({ top: 0, left: 0, behavior: 'auto' })
  }, [activeTab])

  return (
    <div className="layout" data-ambient="morning">
      <a href="#main-content" className="skip-link">
        ข้ามไปที่เนื้อหาหลัก
      </a>

      {/* แถบบน: โลโก้ซ้าย · เมนู pill กลาง · สถานะขวา — ตามรูปอ้างอิง */}
      <header className="topnav">
        <div className="topnav-inner">
          <div className="sidebar-brand">
            <span className="brand-icon" aria-hidden="true">
              <SunIcon size={18} />
            </span>
            <div className="brand-text">
              <strong>Solar Energy</strong>
              <small>Home Intelligence</small>
            </div>
          </div>
          <NavList activeTab={activeTab} onSelect={selectTab} />
          <div className="topnav-actions">
            <StatusPill health={health} />
          </div>
        </div>
      </header>

      {/* มือถือ: topnav พับเข้าแถบ 52px — ปุ่มเมนูเปิดชีตเต็มจอ */}
      <div className="mobile-bar">
        <span className="mobile-brand">
          <span className="brand-icon" aria-hidden="true">
            <SunIcon size={14} />
          </span>
          Solar Energy
        </span>
        <span className="mobile-bar-actions">
          <button
            type="button"
            ref={menuButtonRef}
            className="mobile-menu"
            aria-expanded={menuOpen}
            aria-label={menuOpen ? 'ปิดเมนู' : 'เปิดเมนู'}
            onClick={() => setMenuOpen((open) => !open)}
          >
            <AnimatedMenuIcon open={menuOpen} />
          </button>
        </span>
      </div>

      {menuOpen && (
        <div
          className="mobile-sheet"
          role="dialog"
          aria-modal="true"
          aria-label="เมนูหลัก"
        >
          <div className="mobile-sheet-head">
            <span className="sidebar-brand">
              <span className="brand-icon" aria-hidden="true">
                <SunIcon size={18} />
              </span>
              <span className="brand-text">
                <strong>Solar Energy</strong>
                <small>Home Intelligence</small>
              </span>
            </span>
            <button
              type="button"
              ref={sheetCloseRef}
              className="mobile-menu"
              aria-label="ปิดเมนู"
              onClick={() => setMenuOpen(false)}
            >
              <AnimatedMenuIcon open />
            </button>
          </div>
          <div className="mobile-sheet-intro">
            <span>เมนูหลัก</span>
            <strong>เลือกสิ่งที่คุณต้องการทำ</strong>
          </div>
          <NavList activeTab={activeTab} onSelect={selectTab} />
          <StatusPill health={health} />
        </div>
      )}

      {isPreview && <PreviewBanner />}

      <main className="main" id="main-content">
        <Suspense
          fallback={
            <p className="state-loading" role="status">
              กำลังโหลดหน้า…
            </p>
          }
        >
          {/* key = แท็บ — เปลี่ยนแท็บแล้วหน้าใหม่ fade-rise เข้ามาเป็นฟีดแบ็กการนำทาง */}
          <div className="page-enter" key={activeTab}>
            {activeTab === 'dashboard' && (
              <Dashboard
                preview={isPreview}
                onContinueInvestment={continueToInvestment}
              />
            )}
            {activeTab === 'history' && <History />}
            {activeTab === 'investment' && (
              <InvestmentEstimator initialContext={investmentContext} />
            )}
            {activeTab === 'evaluation' && <ModelEvaluation />}
          </div>
        </Suspense>
      </main>
    </div>
  )
}
