"""기술 보고서(docx) 생성: python tools/build_report.py -> docs/report/교육용다이본더_v2_기말보고서.docx"""
import json
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT  # noqa: F401
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "docs" / "figures"
OUTDIR = ROOT / "docs" / "report"
OUTDIR.mkdir(parents=True, exist_ok=True)
TH = json.loads((ROOT / "data/thermal_results.json").read_text())
FO = json.loads((ROOT / "data/force_results.json").read_text())
VI = json.loads((ROOT / "data/vision_results.json").read_text())
FE = json.loads((ROOT / "data/fea_results.json").read_text())

NAVY = RGBColor(0x0F, 0x1F, 0x3D)
BLUE = RGBColor(0x1F, 0x5F, 0xAD)
GRAY = RGBColor(0x55, 0x5F, 0x6D)
FONT = "맑은 고딕"

doc = Document()
sec = doc.sections[0]
sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
sec.left_margin = sec.right_margin = Cm(2.2)
sec.top_margin, sec.bottom_margin = Cm(2.0), Cm(2.0)


def set_font(run, size=None, bold=None, color=None, name=FONT):
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    if size: run.font.size = Pt(size)
    if bold is not None: run.bold = bold
    if color is not None: run.font.color.rgb = color


st = doc.styles["Normal"]
st.font.name = FONT
st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
st.font.size = Pt(10.5)
st.paragraph_format.line_spacing = 1.35
st.paragraph_format.space_after = Pt(4)
for lvl, sz, col in [(1, 16, NAVY), (2, 13, BLUE), (3, 11.5, NAVY)]:
    hs = doc.styles[f"Heading {lvl}"]
    hs.font.name = FONT
    hs.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    hs.font.size = Pt(sz)
    hs.font.bold = True
    hs.font.color.rgb = col
    hs.paragraph_format.space_before = Pt(14 if lvl == 1 else 10)
    hs.paragraph_format.space_after = Pt(6)
    hs.paragraph_format.keep_with_next = True


def P(text="", bold=False, size=None, color=None, align=None, italic=False, after=None):
    p = doc.add_paragraph()
    # **굵게** 마크업 지원
    parts = text.split("**")
    for i, t in enumerate(parts):
        if not t:
            continue
        r = p.add_run(t)
        set_font(r, size, bold or (i % 2 == 1), color)
        r.italic = italic
    if align: p.alignment = align
    if after is not None: p.paragraph_format.space_after = Pt(after)
    return p


def B(text, level=0):
    p = doc.add_paragraph(style="List Bullet" if level == 0 else "List Bullet 2")
    parts = text.split("**")
    for i, t in enumerate(parts):
        if t:
            set_font(p.add_run(t), None, i % 2 == 1)
    p.paragraph_format.space_after = Pt(2)
    return p


def H(text, lvl=1):
    return doc.add_heading(text, level=lvl)


def shade(cell, hex_):
    tcPr = cell._element.get_or_add_tcPr()
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear"); sh.set(qn("w:color"), "auto"); sh.set(qn("w:fill"), hex_)
    tcPr.append(sh)


def T(header, rows, widths=None, size=9.5, first_col_bold=False):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        c.text = ""
        set_font(c.paragraphs[0].add_run(h), size, True, RGBColor(0xFF, 0xFF, 0xFF))
        shade(c, "1F3A68")
    for ri, row in enumerate(rows):
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            parts = str(v).split("**")
            for k, s in enumerate(parts):
                if s:
                    set_font(cells[i].paragraphs[0].add_run(s), size, (k % 2 == 1) or (first_col_bold and i == 0))
            if ri % 2 == 1:
                shade(cells[i], "F1F5FB")
    if widths:
        t.autofit = False
        for i, w in enumerate(widths):
            t.columns[i].width = Cm(w)
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


fig_no = [0]


def F(name, caption, width=16.0):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(FIG / name), width=Cm(width))
    fig_no[0] += 1
    c = P(f"그림 {fig_no[0]}. {caption}", size=9, color=GRAY, align=WD_ALIGN_PARAGRAPH.CENTER, after=8)
    return c


def page_break():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


# =============================== 표지 ===============================
for _ in range(5):
    doc.add_paragraph()
P("첨단 반도체 패키징 PBL  |  기말고사 대체 과제", size=12, color=BLUE, align=WD_ALIGN_PARAGRAPH.CENTER)
P("교육용 다이본더 v2", bold=True, size=30, color=NAVY, align=WD_ALIGN_PARAGRAPH.CENTER, after=2)
P("수동 프로토타입에서 폐루프 제어·비전 정렬·인터락을 갖춘 교육 장비로", size=14, color=NAVY, align=WD_ALIGN_PARAGRAPH.CENTER)
P("기술 보고서 (System Design · Architecture · Troubleshooting)", size=12, color=GRAY, align=WD_ALIGN_PARAGRAPH.CENTER)
doc.add_paragraph()
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.add_run().add_picture(str(FIG / "system_architecture.png"), width=Cm(14))
for _ in range(3):
    doc.add_paragraph()
P("UNIST  ·  20251016  구진모", bold=True, size=13, align=WD_ALIGN_PARAGRAPH.CENTER)
P("제출일 2026. 12. 09", size=11, color=GRAY, align=WD_ALIGN_PARAGRAPH.CENTER)
P("산출물: 기술 보고서 · GitHub 저장소(edu-die-bonder-v2) · 시뮬레이션 시연 영상(음성 설명)", size=9.5, color=GRAY, align=WD_ALIGN_PARAGRAPH.CENTER)
page_break()

