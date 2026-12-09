// build_deck.js — 기말 발표 PPT 생성 (pptxgenjs)
// 실행: node tools/build_deck.js  → docs/report/교육용다이본더_v2_기말발표_20251016_구진모.pptx
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");
const SKILL = process.env.PPTX_SKILL || "";
const { applyTheme } = require(path.join(SKILL, "scripts/apply_theme.js"));

const ROOT = path.resolve(__dirname, "..");
const FIG = (f) => path.join(ROOT, "docs/figures", f);
const OUT = path.join(ROOT, "docs/report/교육용다이본더_v2_기말발표_20251016_구진모.pptx");
const SIM_URL = process.env.SIM_URL || "";

const THEME = {
  name: "Die Bonder v2",
  headFontFace: "Malgun Gothic",
  bodyFontFace: "Malgun Gothic",
  colors: {
    dk1: "0F1F3D", lt1: "FFFFFF", dk2: "4A5568", lt2: "EEF2F8",
    accent1: "D9822B", accent2: "1F5FAD", accent3: "E07B39", accent4: "0F9D58",
    accent5: "D7263D", accent6: "9AA3B5", hlink: "1F5FAD", folHlink: "6D4C9F",
  },
};
const HEX = THEME.colors;

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.author = "구진모 (20251016)";
pres.title = "교육용 수동 다이본더 v2 기말 발표";
const C = pres.SchemeColor;
const W = 13.333;

pres.defineSlideMaster({
  title: "DARK",
  background: { color: C.text1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.7, y: 2.0, w: 7.4, h: 1.9, fontSize: 40, bold: true, color: C.background1, valign: "bottom", align: "left", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.7, y: 4.1, w: 7.4, h: 1.8, fontSize: 18, color: C.background2, valign: "top", align: "left", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: C.background1 },
  margin: [0.5, 0.6, 0.6, 0.6],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.85, fontSize: 24, bold: true, color: C.text1, valign: "middle", align: "left", margin: 0 }, text: "" } },
    { text: { text: "교육용 수동 다이본더 v2 · 20251016 구진모", options: { x: 0.6, y: 7.0, w: 6, h: 0.3, fontSize: 10, color: C.accent6, margin: 0 } } },
  ],
  slideNumber: { x: 12.2, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: C.accent6, align: "right" },
});

// ---------- helpers ----------
let oid = 0;
const nm = (p) => `${p}-${++oid}`;
function circleNum(s, n, x, y, d = 0.5, fill = C.accent1) {
  s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill }, line: { color: fill }, objectName: nm("num") });
  s.addText(String(n), { x, y, w: d, h: d, fontSize: d > 0.45 ? 16 : 13, bold: true, color: C.background1, align: "center", valign: "middle", margin: 0, isTextBox: true, objectName: nm("numt") });
}
function card(s, x, y, w, h, fill = C.background2) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: fill }, line: { color: fill }, objectName: nm("card") });
}
function txt(s, text, o) {
  s.addText(text, Object.assign({ margin: 0, isTextBox: true, color: C.text1, fontSize: 14, valign: "top", objectName: nm("t") }, o));
}
function img(s, f, x, y, w, h, extra = {}) {
  s.addImage(Object.assign({ path: f, x, y, w, h, objectName: nm("img") }, extra));
}
// 이미지 비율 유지 맞춤
function fit(f, iw, ih, x, y, w, h, s) {
  const r = Math.min(w / iw, h / ih), ww = iw * r, hh = ih * r;
  img(s, f, x + (w - ww) / 2, y + (h - hh) / 2, ww, hh);
}
function stat(s, x, y, w, big, label, color = C.accent2, bigSize = 24) {
  txt(s, big, { x, y, w, h: 0.55, fontSize: bigSize, bold: true, color, valign: "middle" });
  txt(s, label, { x, y: y + 0.65, w, h: 0.6, fontSize: 12, color: C.text2 });
}
function content(section, title) {
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: section });
  s.addText(title, { placeholder: "title" });
  return s;
}

// =============== 1. 표지 ===============
pres.addSection({ title: "개요" });
{
  const s = pres.addSlide({ masterName: "DARK", sectionTitle: "개요" });
  s.addText("교육용 수동 다이본더 v2", { placeholder: "title" });
  s.addText([
    { text: "장비 고도화 · 기술 보고서 · 최종 시연", options: { breakLine: true } },
    { text: "PBL 기말 발표  |  20251016 구진모  |  2026.12.09", options: { fontSize: 14, color: C.accent6 } },
  ], { placeholder: "body" });
  card(s, 8.55, 0.9, 4.2, 4.2, C.background1);
  img(s, FIG("v1_cad_title.png"), 8.65, 1.0, 4.0, 4.0);
  txt(s, "중간 과제의 MISUMI 실물 부품 CAD 조립을 \n출발점으로,\n가열·하중·비전·제어·안전을 다시 설계했습니다.", { x: 8.55, y: 5.35, w: 4.2, h: 0.9, fontSize: 13, color: C.background2 });
  s.addNotes("중간 과제에서 만든 MISUMI 실물 부품 기반 수동 다이본더를 기말에서 어떻게 고도화했는지 발표합니다.");
}

