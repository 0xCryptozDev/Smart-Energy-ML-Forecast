export default function SystemAlert({ title = 'ตรวจสอบข้อมูลอีกครั้ง', children }) {
  if (!children) return null

  return (
    <div className="system-alert" role="alert" aria-live="assertive">
      <span className="system-alert-icon" aria-hidden="true">
        <svg viewBox="0 0 24 24" width="20" height="20" fill="none">
          <path d="M12 8v5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
          <circle cx="12" cy="16.5" r="1" fill="currentColor" />
          <path d="M10.2 4.8 3.5 17a2 2 0 0 0 1.75 3h13.5a2 2 0 0 0 1.75-3L13.8 4.8a2 2 0 0 0-3.6 0Z" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round" />
        </svg>
      </span>
      <span className="system-alert-copy">
        <strong>{title}</strong>
        <span>{children}</span>
      </span>
    </div>
  )
}
