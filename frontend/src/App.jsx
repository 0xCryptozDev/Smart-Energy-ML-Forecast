import { useState } from 'react'
import Dashboard from './pages/Dashboard.jsx'
import History from './pages/History.jsx'
import ModelEvaluation from './pages/ModelEvaluation.jsx'

const TABS = [
  { id: 'dashboard', label: 'Dashboard' },
  { id: 'history', label: 'Forecast History' },
  { id: 'evaluation', label: 'Model Evaluation' },
]

export default function App() {
  const [activeTab, setActiveTab] = useState('dashboard')

  return (
    <div className="app">
      <header className="app-header">
        <h1>พยากรณ์การผลิตไฟฟ้าจากโซลาร์เซลล์ด้วย Machine Learning</h1>
        <nav className="app-nav" aria-label="เมนูหลัก">
          {TABS.map((tab) => (
            <button
              key={tab.id}
              type="button"
              className={`nav-button${activeTab === tab.id ? ' active' : ''}`}
              onClick={() => setActiveTab(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </nav>
      </header>

      <main className="app-main">
        {activeTab === 'dashboard' && <Dashboard />}
        {activeTab === 'history' && <History />}
        {activeTab === 'evaluation' && <ModelEvaluation />}
      </main>
    </div>
  )
}