# =============================== 요약 ===============================
H("요약 (Executive Summary)")
P("중간고사에서는 MISUMI 실물 3D CAD 부품으로 **교육용 수동 다이본더(v1)**를 설계했습니다. 400×400×500 mm 프레임 위에 수동 XYθ 스테이지, 수동 Z축(LV-143), "
  "100 W 가열 블록, 로드셀, 진공 홀더, 카메라, 디스펜서를 배치했습니다. 중간 검토에서 확인한 한계는 네 가지입니다. "
  "① 400 °C 도달에 약 44분이 걸리고 열손실이 크면 도달하지 못함, ② 수동 Z축이라 50 N 하중을 정밀하게 유지하기 어려움, "
  "③ 25 mm 렌즈로는 ±1 µm 정렬을 보장하기 어려움, ④ 제어 루프 결선과 에러 처리가 구현되지 않음.")
P("기말 과제에서는 이 한계를 **장비 고도화(Improvement)**의 출발점으로 삼았습니다. 가열 구조, Z 구동과 하중 제어, 광학계, 제어 펌웨어를 다시 설계했고, "
  "각 개선의 효과는 **물리 모델 기반 시뮬레이션과 펌웨어 SIL(Software-in-the-Loop) 시험**으로 정량 검증했습니다. "
  "실제 펌웨어 제어 코어(C++)를 가상 장비에 연결한 **디지털 트윈**으로 본딩 전 과정과 고장 주입을 시연했고, 이를 음성 설명 영상으로 정리했습니다.")
T(["KPI (과제 목표)", "v1 (중간)", "v2 (기말)", "판정"], [
    ["광학 정합 반복정밀도 ±1 µm", f"±1 µm 달성률 {VI['v1']['align_within_1um_pct']:.0f} % (최대 {VI['v1']['align_final_max_um']:.2f} µm)", f"**100 %** (최대 {VI['v2']['align_final_max_um']:.2f} µm, 3σ {max(VI['v2']['align_3sigma_xy_um']):.2f} µm)", "충족"],
    ["펄스 히터 최고 온도 400 °C", f"약 {TH['v1_base_t400_s']/60:.0f}분 / 고손실 시 {TH['v1_high_Tmax']:.0f} °C에서 포화", f"툴 20 °C/s 램프, 400 °C 유지오차 **{TH['tool_track_err_dwell_C']:.1f} °C**", "충족"],
    ["본딩 하중 제어 50 N", f"RMS 오차 {FO['v1_rms_err_30runs_mean_N']:.2f} N, 피크 {FO['v1_peak_N']:.0f} N", f"RMS **{FO['v2_rms_err_30runs_mean_N']:.2f} N**, 피크 {FO['v2_peak_N']:.1f} N", "충족"],
    ["데스크톱 풋프린트 ≤600 mm", "400×400 mm", "550×400 mm (측면 제어함 포함)", "충족"],
    ["에러 핸들링", "없음", "인터락 10종, SIL 고장주입 **7/7 PASS**", "충족"],
], widths=[4.2, 4.6, 5.6, 1.6])
P("※ 위 수치는 시뮬레이션 결과입니다. 모델의 가정과 한계는 7장에 정리했으며, 실물 제작 후 실측 검증이 필요합니다.", size=9, color=GRAY)

# =============================== 1. 서론 ===============================
H("1. 서론")
H("1.1 과제 배경", 2)
P("반도체 패키징, 특히 HBM 적층과 플립칩 공정의 핵심은 **온도·압력·시간·정렬**이라는 네 변수를 정밀하게 제어하는 장비 기술입니다. "
  "그런데 양산용 TC 본더는 수십억 원대의 차폐형 설비라 내부 접합 거동을 관찰하거나 공정 변수를 바꿔 가며 실습하기 어렵습니다. "
  "본 과제의 목표는 학생이 이 변수들을 직접 바꾸고 결과를 데이터로 확인할 수 있는 **데스크톱 교육용 다이본더**를 만드는 것입니다.")
H("1.2 중간 과제(v1) 회고", 2)
F("v1_cad_assembly.png", "중간 과제 v1 3D CAD 어셈블리 (MISUMI 실물 STEP 기반, Fusion 360)", 9)
P("v1의 성과는 AI로 초기 배치를 구상한 뒤 **실제 구매 가능한 부품의 STEP 모델로 조립**하여 제작 가능성을 확보한 점입니다. "
  "50 N 하중을 고려해 XY 스테이지를 XYCRSC80-A(39.2 N)에서 E-XYPBG90(117.6 N)으로 재선정한 것도 설계 검토의 결과였습니다. "
  "반면 중간발표 스스로 '고열손실 가정에서는 400 °C에 도달하지 못함', '수동 Z라 모터 사용 안 함', '루프를 연결하는 전선 등 미구현', "
  "'실제 3D Thermal Stress 미수행'을 한계로 적었습니다. 이 항목들이 기말 고도화의 출발점입니다.")
H("1.3 기말 과제 목표 (3대 코어)", 2)
T(["코어", "내용", "본 과제의 산출물"], [
    ["장비 고도화", "제어 안정성, UI/UX, 정밀 제어, 에러 핸들링", "가열·Z·광학 재설계, 펌웨어(상태머신·PID·인터락), 3D 조작 시뮬레이터(디지털 트윈 HMI)"],
    ["기술 보고서", "설계 철학, 아키텍처, 트러블슈팅과 개선 성과", "본 문서 + GitHub README / TROUBLESHOOTING.md"],
    ["최종 시연", "장비의 장단점 구동 시연, 핵심 성과", "음성 설명 시뮬레이션 영상 + 3D 조작 시뮬레이터 라이브 시연(8장)"],
], widths=[3, 6, 7])

