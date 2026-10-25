/**
 * การ์ดแนะนำช่วงเวลาใช้เครื่องใช้ไฟฟ้า (Project.md §7)
 * ใช้การเรียงลำดับค่าพยากรณ์รายชั่วโมงจาก ML เท่านั้น — แสดงเฉพาะช่วงเวลาที่ API ส่งมา
 * props.recommendations: [{ start: 'HH:mm', end: 'HH:mm', reason: string }]
 */
export default function RecommendationCard({ recommendations = [] }) {
  return (
    <div className="recommendation-card">
      <h3>ช่วงเวลาที่แนะนำสำหรับการใช้ไฟฟ้า</h3>

      {(!Array.isArray(recommendations) || recommendations.length === 0) && (
        <p className="state-empty">ยังไม่มีคำแนะนำจาก API</p>
      )}

      <ul>
        {recommendations.map((item, index) => (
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