// =============== 2. 기말 과제 구성 ===============
{
  const s = content("개요", "기말 과제는 네 가지 산출물로 구성했습니다");
  const items = [
    ["장비 고도화", "v1의 한계 6가지를 열·하중·비전·제어·안전 측면에서 재설계", "가열 82\u00a0s · 하중 RMS 0.09\u00a0N · 정렬 100\u00a0% ≤1\u00a0µm"],
    ["기술 보고서", "설계 철학, 아키텍처, 트러블슈팅 9건과 개선 결과·3D FEA를 17쪽으로 정리", "docx/pdf + README + TROUBLESHOOTING.md"],
    ["최종 시연", "디지털 트윈 시뮬레이션 영상(3분, 음성 설명)과 3D 조작 시뮬레이터", "SIL 7개 시나리오 모두 PASS"],
    ["GitHub 관리", "브랜치·커밋으로 이력 관리, 트러블슈팅을 Issue 템플릿으로 등록", "README · Issues · 커밋 로그"],
  ];
  const cw = 2.85, gap = 0.27, y = 1.65;
  items.forEach((it, i) => {
    const x = 0.6 + i * (cw + gap);
    card(s, x, y, cw, 4.6);
    circleNum(s, i + 1, x + 0.3, y + 0.35);
    txt(s, it[0], { x: x + 0.3, y: y + 1.05, w: cw - 0.6, h: 0.5, fontSize: 20, bold: true });
    txt(s, it[1], { x: x + 0.3, y: y + 1.65, w: cw - 0.6, h: 1.6, fontSize: 14, color: C.text2 });
    txt(s, it[2], { x: x + 0.3, y: y + 3.4, w: cw - 0.6, h: 0.95, fontSize: 13, bold: true, color: C.accent2 });
  });
  s.addNotes("평가 기준의 세 가지 핵심(장비 고도화, 기술 보고서, 최종 시연)에 GitHub 기반 관리를 더해 네 가지 산출물로 정리했습니다.");
}

// =============== 3. MISUMI 실물 CAD ===============
pres.addSection({ title: "중간 과제 회고" });
{
  const s = content("중간 과제 회고", "중간 과제: MISUMI 실물 부품 3D CAD로 만든 ‘제작 가능한’ 설계");
  // 왼쪽: 조립 이미지
  card(s, 0.6, 1.45, 3.75, 5.3, C.background2);
  fit(FIG("midterm/image4.png"), 976, 1212, 0.7, 1.55, 3.55, 4.6, s);
  txt(s, "MISUMI STEP 파일로 조립한 중간 과제 어셈블리", { x: 0.75, y: 6.2, w: 3.45, h: 0.45, fontSize: 11, color: C.text2, align: "center" });
  // 가운데: 작업 흐름
  const steps = [
    ["AI로 박스 배치", "기능 블록 크기와 위치를 먼저 정함"],
    ["MISUMI 부품 선정", "카탈로그 사양으로 고르고 STEP 다운로드"],
    ["Fusion 360 조립", "실물 형상·치수 그대로 어셈블리"],
    ["간섭·하중 검토", "50 N 하중에 맞춰 XY 스테이지 재선정"],
  ];
  steps.forEach((st, i) => {
    const y = 1.5 + i * 1.32;
    circleNum(s, i + 1, 4.7, y, 0.48);
    txt(s, st[0], { x: 5.35, y: y - 0.02, w: 3.0, h: 0.4, fontSize: 16, bold: true });
    txt(s, st[1], { x: 5.35, y: y + 0.4, w: 3.0, h: 0.6, fontSize: 12, color: C.text2 });
  });
  // 오른쪽: 부품 표
  const rows = [
    ["LCF8-4040", "4040 알루미늄 프레임"],
    ["LV-143", "수동 Z 스테이지"],
    ["E-XYPBG90", "XY 스테이지 (117.6 N)"],
    ["RTRS80-R", "θ 회전 스테이지"],
    ["MCHK6-50", "카트리지 히터"],
    ["UMM1", "로드셀"],
    ["VPMB10WN-4J", "진공 패드 홀더"],
    ["FXGA", "카메라 지지 암"],
  ];
  const hdr = { bold: true, color: C.background1, fill: { color: C.text1 }, fontSize: 12 };
  s.addTable([[{ text: "MISUMI 형번", options: hdr }, { text: "역할", options: hdr }], ...rows.map((r, i) => r.map((c, j) => ({ text: c, options: { fontSize: 12, bold: j === 0, color: C.text1, fill: { color: i % 2 ? C.background1 : C.background2 } } })))],
    { x: 8.55, y: 1.5, w: 4.2, colW: [1.7, 2.5], rowH: 0.36, border: { type: "none" }, margin: [0, 0.08, 0, 0.08], valign: "middle", objectName: nm("tbl") });
  card(s, 8.55, 5.0, 4.2, 1.75, C.background2);
  txt(s, "왜 실물 CAD인가", { x: 8.75, y: 5.12, w: 3.8, h: 0.35, fontSize: 14, bold: true, color: C.accent1 });
  txt(s, "구매 가능한 형번과 실제 치수로 조립해야 간섭·하중·크기를 숫자로 검토하고 그대로 주문·제작할 수 있습니다. (프레임 400×400×500 mm)", { x: 8.75, y: 5.5, w: 3.8, h: 1.15, fontSize: 12, color: C.text1 });
  s.addNotes("중간 과제는 개념도가 아니라 실제로 만들 수 있는 장비를 목표로 했습니다. AI로 기능 블록 배치를 먼저 잡고, MISUMI 카탈로그에서 실물 부품을 골라 STEP CAD를 내려받아 Fusion 360에서 조립했습니다. 예를 들어 처음 고른 XY 스테이지 XYCRSC80-A는 허용하중 39.2 N으로 50 N 압착에 부족해 117.6 N인 E-XYPBG90으로 다시 골랐습니다.");
}