# =============================== 2. 설계 철학 ===============================
H("2. 시스템 설계 철학")
P("v2는 아래 다섯 가지 원칙으로 설계했습니다. 각 원칙은 구체적인 설계 결정으로 이어집니다.")
T(["원칙", "의미", "반영된 설계 결정"], [
    ["① 보이는 공정 (Visible Process)", "학생이 공정 변수와 결과를 눈과 데이터로 확인", "개방형 프레임 + 아크릴 커버, 온도·하중 실시간 그래프, 상태머신 단계 표시, 레시피(온도·하중·시간·도포량) 입력"],
    ["② 안전이 기능보다 우선 (Fail-safe)", "학생이 실수해도 사람과 장비가 다치지 않음", "인터락 10종 + FAULT 래치, E-stop·서모스탯 하드웨어 2중 차단, 레시피 입력 범위 제한, 400 °C 부위 단열"],
    ["③ 데이터로 검증 (Evidence-based)", "모든 개선을 수치로 전후 비교", "열·하중·비전 해석 스크립트, 30회 몬테카를로, SIL 자동 시험(PASS/FAIL)"],
    ["④ 하드웨어 독립 코어 (Portable Core)", "제어 로직을 PC에서 먼저 시험한 뒤 장비에 올림", "C++ bonder_core를 ESP32 I/O와 분리 → 호스트 g++로 SIL, 같은 코드를 펌웨어에 사용"],
    ["⑤ 실물 기반 실현 가능성 (Buildable)", "구매·가공 가능한 부품과 치수", "v1 MISUMI 부품 유지, 신규 부품은 사양 명시(BOM), 모터 토크·스테이지 하중 안전율 계산"],
], widths=[3.8, 4.4, 7.8])
P("특히 ④는 v1에서 '제어 루프 미구현'이 생긴 근본 원인에 대한 대응입니다. 하드웨어가 완성되기 전에는 제어 코드를 시험할 수 없는 구조였기 때문에, "
  "v2에서는 **제어 코어를 먼저 가상 장비로 검증하고 하드웨어는 얇은 I/O 계층만 담당**하도록 분리했습니다. 스마트 팩토리의 디지털 트윈 개발 방식을 교육 장비 규모에 적용한 것입니다.")

# =============================== 3. 아키텍처 ===============================
H("3. 전체 아키텍처")
F("system_architecture.png", "v2 시스템 아키텍처: 센싱 → ESP32-S3 제어기(10 ms) → 액추에이터, PC 호스트(비전·HMI)", 15.5)
H("3.1 기구부 (Mechanical)", 2)
P("v1의 4040 프레임(400×400×500 mm), 수동 XY(E-XYPBG90)와 θ(RTRS80-R) 스테이지, 진공 홀더(VPMB10WN-4J), 로드셀(UMM1)은 그대로 사용합니다. 변경한 부분은 다음과 같습니다.")
B("**하부 가열 스택**: XY → θ → 공랭 냉각판(Al 70×70×6) → ZrO₂ 스탠드오프 4점(φ4×10) → 3점 V홈 키네마틱 마운트 → SUS304 가열 블록 40×40×10(150 W×2) → 기판.")
B("**상부 본딩 헤드**: 볼스크루 Z 모듈 → 컴플라이언스 스프링(10 N/mm) → 로드셀 → MACOR 단열 홀더 → 펄스 가열 툴(SUS304 10×10×15, 150 W) → 진공 콜렛. 공랭 노즐로 급냉합니다.")
B("**하중 경로 안전율**: XY 스테이지 부하 = 본딩 50 N + 스택 자중 약 8 N = 58 N, 허용 117.6 N 대비 안전율 2.0. 툴 압축응력(10×10 mm 단면) 0.5 MPa로 무시할 수준입니다.")
B("**Z 모터 토크**: T = F·l/(2πη) = 60 N × 1 mm / (2π × 0.9) = 10.6 mN·m. NEMA17 고속 토크(약 0.25 N·m) 대비 안전율이 20 이상입니다. 분해능은 1 mm / (200 × 16) = 0.3125 µm/step입니다.")
H("3.2 전장 및 센싱 (Electrical)", 2)
T(["신호", "센서 / 변환", "샘플링", "선정 이유"], [
    ["하부/상부 온도", "K형 열전대 → AD8495 → ADS1115", "860 SPS", "디지털 TC 변환기(약 100 ms)는 10 ms 루프에 부족"],
    ["본딩 하중", "UMM1 → NAU7802 24 bit", "320 SPS", "10 ms당 3샘플 이상, 저잡음"],
    ["스테이지 본체 온도", "NTC 10 kΩ → ADS1115", "-", "STAGE_HOT 인터락"],
    ["진공", "아날로그 압력센서 0.5~4.5 V", "-", "픽업 확인, 다이 낙하 감지"],
    ["안전 입력", "E-stop(NC), 도어 스위치(NC), 450 °C 바이메탈", "-", "NC 접점: 단선도 '정지'로 판정(fail-safe)"],
    ["출력", "SSR 2채널, TMC2209 STEP/DIR, 솔레노이드 3채널", "-", "SSR 1 s 창 시분할, 스텝 20 kHz 타이머"],
], widths=[3, 5.2, 2, 5.8])
H("3.3 제어 소프트웨어 (Firmware)", 2)
P("제어 코어(`firmware/core/bonder_core.*`)는 10 ms 고정 주기로 **① 인터락 검사 → ② 온도 PID 2개 → ③ 시퀀스 상태머신 → ④ 하중 PI**를 실행합니다. 상태 전이는 표와 같습니다.")
T(["상태", "동작", "다음 상태 조건 / 타임아웃"], [
    ["PREHEAT", "기판·툴 150 °C 예열 (피드포워드+PID)", "두 온도 ±2 °C / 240 s 초과 시 HEAT_TIMEOUT"],
    ["DISPENSE", "디스펜서 밸브 0.8 s 개방 (도포량 = 시간)", "0.5 s 안정화 후"],
    ["ALIGN", "PC 비전 루프 측정 → 보정 반복", "Δ < 1 µm, |Δθ| < 0.01° 시 ALIGN_OK 수신"],
    ["PICKUP", "진공 ON", "진공 ≥ 40 kPa / 3 s 초과 시 VACUUM_LOST"],
    ["APPROACH", "Z 0.2 mm/s 하강, 접촉 탐색", "하중 > 0.5 N / 15 s 초과 시 CONTACT_TIMEOUT"],
    ["PRESS", "1 s 램프로 50 N (속도 피드포워드 + PI)", "램프 + 0.3 s"],
    ["DWELL", "50 N 유지 + 툴 150→400 °C (20 °C/s) 펄스 가열", "16 s (램프 12.5 s + 유지 3.5 s)"],
    ["RELEASE", "1 s 램프로 하중 해제, 툴 설정 150 °C", "하중 < 0.2 N"],
    ["COOL", "공랭 ON, Z 2 mm 후퇴", "툴 ≤ 150 °C"],
    ["FAULT", "히터 0 W, 진공/디스펜서 OFF, 하중 있으면 Z 후퇴, 부저", "원인 해소 + RESET 명령"],
], widths=[2.4, 7.2, 6.4])
T(["인터락", "조건", "래치/자동해제"], [
    ["E-STOP", "NC 접점 개방 (하드웨어 경로가 SSR/모터 전원 직접 차단)", "원인 해소 후 RESET"],
    ["DOOR_OPEN", "공정 중 커버 열림", "〃"],
    ["TC_OPEN", "열전대 −20 °C 미만, 600 °C 초과, NaN", "〃"],
    ["OVER_TEMP", "430 °C 초과 (서모스탯 450 °C 별도)", "래치"],
    ["OVERLOAD", "하중 60 N 초과", "래치"],
    ["VACUUM_LOST", "픽업 후 접근 중 진공 < 40 kPa", "래치"],
    ["HEAT_TIMEOUT", "예열 240 s 초과 (히터·SSR 고장 추정)", "래치"],
    ["CONTACT_TIMEOUT", "15 s 내 접촉 미검출 (다이 누락·Z 이상)", "래치"],
    ["WATCHDOG", "호스트 하트비트 1 s 이상 끊김", "래치"],
    ["STAGE_HOT", "정밀 스테이지 본체 45 °C 초과", "원인 해소 후 RESET"],
], widths=[3.2, 9, 3.8])
H("3.4 비전 및 HMI (Host)", 2)
P("PC 호스트는 카메라 영상에서 다이·기판 피듀셜을 검출해 Δx, Δy, Δθ를 계산하고, 보정량을 표시하거나 전동화된 축에 지령을 보냅니다. "
  "정렬이 완료되면 제어기에 `ALIGN_OK`를 보냅니다. 또 레시피를 설정하고(`SET force=50 dwell=16 tool=400 …`), "
  "20 Hz 텔레메트리(상태, FAULT 비트, 온도 3점, 하중, 진공)를 그래프와 로그로 남깁니다. 학생은 레시피를 바꿔 가며 DoE 실습을 하고 결과 데이터를 CSV로 받습니다.")

