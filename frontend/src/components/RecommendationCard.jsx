import { normalizeRecommendations } from '../utils/recommendedHours.js'

/**
 * การ์ดแนะนำช่วงเวลาใช้เครื่องใช้ไฟฟ้า (Project.md §7)
 * แสดงเฉพาะช่วงที่ API ส่งมา — ผ่านการตรวจ semantic (HH:MM 2 หลัก,
 * ไม่ข้ามวัน, รองรับ end "24:00") และเรียงตามเวลาเริ่มแล้ว
 */
export default function RecommendationCard({ recommendations = [] }) {
  const valid = normalizeRecommendations(recommendations)

  return (
    <div className="recommendation-card">
      <h3>ช่วงเวลาที่แนะนำสำหรับการใช้ไฟฟ้า</h3>

      {valid.length === 0 && (
        <p className="state-empty">ยังไม่มีคำแนะนำจาก API</p>
      )}

      <ul>
        {valid.map((item, index) => (
          <li key={`${item.start}-${item.end}-${index}`}>
            {item.start}–{item.end} น. — {item.reason}
          </li>
        ))}
      </ul>

      <p className="meta">
        คำแนะนำนี้เป็นแนวทางวางแผนการใช้ไฟจากช่วงที่คาดว่าผลิตไฟได้สูง ไม่ใช่การรับประกันว่าค่าไฟจะลดลงจริง
      </p>
    </div>
  )
}