// =============== 4. CAD 없는 부품 = 조건 만족 가정 ===============
{
  const s = content("중간 과제 회고", "CAD가 없는 부품은 요구 조건을 만족하는 형상으로 가정했습니다");
  card(s, 0.6, 1.45, 4.3, 5.3, C.background2);
  fit(FIG("midterm/image8.png"), 1510, 1160, 0.75, 1.6, 4.0, 3.1, s);
  txt(s, "실제 쓰려던 핫플레이트(MISUMI HTPLTA)는 3D CAD가 제공되지 않아, 금속 블록 + 카트리지 히터로 직접 모델링", { x: 0.8, y: 4.85, w: 3.9, h: 0.85, fontSize: 12, color: C.text2 });
  txt(s, "가정의 원칙: 크기·질량·출력·하중을 조건으로 먼저 정하고, 그 조건을 만족하는 등가 형상으로 그린다", { x: 0.8, y: 5.75, w: 3.9, h: 0.85, fontSize: 12, bold: true, color: C.accent1 });
  const items = [
    ["가열부 (핫플레이트)", "SUS316 60×60×20 mm 블록 + 100 W 히터로 가정", "조건: 400 °C, 다이 영역 균일", "기말 검증: 43분·고손실 미도달 → 300 W 소형 블록 82 s"],
    ["디스펜서", "실물 CAD 없음 → 시린지·니들 외형을 사양 치수로 모델링", "조건: 도포량·위치·시간 제어", "기말 검증: 펌웨어 DISPENSE 0.8 s 시간 토출"],
    ["카메라·렌즈", "Basler ace 2 본체 + 25 mm 렌즈 외형을 후보로 가정", "조건: ±1 µm 정렬", "기말 검증: 10.5 µm/px 부족 → 2× 텔레센트릭 1.7 µm/px"],
    ["커버·배관·배선", "가독성을 위해 유리판·호스·전선은 도면에서 생략", "조건: 안전 차폐, 진공·전원 경로", "기말 검증: 도어·진공 인터락으로 명세화"],
  ];
  const cw = 3.75, ch = 2.5;
  items.forEach((it, i) => {
    const x = 5.2 + (i % 2) * (cw + 0.3), y = 1.45 + Math.floor(i / 2) * (ch + 0.3);
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w: cw, h: ch, rectRadius: 0.08, fill: { color: C.background1 }, line: { color: C.accent6, width: 1 }, objectName: nm("outline") });
    circleNum(s, i + 1, x + 0.22, y + 0.22, 0.42);
    txt(s, it[0], { x: x + 0.8, y: y + 0.22, w: cw - 1.0, h: 0.42, fontSize: 15, bold: true, valign: "middle" });
    txt(s, it[1], { x: x + 0.25, y: y + 0.8, w: cw - 0.5, h: 0.6, fontSize: 12 });
    txt(s, it[2], { x: x + 0.25, y: y + 1.4, w: cw - 0.5, h: 0.35, fontSize: 12, color: C.text2 });
    txt(s, it[3], { x: x + 0.25, y: y + 1.8, w: cw - 0.5, h: 0.6, fontSize: 12, bold: true, color: C.accent2 });
  });
  s.addNotes("MISUMI에 3D CAD가 없는 부품은 그 부품이 만족해야 할 조건을 먼저 숫자로 정하고, 조건을 만족하는 등가 형상으로 가정해 그렸습니다. 대표적으로 핫플레이트는 CAD가 없어 SUS316 블록과 카트리지 히터로 직접 만들었습니다. 기말에서는 이 가정들을 해석으로 검증했고, 가열부처럼 조건을 만족하지 못한 가정은 재설계했습니다.");
}