# =============================== 4. 해석 ===============================
H("4. 공학 해석 및 검증")
H("4.1 열 해석", 2)
P("가열 블록, 냉각판, 정밀 스테이지를 열용량 절점으로 보고 대류(h), 복사(εσT⁴), 전도(G)로 연결한 **집중용량 다절점 모델**을 RK2로 적분했습니다. "
  "v1은 중간발표의 '기준 열손실 약 44분' 결과에 맞도록 손실 계수를 보정했습니다(h 12 W/m²K, ε 0.3, 단열판 k 0.2 W/mK → 42.8분).")
F("thermal_heatup.png", "하부 가열 스테이지 승온(좌)과 하부 정밀 스테이지 온도(우): v1 vs v2", 16)
F("thermal_pid_pulse.png", "온도 PID 와인드업 개선(좌)과 상부 툴 펄스 가열 프로파일(우)", 16)
F("thermal_fdm_section.png", "2D 유한차분 정상상태 단면 해석: 히터 배치에 따른 상면 온도 균일도", 14)
T(["항목", "v1", "v2"], [
    ["400 °C 도달", f"{TH['v1_base_t400_s']/60:.1f}분 (기준) / 미도달 (고손실, {TH['v1_high_Tmax']:.0f} °C 포화)", f"**{TH['v2_t400_s']:.0f} s** (최대 출력)"],
    ["PID 오버슈트 / ±2 °C 정착", f"{TH['v2_pid_noaw_overshoot_C']:.0f} °C / {TH['v2_pid_noaw_settle_2C_s']:.0f} s (와인드업)", f"**{TH['v2_pid_aw_overshoot_C']:.1f} °C / {TH['v2_pid_aw_settle_2C_s']:.0f} s**"],
    ["400 °C 유지 전력", "약 90 W (여유 10 W)", f"{TH['v2_pid_aw_P_ss_W']:.0f} W (여유 10배)"],
    ["정밀 스테이지 온도", f"{TH['v1_stage_T_after90min']:.0f} °C (90분)", f"**{TH['v2_stage_T_after30min']:.1f} °C** (30분)"],
    ["다이영역 상면 ΔT (10 mm)", f"{TH['v1_top_dT_die_C']:.1f} °C", f"**{TH['v2_top_dT_die_C']:.1f} °C**"],
    ["자유 열팽창 (ΔT 375 K)", f"{TH['v1_free_expansion_mm']:.2f} mm, 편측고정 중심이동 {TH['v1_center_drift_um_one_side_clamp']:.0f} µm", f"{TH['v2_free_expansion_mm']:.2f} mm, 대칭고정 중심이동 ≈ 0"],
    ["툴 Z 방향 팽창", "-", f"{TH['tool_z_growth_um']:.0f} µm → 하중 외란 (4.2절)"],
], widths=[4.5, 6, 5.5])
H("4.2 하중 제어 해석", 2)
P("Z축을 '속도 지령 → 1차 지연(5 ms) → 0.3125 µm 양자화' 스테퍼로 모델링했고, 하중은 F = k_eff·(침투량 + 툴 열팽창 + 환경 진동)으로 계산했습니다. "
  "환경 진동은 12 Hz와 3.3 Hz, 진폭 약 10 µm로 가정했습니다. v1은 작업자 모델(0.25 s 반응 주기, 5 Hz 표시기, 조작 산포 30 %, 2 µm 눈금)로 모사했습니다. 각 경우를 30회 반복했습니다.")
