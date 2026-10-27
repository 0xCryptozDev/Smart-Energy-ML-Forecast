/**
 * ภาพประกอบโรงไฟฟ้าโซลาร์เซลล์ (SVG inline) — จุดโฟกัสภาพของ hero
 * วาดเป็นเรขาคณิตแบนในพาเลตเดียวกับดีไซน์: แผงเข้ม เส้นกริดจาง ดวงอาทิตย์ gradient แบรนด์
 * decorative เสมอ (aria-hidden) — ความหมายของหน้าอยู่ที่หัวเรื่องและข้อมูลจริง
 */
export default function SolarArt() {
  return (
    <svg viewBox="0 0 380 250" fill="none" aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id="art-sun" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#f7b733" />
          <stop offset="1" stopColor="#eb6834" />
        </linearGradient>
      </defs>

      {/* ดวงอาทิตย์ — ตราแบรนด์เดิมบนวงแสงจาง */}
      <circle cx="304" cy="54" r="46" fill="#f97316" opacity="0.13" />
      <circle cx="304" cy="54" r="30" fill="url(#art-sun)" />

      {/* เส้นพื้น */}
      <path
        d="M14 206H366"
        stroke="#d8d3c2"
        strokeWidth="2"
        strokeLinecap="round"
      />

      {/* แผงหลัง — เล็กกว่า สูงขึ้น (ให้ความลึกแบบ isometric อย่างง่าย) */}
      <g>
        <path d="M218 116h88l24 24h-88z" fill="#26303f" />
        <path
          d="M240 116v18m22-18v18m22-18v18M240 134h90"
          stroke="#4a576e"
          strokeWidth="1.2"
        />
        <path d="M218 116h88l24 24h-88z" stroke="#e6e2d3" strokeWidth="1.4" />
        <path
          d="M250 140v60m40-60v60"
          stroke="#b0aa96"
          strokeWidth="2.4"
          strokeLinecap="round"
        />
      </g>

      {/* แผงหน้า — แผงใหญ่ 6 ช่อง พร้อมขาตั้งถึงพื้น */}
      <g>
        <path d="M40 130h174l48 48H88z" fill="#26303f" />
        {/* เส้นแบ่งแถวนอน (ไล่ขอบเอียงของ parallelogram) */}
        <path d="M56 146h174M72 162h174" stroke="#4a576e" strokeWidth="1.2" />
        {/* เส้นแบ่งช่องลงลึกตามมุมเอียง */}
        <path
          d="M83.5 130l48 48M127 130l48 48M170.5 130l48 48"
          stroke="#4a576e"
          strokeWidth="1.2"
        />
        <path d="M40 130h174l48 48H88z" stroke="#e6e2d3" strokeWidth="1.4" />
        <path
          d="M76 178v28m162-28v28"
          stroke="#b0aa96"
          strokeWidth="2.6"
          strokeLinecap="round"
        />
      </g>

      {/* กล่องอินเวอร์เตอร์เล็ก ๆ ปิดท้ายองค์ประกอบโรงไฟฟ้า */}
      <g>
        <rect x="322" y="172" width="26" height="34" rx="4" fill="#e6e2d3" />
        <rect
          x="328"
          y="180"
          width="14"
          height="8"
          rx="2"
          fill="#f97316"
          opacity="0.85"
        />
        <path
          d="M328 194h14"
          stroke="#b0aa96"
          strokeWidth="2"
          strokeLinecap="round"
        />
      </g>
    </svg>
  );
}