// =============== 5. v1 한계 ===============
{
  const s = content("중간 과제 회고", "중간 설계를 정량 검증해 보니 여섯 가지 개선 과제가 드러났습니다");
  card(s, 0.6, 1.45, 4.3, 5.3, C.background2);
  fit(FIG("v1_cad_assembly.png"), 725, 620, 0.75, 1.7, 4.0, 3.45, s);
  txt(s, "v1 최종 어셈블리 (중간 과제)", { x: 0.8, y: 5.4, w: 3.9, h: 0.4, fontSize: 12, color: C.text2, align: "center" });
  const lim = [
    ["가열", "100 W로 400 °C까지 약 43분, 고손실이면 276 °C에서 포화"],
    ["열 영향", "정밀 스테이지 71 °C, 한쪽 고정 블록 중심 180 µm 이동"],
    ["하중", "200 N/mm 직결: 2 µm 조작 = 0.4 N, 피크 66 N"],
    ["비전", "10.5 µm/px로 ±1 µm 달성률 76.7 %"],
    ["제어", "결선·제어 루프 미구현, PID 와인드업 위험"],
    ["안전", "단선·과부하·진공 상실 대응 없음"],
  ];
  lim.forEach((l, i) => {
    const y = 1.45 + i * 0.8;
    s.addShape(pres.shapes.OVAL, { x: 5.25, y: y + 0.08, w: 0.32, h: 0.32, fill: { color: C.accent3 }, line: { color: C.accent3 }, objectName: nm("dot") });
    txt(s, l[0], { x: 5.75, y, w: 1.4, h: 0.5, fontSize: 16, bold: true, valign: "middle" });
    txt(s, l[1], { x: 7.2, y, w: 5.5, h: 0.5, fontSize: 14, color: C.text2, valign: "middle" });
  });
  txt(s, "가열 시간(중간 발표 약 44분, 기말 재해석 42.8분)과 고손실 시 미도달은 중간 발표에서 이미 제시한 내용이고, 나머지는 기말에 같은 v1 설계를 해석해 얻은 값입니다. 로드맵상 중간(5~8주차)은 기구 설계, KPI 최종 검증은 13~16주차 단계입니다.", { x: 5.25, y: 6.2, w: 7.45, h: 0.65, fontSize: 11, color: C.text2 });
  s.addNotes("중간 단계는 실물 부품으로 제작 가능한 기구를 완성하는 것이 목표였고, 기말에서 그 설계를 정량 해석하자 여섯 가지 개선 과제가 드러났습니다. 이것이 기말 고도화의 출발점입니다.");
}

// =============== 6. 설계 철학 ===============
pres.addSection({ title: "설계" });
{
  const s = content("설계", "v2는 다섯 가지 원칙으로 다시 설계했습니다");
  const ps = [
    ["보이는 공정", "온도·하중 실시간 그래프, 상태머신 단계 표시, 레시피 입력"],
    ["안전이 기능보다 우선", "인터락 10종 + FAULT 래치, E-stop·서모스탯 2중 차단"],
    ["데이터로 검증", "열·하중·비전 해석, 30회 몬테카를로, SIL 자동 시험"],
    ["하드웨어 독립 코어", "C++ 제어 코어를 PC에서 먼저 시험한 뒤 ESP32에 탑재"],
    ["실물 기반 실현 가능성", "v1 MISUMI 부품 유지, 신규 부품은 사양 명시(BOM)"],
  ];
  const cw = 2.3, gap = 0.15;
  ps.forEach((p, i) => {
    const x = 0.6 + i * (cw + gap);
    card(s, x, 1.6, cw, 4.0);
    circleNum(s, i + 1, x + 0.25, 1.85);
    txt(s, p[0], { x: x + 0.25, y: 2.6, w: cw - 0.5, h: 0.9, fontSize: 17, bold: true });
    txt(s, p[1], { x: x + 0.25, y: 3.55, w: cw - 0.5, h: 1.9, fontSize: 13, color: C.text2 });
  });
  card(s, 0.6, 5.85, 12.1, 0.85, C.text1);
  txt(s, "④는 v1에서 제어 루프가 구현되지 못한 근본 원인(하드웨어 없이는 시험 불가)에 대한 답입니다. 제어 코어를 가상 장비로 먼저 검증합니다.", { x: 0.85, y: 5.85, w: 11.6, h: 0.85, fontSize: 14, color: C.background1, valign: "middle" });
}

// =============== 7. 아키텍처 ===============
{
  const s = content("설계", "센싱 → 10 ms 제어 코어 → 액추에이터, PC는 비전·HMI 담당");
  fit(FIG("system_architecture.png"), 1280, 720, 0.6, 1.4, 8.6, 5.4, s);
  const pts = [
    ["ESP32-S3", "10 ms 주기 상태머신·PID·인터락"],
    ["센서", "AD8495+ADS1115 860 SPS, NAU7802 320 SPS"],
    ["구동", "TMC2209 1/16 + 1 mm 볼스크루 = 0.3125 µm/step"],
    ["가열", "SSR 시분할, 기판 300 W · 툴 150 W"],
    ["호스트", "비전 정렬 + HMI, 1 s 하트비트 워치독"],
  ];
  pts.forEach((p, i) => {
    const y = 1.5 + i * 1.04;
    txt(s, p[0], { x: 9.5, y, w: 3.2, h: 0.38, fontSize: 15, bold: true, color: C.accent2 });
    txt(s, p[1], { x: 9.5, y: y + 0.38, w: 3.2, h: 0.6, fontSize: 12, color: C.text2 });
  });
}