F("force_control.png", "본딩 하중 응답(좌)과 30회 반복 RMS 오차(우)", 16)
P(f"핵심은 **강성 설계**입니다. 강성 직결(200 N/mm)에서는 2 µm 조작이 0.4 N, 10 µm 진동이 2 N, 툴 열팽창 97 µm가 19 N의 하중 변화로 증폭됩니다. "
  f"10 N/mm 스프링을 직렬로 넣으면 같은 변위가 20분의 1의 하중으로 바뀌고 힘 분해능은 {FO['force_resolution_v2_mN_per_step']:.1f} mN/step이 됩니다. "
  f"그 위에 10 ms PI 제어가 열팽창 외란을 실시간으로 보상해 dwell 중 최대 편차가 {FO['v2_dwell']['max_abs_err_N']:.2f} N에 그쳤습니다.")
H("4.3 비전 정렬 해석", 2)
P("십자 피듀셜을 광학 PSF(가우시안 블러), 조명 불균일 ±7.5 %, 센서 잡음을 넣어 합성 영상으로 만들고, 실제 알고리즘으로 처리했습니다. "
  "실환경의 렌즈 왜곡 잔차와 마크 가장자리 거칠기를 반영하기 위해 검출 좌표에 σ 0.07 px의 비반복 오차를 더했습니다(보수적 가정). "
  "캘리브레이션에는 카메라 회전 0.7°와 배율 오차 1.2 %를 넣고, 9점 그리드 이동으로 아핀 행렬을 최소자승 추정했습니다.")
F("vision_detection.png", "NCC 피듀셜 검출 결과: v1(25 mm 렌즈) vs v2(2× 텔레센트릭)", 15)
F("vision_repeatability.png", "측정 반복성(좌), 30회 폐루프 정렬 최종 오차(중), 보정 반복 수렴(우)", 16)
T(["항목", "v1 (25 mm)", "v2 (2× 텔레센트릭)"], [
    ["물체면 분해능", f"{VI['v1']['um_per_px']:.2f} µm/px", f"{VI['v2']['um_per_px']:.3f} µm/px"],
    ["캘리브레이션 잔차 RMS", f"{VI['v1']['cal_rms_um']:.2f} µm", f"{VI['v2']['cal_rms_um']:.2f} µm"],
    ["측정 반복성 3σ (x, y)", f"{VI['v1']['meas_3sigma_um'][0]:.2f}, {VI['v1']['meas_3sigma_um'][1]:.2f} µm", f"**{VI['v2']['meas_3sigma_um'][0]:.2f}, {VI['v2']['meas_3sigma_um'][1]:.2f} µm**"],
    ["정렬 후 최종오차 평균 / 최대", f"{VI['v1']['align_final_mean_um']:.2f} / {VI['v1']['align_final_max_um']:.2f} µm", f"**{VI['v2']['align_final_mean_um']:.2f} / {VI['v2']['align_final_max_um']:.2f} µm**"],
    ["±1 µm 달성률 (30회)", f"{VI['v1']['align_within_1um_pct']:.0f} %", f"**{VI['v2']['align_within_1um_pct']:.0f} %**"],
    ["평균 보정 횟수", f"{VI['v1']['mean_iterations']:.1f}", f"{VI['v2']['mean_iterations']:.1f}"],
], widths=[5, 5.5, 5.5])
H("4.4 펌웨어 SIL 및 디지털 트윈", 2)
P("펌웨어 제어 코어를 수정 없이 호스트에서 컴파일하고, 4.1~4.2절과 같은 파라미터의 플랜트 모델(열 4절점, Z/스프링/로드셀, 진공)에 연결했습니다. "
  "정상 시퀀스 1개와 고장 주입 6개 시나리오를 자동으로 판정합니다(`tools/run_all.sh`).")
F("digital_twin_dwell.png", "디지털 트윈: DWELL 단계, 50 N 유지 중 툴이 400 °C에 도달", 15.5)
F("fault_overload.png", "고장 주입: 본딩 중 +15 N 간섭 → 60 N 초과 시 OVERLOAD 래치, 히터 OFF, Z 후퇴", 15.5)
T(["시나리오", "주입", "기대 동작", "결과"], [
    ["normal", "-", "PREHEAT→DONE, 하중 49.8~50.2 N, 툴 최고 400.8 °C (97.6 s)", "PASS"],
    ["tc_open", "DWELL 중 툴 TC 단선(1372 °C)", "TC_OPEN, 히터 0 W", "PASS"],
    ["overload", "DWELL 중 +15 N", "OVERLOAD, Z 후퇴", "PASS"],
    ["vacuum_lost", "APPROACH 중 다이 낙하", "VACUUM_LOST", "PASS"],
    ["estop", "PRESS 중 비상정지", "ESTOP, 모터·히터 차단", "PASS"],
    ["door", "ALIGN 중 커버 열림", "DOOR_OPEN", "PASS"],
    ["heater_fail", "SSR 고장", "240 s 후 HEAT_TIMEOUT", "PASS"],
], widths=[2.6, 4.4, 7.4, 1.6])

