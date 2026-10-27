import { FlaskIcon } from '../components/Icons.jsx'

/**
 * แบนเนอร์เตือนของโหมดตัวอย่าง UI — ต้องแสดงคู่หน้าเสมอเมื่อใช้ข้อมูลจำลอง
 * (โหมดใช้งานจริงไม่มี component นี้และไม่มีข้อมูลปลอม ตาม Project.md §19)
 */
export default function PreviewBanner() {
  return (
    <div className="preview-banner" role="status">
      <FlaskIcon size={16} />
      <span>
        <strong>โหมดตัวอย่าง UI</strong> — ตัวเลขทั้งหมดเป็นข้อมูลจำลองเพื่อดูดีไซน์
        ไม่ใช่ผลพยากรณ์จริง (ใช้งานจริง: เปิดเว็บโดยไม่มี ?preview=1)
      </span>
    </div>
  )
}