// =============== 8~10. 개선 결과 ===============
pres.addSection({ title: "고도화 결과" });
function resultSlide(title, fig, iw, ih, stats, note) {
  const s = content("고도화 결과", title);
  fit(FIG(fig), iw, ih, 0.6, 1.35, 12.1, 3.7, s);
  const n = stats.length, w = (12.1 - (n - 1) * 0.3) / n;
  stats.forEach((st, i) => {
    const x = 0.6 + i * (w + 0.3);
    card(s, x, 5.2, w, 1.6);
    stat(s, x + 0.25, 5.4, w - 0.5, st[0], st[1], st[2] || C.accent2);
  });
  if (note) s.addNotes(note);
  return s;
}
resultSlide("가열: 소형 블록 + 300 W + 안티와인드업 PID로 82 s 만에 400 °C", "thermal_heatup.png", 1920, 704,
  [["43분 → 82 s", "400 °C 도달 (v1 → v2)"], ["198 → 1.8 °C", "PID 오버슈트 (와인드업 → 조건부 적분)"], ["71 → 26.8 °C", "정밀 스테이지 온도 (냉각판·점지지)"], ["0.74 °C", "툴 400 °C 유지 오차 (피드포워드)"]],
  "SUS316 큰 블록 대신 40×40×10 mm 블록과 150 W 히터 2개를 쓰고, ZrO2 스탠드오프로 점지지해 하향 전도를 줄였습니다. 일반 PID는 포화 중 적분이 쌓여 198 °C 오버슈트가 났고, 조건부 적분과 램프, 피드포워드로 1.8 °C까지 줄였습니다.");
resultSlide("하중: 컴플라이언스 스프링 + 힘 PI 제어로 RMS 오차 0.09 N", "force_control.png", 1920, 688,
  [["2.14 → 0.09 N", "하중 RMS 오차 (30회 평균)"], ["66 → 50.3 N", "초기 피크 하중"], ["36 → 100 %", "±1 N 유지율"], ["3 mN/step", "힘 분해능 (k_eff 9.52 N/mm)"]],
  "200 N/mm로 직결된 v1에서는 2 µm 조작이 0.4 N이 되어 미세 조정이 어려웠습니다. 10 N/mm 스프링을 직렬로 넣어 힘 분해능을 3 mN/step으로 높이고, 10 ms 힘 PI 제어로 툴 열팽창 97 µm 외란도 0.21 N 이내로 억제했습니다.");
resultSlide("비전: 텔레센트릭 렌즈 + 서브픽셀 정합으로 30회 모두 1 µm 이내", "vision_repeatability.png", 2080, 672,
  [["10.5 → 1.7", "물체면 분해능 (µm/px)"], ["76.7 → 100 %", "정렬 ≤ 1 µm 달성률 (30회)"], ["0.57 µm", "최대 정렬 오차 (v2)"], ["0.5 px → 0", "원점 계통 오차 버그 수정"]],
  "NCC 템플릿 정합과 포물선 서브픽셀 보간, 9점 아핀 캘리브레이션을 사용합니다. 개발 중 영상 중심을 따로 빼던 버그로 0.5 px 바이어스가 생겼고, 아핀 절편을 티칭 원점으로 쓰도록 고쳤습니다.");

// =============== 3D FEA ===============
const FEA = JSON.parse(fs.readFileSync(path.join(ROOT, "data/fea_results.json"), "utf8"));
{
  const k = FEA.block_mech.kinematic, c = FEA.block_mech.clamp, b = FEA.block;
  resultSlide(`3D FEA 가열 블록: 3점 V홈 지지로 400 °C에서도 중심 이동 ${k.center_drift_xy_um.toFixed(1)} µm`, "fea_block.png", 2400, 736,
    [[`${b.P_hold_W.toFixed(0)} W`, "400 °C 유지 전력 (집중용량 모델 29 W)"],
     [`${b.dT_die_C.toFixed(2)} °C`, "다이 영역 상면 ΔT (2D 해석 1.0 °C)"],
     [`${c.center_drift_xy_um.toFixed(0)} → ${k.center_drift_xy_um.toFixed(1)} µm`, "중심 XY 이동 (한쪽 클램프 → 3점 V홈)"],
     [`${k.vm_p99_MPa.toFixed(0)} MPa`, `열응력 99 % (400 °C 항복 125 MPa의 1/${Math.floor(k.safety_vs_yield)})`]],
    `MISUMI 카탈로그 치수와 v2 설계 치수로 SUS304 40×40×10 mm 블록을 8절점 육면체 요소 ${b.mesh_elements}개로 나누고, 정상상태 열전도와 열팽창을 3D로 풀었습니다. 다이 영역을 400 °C로 유지하는 데 ${b.P_hold_W.toFixed(0)} W가 필요해 집중용량 모델 29 W와 10 % 안에서 일치했습니다. 열응력은 항복의 1/7 수준이라 문제가 되지 않고, 핵심은 지지 방식입니다. 한쪽을 클램프하면 블록 중심이 ${c.center_drift_xy_um.toFixed(0)} µm 이동하지만, 3점 V홈 키네마틱 마운트는 ${k.center_drift_xy_um.toFixed(1)} µm로 ±1 µm 정렬 목표 안에 듭니다. 상면은 높이 방향으로 ${k.center_dz_um.toFixed(0)} µm 올라오지만 Z축이 하중 0.5 N 접촉 검출로 찾아가므로 영향이 없습니다.`);
  const fr = FEA.frame_rigid, fs_ = FEA.frame_semi;
  resultSlide(`3D FEA 프레임: 1차 고유진동수 ${fs_.freq_Hz[0].toFixed(0)} Hz 이상, 50 N 반력 변형 ${fs_.dz_um_50N.toFixed(1)} µm 이하`, "fea_frame.png", 2400, 768,
    [[`${fs_.freq_Hz[0].toFixed(0)}~${fr.freq_Hz[0].toFixed(0)} Hz`, "1차 고유진동수 (반강결합~강결합)"],
     [`${(fs_.freq_Hz[0] / 12).toFixed(1)}배`, "12 Hz 환경 진동 대비 최소 여유"],
     [`${(fs_.k_frame_N_per_mm / 1000).toFixed(1)} N/µm`, "본딩 하중 경로 프레임 강성"],
     [`${FEA.k_eff_v2_old_N_per_mm.toFixed(2)} → ${FEA.k_eff_v2_with_frame_N_per_mm.toFixed(2)}`, "k_eff (N/mm), 프레임 포함해도 0.2 % 변화"]],
    "MISUMI 4040 프로파일로 만든 400×400×500 mm 프레임을 3D 보 요소로 해석했습니다. 단면 성질은 카탈로그 근사값을 썼고, 브래킷 결합이 완전 강체인 경우와 결합부 강성을 5 %로 낮춘 경우를 함께 계산했습니다. 1차 고유진동수가 59~112 Hz로, 하중 해석에서 가정한 12 Hz 환경 진동보다 충분히 높아 공진 위험이 없습니다. 50 N 본딩 반력에 상부 지지보는 10 µm 이하로만 올라가고, 프레임을 하중 경로에 넣어도 유효 강성 변화가 0.2 %라 하중 제어 결과는 그대로입니다.");
}