_b, _k, _c = FE["block"], FE["block_mech"]["kinematic"], FE["block_mech"]["clamp"]
_fr, _fs = FE["frame_rigid"], FE["frame_semi"]
H("4.5 3D 유한요소 해석 (FEA)", 2)
P("중간 과제의 한계로 남았던 '3D Thermal Stress 미수행'을 해결하기 위해, 가열 블록과 프레임을 3D 유한요소로 해석했습니다(`sim/fea3d.py`). "
  "형상은 MISUMI 카탈로그 치수와 v2 설계 치수를 그대로 썼습니다. 중간 과제의 STEP 어셈블리는 Fusion 360 안에 있으므로, 같은 조건을 Fusion 360 Simulation에서 실물 STEP으로 다시 풀어 교차 검증할 수 있습니다.")
P(f"**① 가열 블록 열-구조 연성**: SUS304 40×40×10 mm 블록을 8절점 육면체 요소 {_b['mesh_elements']:,}개로 나누고, φ6 히터 2개를 체적 발열로, 대류·복사(선형화)와 3점 접촉부 전도를 경계조건으로 넣어 정상상태 온도를 구한 뒤 "
  f"그 온도로 열팽창 변위와 응력을 계산했습니다(E 170 GPa, α 17.3×10⁻⁶/K). 지지 조건은 v2의 3점 V홈 키네마틱 마운트와 v1 방식의 한쪽 가장자리 클램프를 비교했습니다.")
F("fea_block.png", "3D FEA 가열 블록: 온도·열변형(좌), 상면 온도(중), 지지 방식별 중심 이동·평면도·응력(우)", 16.5)
T(["항목", "한쪽 클램프 (v1 방식)", "3점 V홈 키네마틱 (v2)", "비고"], [
    ["400 °C 유지 전력", f"{_b['P_hold_W']:.1f} W", f"{_b['P_hold_W']:.1f} W", "집중용량 모델 29 W와 10 % 이내"],
    ["다이 영역 / 상면 전체 ΔT", f"{_b['dT_die_C']:.2f} / {_b['dT_top_C']:.1f} °C", f"{_b['dT_die_C']:.2f} / {_b['dT_top_C']:.1f} °C", "2D FDM 1.0 / 10.0 °C"],
    ["블록 중심 XY 이동", f"{_c['center_drift_xy_um']:.0f} µm", f"{_k['center_drift_xy_um']:.1f} µm", "±1 µm 정렬 목표 대비"],
    ["상면 높이 상승", f"{_c['center_dz_um']:.0f} µm", f"{_k['center_dz_um']:.0f} µm", "접촉 검출(0.5 N)로 흡수"],
    ["다이 영역 평면도", f"{_c['flat_die_um']:.2f} µm", f"{_k['flat_die_um']:.2f} µm", "기울기 제거 후 P-V"],
    ["von Mises 응력 (99 %)", f"{_c['vm_p99_MPa']:.0f} MPa", f"{_k['vm_p99_MPa']:.0f} MPa", f"항복 125 MPa(400 °C), 안전율 {_k['safety_vs_yield']:.1f}"],
], widths=[4.2, 3.9, 3.9, 4.0], size=9)
P(f"열응력은 두 경우 모두 항복의 1/7 수준이라 문제가 되지 않습니다. 결정적인 차이는 위치입니다. 한쪽을 클램프하면 블록이 반대쪽으로만 늘어나 중심이 {_c['center_drift_xy_um']:.0f} µm 이동하고(1D 추정 130 µm와 일치), "
  f"3점 V홈 마운트는 세 홈의 연장선이 만나는 중심을 고정하므로 {_k['center_drift_xy_um']:.1f} µm에 그칩니다(남은 값은 3점 접촉부 냉각에 의한 비대칭 온도). 3D FEA로 TS-04의 키네마틱 마운트 설계를 확인했습니다.")
P(f"**② 4040 프레임 3D 보 해석**: 기둥·3단 링·상부 Z축 지지보로 이루어진 400×400×500 mm 프레임을 12자유도 3D 보 요소로 모델링하고, Z 헤드 질량 1.6 kg을 상부 지지보 중앙에 두었습니다. "
  f"단면 성질은 4040 프로파일 카탈로그 근사값(A 5.6 cm², I 9.9 cm⁴)을 썼고, 브래킷 결합을 강체로 본 경우와 결합부 굽힘강성을 5 %로 낮춘 경우(반강결합)를 함께 계산했습니다.")
F("fea_frame.png", "3D FEA 프레임: 50 N 본딩 반력 변형(좌), 1차 진동 모드(중), 고유진동수와 환경 진동 비교(우)", 16.5)
P(f"1차 고유진동수는 {_fs['freq_Hz'][0]:.0f}~{_fr['freq_Hz'][0]:.0f} Hz로, 하중 해석에서 가정한 바닥·팬 진동 12 Hz보다 {_fs['freq_Hz'][0]/12:.1f}배 이상 높아 공진하지 않습니다. "
  f"50 N 본딩 반력에 상부 지지보는 {_fr['dz_um_50N']:.1f}~{_fs['dz_um_50N']:.1f} µm 올라가며(프레임 강성 {_fs['k_frame_N_per_mm']/1000:.1f}~{_fr['k_frame_N_per_mm']/1000:.1f} N/µm), "
  f"이 강성을 하중 경로에 직렬로 넣어도 유효 강성은 {FE['k_eff_v2_old_N_per_mm']:.2f} → {FE['k_eff_v2_with_frame_N_per_mm']:.2f} N/mm로 0.2 %만 바뀝니다. 즉 프레임은 하중 제어 성능에 영향을 주지 않습니다.")

