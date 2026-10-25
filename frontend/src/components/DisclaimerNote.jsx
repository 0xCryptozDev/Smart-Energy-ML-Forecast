/**
 * ข้อความแจ้งข้อจำกัดของผลพยากรณ์ (Project.md §12 / FR-08)
 * ใช้ข้อความจาก API (forecast.disclaimer) หากมี มิฉะนั้นแสดงข้อความมาตรฐานตามสัญญา API
 */
const DEFAULT_DISCLAIMER =
  'ผลเป็นค่าประมาณจากโมเดลทดลองที่ยังไม่ยืนยันความแม่นยำกับระบบจริงในประเทศไทย'

export default function DisclaimerNote({ text }) {
  return (
    <p className="disclaimer" role="note">
      {text ?? DEFAULT_DISCLAIMER}
    </p>
  )
}