// =============== 11. 제어·안전 ===============
{
  const s = content("고도화 결과", "제어·안전: 고장을 넣어도 히터는 즉시 0 W, FAULT는 래치됩니다");
  fit(FIG("fault_overload.png"), 1280, 720, 0.6, 1.4, 7.6, 4.3, s);
  txt(s, "SIL 시험: 가압 중 이물 +15 N 주입 → OVERLOAD 래치, Z 후퇴", { x: 0.6, y: 5.8, w: 7.6, h: 0.4, fontSize: 12, color: C.text2 });
  const sc = [["normal", "PREHEAT → DONE 97.6 s"], ["tc_open", "열전대 단선 → TC_OPEN"], ["overload", "+15 N → OVERLOAD"], ["vacuum_lost", "다이 낙하 → VACUUM_LOST"], ["estop", "가압 중 → ESTOP"], ["door", "정렬 중 → DOOR"], ["heater_fail", "SSR 고장 → HEAT_TIMEOUT"]];
  card(s, 8.55, 1.4, 4.2, 5.35);
  txt(s, "SIL 7개 시나리오", { x: 8.8, y: 1.55, w: 2.6, h: 0.45, fontSize: 16, bold: true });
  txt(s, "7 / 7 PASS", { x: 10.9, y: 1.55, w: 1.65, h: 0.45, fontSize: 16, bold: true, color: C.accent4, align: "right" });
  sc.forEach((r, i) => {
    const y = 2.15 + i * 0.62;
    txt(s, r[0], { x: 8.8, y, w: 1.55, h: 0.5, fontSize: 13, bold: true, valign: "middle" });
    txt(s, r[1], { x: 10.35, y, w: 2.25, h: 0.5, fontSize: 12, color: C.text2, valign: "middle" });
  });
  s.addNotes("인터락 10종을 펌웨어 코어에 넣고, 제어 코어를 가상 장비에 연결해 7개 고장 시나리오를 자동 시험했습니다. 모두 기대한 FAULT가 래치되고 히터, 진공, 디스펜서가 즉시 꺼졌습니다.");
}

// =============== 12. 트러블슈팅 ===============
{
  const s = content("고도화 결과", "트러블슈팅 9건: 현상 → 원인 → 해결 → 정량 효과");
  const rows = [
    ["TS-01", "100 W로 400 °C 미도달", "소형 블록 + 300 W + 점지지", "43분 → 82 s"],
    ["TS-02", "정밀 스테이지 과열", "냉각판 + STAGE_HOT 인터락", "71 → 26.8 °C"],
    ["TS-03", "PID 적분 와인드업", "조건부 적분 + 램프 + FF", "198 → 1.8 °C"],
    ["TS-04", "열팽창 정렬 드리프트", "3점 V홈 대칭 마운트", "180 µm → ≈0"],
    ["TS-05", "직결 Z축 하중 흔들림", "스프링 + 힘 PI", "RMS 2.14 → 0.09 N"],
    ["TS-06", "비전 분해능 부족", "2× 텔레센트릭", "76.7 → 100 %"],
    ["TS-07", "0.5 px 계통 오차 (버그)", "아핀 절편을 원점으로", "5.2 → 0.2 µm"],
    ["TS-08", "센서 샘플링 느림", "ADS1115·NAU7802", "10 ms당 3샘플+"],
    ["TS-09", "에러 핸들링 부재", "인터락 10종 + SIL", "7/7 PASS"],
  ];
  const hdr = { bold: true, color: C.background1, fill: { color: C.text1 }, fontSize: 13 };
  s.addTable([["번호", "현상", "해결", "효과"].map((h) => ({ text: h, options: hdr })),
    ...rows.map((r, i) => r.map((c, j) => ({ text: c, options: { fontSize: 13, bold: j === 0 || j === 3, color: j === 3 ? C.accent2 : C.text1, fill: { color: i % 2 ? C.background1 : C.background2 } } })))],
    { x: 0.6, y: 1.4, w: 12.1, colW: [1.2, 3.9, 4.0, 3.0], rowH: 0.5, border: { type: "none" }, margin: [0, 0.12, 0, 0.12], valign: "middle", objectName: nm("tbl") });
  s.addNotes("각 항목은 GitHub Issue 템플릿으로도 정리했습니다. TS-07은 개발 중 실제로 발견한 버그입니다.");
}