# =============================== 5. 트러블슈팅 ===============================
H("5. 트러블슈팅 과정과 개선 성과")
P("개발 과정에서 부딪힌 문제를 **현상 → 원인 → 해결 → 정량 효과**로 정리했습니다. 같은 내용을 GitHub Issues(TS-01~TS-09)와 `docs/TROUBLESHOOTING.md`로 관리합니다. "
  "그중 TS-03, TS-05, TS-07은 v2를 개발하는 도중 시뮬레이션에서 처음 발견해 고친 문제로, 실물 제작 전에 결함을 걸러낸 사례입니다.")
T(["#", "문제 (현상)", "근본 원인", "해결", "정량 효과"], [
    ["TS-01", "400 °C 미도달", "큰 열용량(287 J/K) + 손실 ≈ 공급", "블록 축소, 300 W, 점지지", "43분 → 82 s"],
    ["TS-02", "정밀 스테이지 과열", "단열판 면접촉 전도", "ZrO₂ 4점 + 공랭 냉각판, NTC 감시", "71 → 27 °C"],
    ["TS-03", "PID 오버슈트 198 °C", "포화 중 적분 와인드업", "조건부 적분 + 램프 + 피드포워드", "198 → 1.8 °C"],
    ["TS-04", "정렬 위치 드리프트", "편측 고정 열팽창", "키네마틱 대칭 고정, 공정온도 정렬", "180 µm → ≈0"],
    ["TS-05", "하중 흔들림·피크", "강성 직결로 변위가 증폭", "10 N/mm 스프링 + 10 ms PI", "RMS 2.14 → 0.09 N"],
    ["TS-06", "±1 µm 보장 불가", "10.5 µm/px 분해능", "2× 텔레센트릭 + 서브픽셀 NCC", "77 → 100 %"],
    ["TS-07", "0.5 px 계통 오차", "영상원점 규약 불일치", "아핀 절편(티칭원점) 기준", "5.2 → 0.2 µm"],
    ["TS-08", "샘플링 < 루프", "느린 TC/로드셀 ADC", "AD8495+ADS1115, NAU7802", "10 ms 루프 성립"],
    ["TS-09", "에러 처리 부재", "인터락 미설계", "인터락 10종 + 래치 + HW 2중차단", "SIL 7/7 PASS"],
], widths=[1.3, 3, 3.6, 4.6, 3.5], size=8.5)

ts = (ROOT / "docs/TROUBLESHOOTING.md").read_text().split("\n## ")[1:]
for block in ts:
    lines = block.strip().split("\n")
    H(lines[0], 3)
    in_table = False
    for ln in lines[1:]:
        s = ln.rstrip()
        if not s or s == "---":
            continue
        if s.startswith("|"):
            in_table = True
            continue  # SIL 표는 4.4절에 수록
        s2 = s.replace("`", "")
        if s.startswith("- "):
            B(s2[2:])
        elif s.lstrip().startswith(("1.", "2.", "3.", "4.")) or s.startswith("  - "):
            B(s2.strip().lstrip("-").strip(), 1)
        else:
            P(s2)

# =============================== 6. KPI ===============================
H("6. 정량 KPI 검증 종합")
T(["KPI", "목표", "v2 결과 (시뮬레이션)", "검증 방법", "판정"], [
    ["광학 정합 반복정밀도", "±1 µm", f"30회 모두 ≤ {VI['v2']['align_final_max_um']:.2f} µm, 측정 3σ {VI['v2']['meas_3sigma_um'][0]:.2f} µm", "합성영상 + 실제 NCC/아핀 알고리즘, 몬테카를로", "충족"],
    ["펄스 히터 최고 온도", "400 °C", f"툴 400 °C 유지오차 {TH['tool_track_err_dwell_C']:.1f} °C, 20 °C/s, 급냉 {TH['tool_cool_400_to_150_s']:.0f} s", "집중용량 열모델 + PID, SIL", "충족"],
    ["본딩 하중 제어", "50 N", f"RMS {FO['v2_rms_err_30runs_mean_N']:.2f} N, 최대편차 {FO['v2_dwell']['max_abs_err_N']:.2f} N (±1 N 이내 100 %)", "스테퍼/스프링/로드셀 모델 30회, SIL", "충족"],
    ["데스크톱 풋프린트", "≤ 600 mm", "550 × 400 × 500 mm", "CAD 실측(프레임) + 제어함", "충족"],
], widths=[3.2, 1.8, 5.2, 4.4, 1.4], size=9)

# =============================== 7. 한계 ===============================
H("7. 한계 및 향후 과제")
P("본 보고서의 성능 수치는 실측이 아닌 **모델 기반 예측**입니다. 신뢰도를 높이기 위해 v1은 중간발표 결과에 맞도록 보정했고, 실환경 오차(서브픽셀 한계, 진동, 센서 잡음)를 보수적으로 포함했습니다. 그래도 다음 한계가 남아 있습니다.")
B("**열·구조**: 3D FEA(4.5절)는 정상상태·선형 탄성 해석이며 접촉 열저항, 고온 크리프, 볼트 체결 유연성, 4040 단면 성질은 근사값입니다. 형상도 카탈로그 치수로 다시 만든 것이므로 → Fusion 360 Simulation에서 실물 STEP으로 재해석하고 열화상·변위 실측과 비교해야 합니다.")
B("**하중**: 볼스크루 마찰·백래시, 로드셀 크리프, 다이·접착제의 점탄성 거동을 단순화했습니다. → 교정 하중추로 로드셀을 교정하고 스텝 응답을 실측해 PI를 재튜닝해야 합니다.")
B("**비전**: 합성 영상은 실제 패드 패턴, 반사, 초점 심도를 완전히 재현하지 못합니다. XY 스테이지가 수동이면 최종 보정은 작업자가 하므로, 전동 마이크로미터 헤드 옵션을 함께 검토해야 합니다.")
B("**제작**: 신규 부품(볼스크루 모듈, 텔레센트릭 렌즈 등)은 사양만 정했고 모델명과 2D 가공 도면(공차 H7/g6, 평면도)은 아직 작성하지 않았습니다.")
P("향후 로드맵: ① 키네마틱 마운트·히터 블록 2D 가공도면(DFM) → ② 전장 결선과 펌웨어 하드웨어 이식(같은 코어 사용) → ③ 열·하중·정렬 실측과 시뮬레이션 비교, 모델 보정 → ④ 접착제 BLT/필렛 DoE 실습 매뉴얼 작성.")

# =============================== 8. 시연 ===============================
H("8. 최종 시연 계획 (Live Demo)")
T(["순서", "시간", "시연 내용", "강조할 성과"], [
    ["1", "1분", "v1 CAD와 한계(44분, 수동 Z, 25 mm 렌즈) 소개", "문제 정의"],
    ["2", "1분", "tools/run_all.sh 실행: 해석 3종 + SIL 7개 PASS를 실시간으로 표시", "자동 검증 파이프라인"],
    ["3", "2분", "디지털 트윈 영상: 예열 → 도포 → 정렬 → 픽업 → 50 N 가압 + 400 °C 펄스 가열 → 냉각", "하중 유지 0.09 N, 툴 오버슈트 0.8 °C"],
    ["4", "1분", "고장 주입(과부하): FAULT 래치, 히터 OFF, Z 후퇴", "에러 핸들링"],
    ["5", "1분", "3D 조작 시뮬레이터에서 레시피 변경(하중 30/50 N, 툴 350/400 °C) → 그래프 비교", "교육 장비로서의 활용성"],
    ["6", "1분", "장점과 단점 정리(시뮬레이션 기반 한계, 다음 단계)", "엔지니어링 정직성"],
], widths=[1.3, 1.4, 9, 4.3])

# =============================== 9. 형상관리 ===============================
H("9. 형상·버전 관리 (GitHub)")
P("모든 산출물은 GitHub 저장소 `edu-die-bonder-v2`에서 관리합니다. 커밋 단위로 해석·펌웨어·문서 변경 이력이 남고, 트러블슈팅은 Issues(TS-01~09)로 기록해 README에 요약했습니다. "
  "지금까지는 main에 순서대로 커밋했고, 이후 기능 개발은 기능별 브랜치(예: feature/3d-simulator)에서 진행해 SIL 통과 후 PR로 병합합니다.")
T(["경로", "내용"], [
    ["sim/thermal.py · force.py · vision.py", "공학 해석 (그림 docs/figures/, 수치 data/*.json)"],
    ["firmware/core/", "하드웨어 독립 제어 코어 (상태머신, PID, 인터락)"],
    ["firmware/edu_die_bonder/", "ESP32-S3 스케치: 핀맵, 센서 드라이버, 시리얼 프로토콜"],
    ["firmware/test/sim_host.cpp", "SIL 시험 (정상 + 고장 6종)"],
    ["web/", "3D 조작 시뮬레이터 (index.html 하나로 오프라인 실행)"],
    ["media/", "시연 영상 생성, 나레이션 원고·합성 스크립트, 결과 영상"],
    ["docs/", "TROUBLESHOOTING.md, BOM.md, issues/, report/"],
], widths=[6, 10])

H("부록 A. 주요 파라미터", 2)
T(["구분", "파라미터", "값"], [
    ["열", "SUS304 ρ, c, k", "7900 kg/m³, 500 J/kgK, 16.2 W/mK"],
    ["열", "대류 h / 복사 ε / 하면 ε", "10 W/m²K / 0.3 / 0.1"],
    ["열", "ZrO₂ k, 스탠드오프", "2.5 W/mK, φ4×10 mm ×4"],
    ["온도 PID", "하부 kp, ki, kd", "12 W/K, 0.05 W/(K·s), 20 W·s/K + 피드포워드"],
    ["온도 PID", "툴 kp, ki, kd", "6, 0.5, 0.3 + 열용량 피드포워드(5.9 J/K)"],
    ["하중", "k_spring / k_structure / k_eff", "10 / 200 / 9.52 N/mm"],
    ["하중 PI", "kp, ki, 속도 제한", "0.8 mm/s/N, 2.0 mm/s/(N·s), ±8 mm/s"],
    ["비전", "카메라 / 픽셀", "2448×2048, 3.45 µm"],
    ["비전", "서브픽셀 오차 가정", "σ = 0.07 px"],
    ["제어", "주기 / 텔레메트리", "10 ms / 20 Hz"],
], widths=[2.5, 6, 7.5])

# 머리글/바닥글
for s in doc.sections:
    hp = s.header.paragraphs[0]
    hp.text = ""
    set_font(hp.add_run("교육용 다이본더 v2 — 기말 기술 보고서  |  20251016 구진모"), 8, False, GRAY)
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    fp = s.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = fp.add_run()
    for tag, txt in [("begin", None), (None, "PAGE"), ("end", None)]:
        if tag:
            e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), tag); r._r.append(e)
        else:
            e = OxmlElement("w:instrText"); e.set(qn("xml:space"), "preserve"); e.text = txt; r._r.append(e)

out = OUTDIR / "교육용다이본더_v2_기말보고서_20251016_구진모.docx"
doc.save(out)
print("saved", out)