// =============== 13. KPI ===============
{
  const s = content("고도화 결과", "핵심 성과: 목표 KPI를 모두 시뮬레이션으로 만족했습니다");
  const k = [
    ["82 s", "400 °C 도달", "v1 약 43분"],
    ["0.09 N", "본딩 하중 RMS 오차", "v1 2.14 N"],
    ["100 %", "정렬 ≤ 1 µm (30회)", "v1 76.7 %"],
    ["1.8 °C", "온도 오버슈트", "와인드업 시 198 °C"],
    ["26.8 °C", "정밀 스테이지 (30분)", "v1 71 °C"],
    ["7 / 7", "SIL 고장 시나리오 PASS", "인터락 10종"],
  ];
  k.forEach((it, i) => {
    const x = 0.6 + (i % 3) * 4.1, y = 1.45 + Math.floor(i / 3) * 2.65;
    card(s, x, y, 3.9, 2.4, i === 0 ? C.text1 : C.background2);
    const dark = i === 0;
    txt(s, it[0], { x: x + 0.3, y: y + 0.25, w: 3.3, h: 1.0, fontSize: 44, bold: true, color: dark ? C.background1 : C.accent2, valign: "bottom" });
    txt(s, it[1], { x: x + 0.3, y: y + 1.35, w: 3.3, h: 0.45, fontSize: 16, bold: true, color: dark ? C.background1 : C.text1 });
    txt(s, it[2], { x: x + 0.3, y: y + 1.8, w: 3.3, h: 0.4, fontSize: 13, color: dark ? C.background2 : C.text2 });
  });
  s.addNotes("모든 수치는 해석·시뮬레이션 결과이며 실측 검증은 향후 과제입니다.");
}

// =============== 14. 시연 (사용자 요청으로 시연 슬라이드는 제외) ===============
pres.addSection({ title: "시연" });

// =============== 15. 3D 시뮬레이터 화면 구성 ===============
{
  const s = content("시연", "3D 조작 시뮬레이터: 한 화면에서 운전·관찰·정렬·감시");
  const iw = 8.4, ih = iw * 2000 / 3200;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.55, y: 1.35, w: iw + 0.1, h: ih + 0.1, rectRadius: 0.05, fill: { color: C.background2 }, line: { color: C.accent6, width: 0.75 }, objectName: nm("frame") });
  img(s, FIG("sim/sim_dwell_ui.png"), 0.6, 1.4, iw, ih);
  // 화면 위 번호 표시 (스크린샷 좌표 비율)
  const marks = [[0.03, 0.12], [0.30, 0.20], [0.24, 0.86], [0.79, 0.11], [0.79, 0.44]];
  marks.forEach((m, i) => circleNum(s, i + 1, 0.6 + iw * m[0] - 0.19, 1.4 + ih * m[1] - 0.19, 0.38));
  const items = [
    ["운전 패널", "자동/수동 모드, START·ABORT·RESET, E-STOP, 도어·통신 스위치, 수동 조그, 레시피"],
    ["3D 디지털 트윈", "MISUMI CAD 배치를 따른 장비 모델. 드래그 회전·확대, 부품 클릭 시 형번·출처 표시"],
    ["공정 단계 카드", "예열 → 도포 → 정렬 → 흡착 → 접근 → 가압 → 유지·가열 → 해제 → 냉각 진행률"],
    ["실시간 모니터", "툴·기판·스테이지 온도, 하중, Z 높이, 진공, 히터 출력"],
    ["비전 정렬", "두 피듀셜 마크 화면, ΔX·ΔY·Δθ 판정, XYθ 조그와 자동 정렬"],
  ];
  items.forEach((it, i) => {
    const y = 1.4 + i * 1.04;
    circleNum(s, i + 1, 9.35, y + 0.02, 0.38);
    txt(s, it[0], { x: 9.85, y, w: 2.85, h: 0.38, fontSize: 14, bold: true, valign: "middle" });
    txt(s, it[1], { x: 9.85, y: y + 0.4, w: 2.85, h: 0.6, fontSize: 11, color: C.text2 });
  });
  txt(s, "아래쪽(스크롤): 온도·하중 그래프, 고장 주입, 설계 비교(v1 방식), 인터락 10종, 이벤트 로그, CSV 복사", { x: 0.6, y: 1.5 + ih + 0.1, w: iw, h: 0.45, fontSize: 12, color: C.text2 });
  s.addNotes("화면은 왼쪽 운전 패널, 가운데 3D 디지털 트윈과 공정 단계 카드, 오른쪽 실시간 모니터와 비전 정렬로 구성됩니다. 장비 HMI처럼 한 화면에서 운전하고, 관찰하고, 정렬하고, 감시할 수 있게 했습니다.");
}

// =============== 16. 3D 시뮬레이터 기능 ===============
{
  const s = content("시연", "3D 조작 시뮬레이터 기능: 중간 시뮬레이터에서 무엇이 좋아졌나");
  card(s, 0.6, 1.4, 4.6, 5.35);
  fit(FIG("sim/sim_dwell_3d.png"), 1780, 1542, 0.75, 1.55, 4.3, 3.73, s);
  txt(s, "가압·유지 단계 확대: 400 °C로 가열된 툴(빨강)이 다이를 누르고 컴플라이언스 스프링이 압축됨", { x: 0.8, y: 5.4, w: 4.2, h: 0.75, fontSize: 11, color: C.text2 });
  txt(s, "Z·정렬 이동은 눈에 보이도록 10~100배 과장 표시", { x: 0.8, y: 6.15, w: 4.2, h: 0.4, fontSize: 11, bold: true, color: C.accent1 });
  const F = [
    ["실제 제어 로직으로 동작", "정해진 애니메이션이 아니라 펌웨어 상태머신·PID·인터락과 SIL 플랜트 모델의 계산 결과로 움직임"],
    ["수동 조작 모드", "X·Y·θ·Z 조그, Z 0.05 mm 미세 이송, 진공·예열·토출 개별 시험, 접촉 시 하중 계측"],
    ["비전 정렬 실습", "카메라 화면을 보며 ±1 µm·0.01° 이내로 직접 정렬하거나 자동 비전 보정"],
    ["고장 주입·인터락", "열전대 단선·이물·진공 누설·히터 고장, E-STOP·도어 → FAULT 래치와 RESET 조건"],
    ["v1 설계와 비교", "안티와인드업·툴 피드포워드·컴플라이언스 스프링을 끄면 v1 문제가 재현됨"],
    ["부품 정보와 가이드", "부품 클릭 시 MISUMI 실물/가정/v2 신규 구분, 다음 조작 강조, 알림, Esc 비상정지"],
  ];
  const cw = 3.6, ch = 1.6;
  F.forEach((f, i) => {
    const x = 5.5 + (i % 2) * (cw + 0.2), y = 1.4 + Math.floor(i / 2) * (ch + 0.27);
    card(s, x, y, cw, ch);
    circleNum(s, i + 1, x + 0.2, y + 0.2, 0.38);
    txt(s, f[0], { x: x + 0.7, y: y + 0.2, w: cw - 0.85, h: 0.38, fontSize: 14, bold: true, valign: "middle" });
    txt(s, f[1], { x: x + 0.2, y: y + 0.7, w: cw - 0.4, h: 0.85, fontSize: 11, color: C.text2 });
  });
  s.addNotes("중간고사 때 만든 시뮬레이터는 정해진 순서를 보여 주는 데모였다면, 이번 시뮬레이터는 펌웨어와 같은 제어 로직으로 동작하는 디지털 트윈입니다. 수동 조작, 비전 정렬, 고장 주입, v1 설계 비교, 부품 정보까지 교육용 실습 도구로 쓸 수 있게 만들었습니다.");
}

// =============== 15. 마무리 ===============
{
  const s = pres.addSlide({ masterName: "DARK", sectionTitle: "시연" });
  s.addText("한계와 다음 단계", { placeholder: "title" });
  s.addText("모든 성과는 해석·시뮬레이션 기반이며, 실물 제작 후 실측으로 확인해야 합니다.", { placeholder: "body" });
  const nx = [
    ["실측 검증", "열화상·로드셀 교정으로 모델 파라미터 보정"],
    ["STEP 기반 FEA 검증", "Fusion 360 Simulation에서 실물 STEP으로 재해석"],
    ["드리프트 보상", "온도별 피듀셜 위치 측정 → 보상 테이블"],
    ["교육 콘텐츠", "온라인 시뮬레이터로 실습 과제 구성"],
  ];
  nx.forEach((n, i) => {
    const y = 1.2 + i * 1.3;
    circleNum(s, i + 1, 8.6, y + 0.05, 0.5);
    txt(s, n[0], { x: 9.3, y, w: 3.5, h: 0.45, fontSize: 17, bold: true, color: C.background1 });
    txt(s, n[1], { x: 9.3, y: y + 0.45, w: 3.5, h: 0.6, fontSize: 13, color: C.background2 });
  });
  txt(s, "감사합니다", { x: 0.7, y: 6.2, w: 6, h: 0.6, fontSize: 22, bold: true, color: C.accent1 });
}

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
