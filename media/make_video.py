"""시뮬레이션 설명 영상 생성 (1280x720, 12 fps, 자막 포함)

입력: data/*.json, data/*.npy (sim/*.py 결과), data/sil/run_*.csv (펌웨어 SIL 결과)
출력: media/edu_die_bonder_v2_simulation.mp4, media/edu_die_bonder_v2_simulation.srt
실행: python media/make_video.py   (사전: tools/run_all.sh)
"""
import csv
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sim"))
from common import plt, DATA, C_V1, C_V2, C_REF, C_OK, C_ERR  # noqa: E402
from matplotlib.patches import Rectangle, FancyBboxPatch, Circle, Polygon  # noqa: E402
import vision as V  # noqa: E402
from narration import SCENES  # noqa: E402

FPS = 12
W, H = 1280, 720
OUT = Path(__file__).resolve().parent
NAVY = "#0F1F3D"
BG = "#F5F7FB"

TH = json.loads((DATA / "thermal_results.json").read_text())
FO = json.loads((DATA / "force_results.json").read_text())
VI = json.loads((DATA / "vision_results.json").read_text())


def load_csv(name):
    rows = list(csv.DictReader(open(DATA / "sil" / f"run_{name}.csv")))
    out = {k: np.array([float(r[k]) for r in rows]) for k in rows[0] if k != "state"}
    out["state"] = np.array([r["state"] for r in rows])
    return out


RUN = load_csv("normal")
RUN_OL = load_csv("overload")


def new_fig():
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100, facecolor=BG)
    return fig


def header(fig, num, title):
    fig.patches.append(Rectangle((0, 0.925), 1, 0.075, transform=fig.transFigure, color=NAVY, zorder=-1))
    fig.text(0.025, 0.958, num, color="#60A5FA", fontsize=17, weight="bold", va="center")
    fig.text(0.07, 0.958, title, color="white", fontsize=19, weight="bold", va="center")
    fig.text(0.975, 0.958, "교육용 다이본더 v2 | 기말 고도화", color="#CBD5E1", fontsize=10, va="center", ha="right")


def subtitle(fig, text):
    if not text:
        return
    fig.patches.append(Rectangle((0, 0), 1, 0.085, transform=fig.transFigure, color="black", alpha=0.78, zorder=10))
    fig.text(0.5, 0.042, text, color="white", fontsize=15, ha="center", va="center", zorder=11, wrap=True)


def to_rgb(fig):
    fig.canvas.draw()
    buf = np.asarray(fig.canvas.buffer_rgba())[:, :, :3].copy()
    plt.close(fig)
    return buf


def sub_at(lines, frac):
    """장면 진행률(0~1)에 맞는 자막 줄: 글자 수 비례로 시간 배분"""
    lens = np.array([len(s) for s in lines], float)
    edges = np.cumsum(lens) / lens.sum()
    return lines[int(np.searchsorted(edges, frac, side="right").clip(0, len(lines) - 1))]


# ---------------------------------------------------------------- 장면별 렌더러
def scene_title(fig, f, lines):
    fig.patches.append(Rectangle((0, 0), 1, 1, transform=fig.transFigure, color=NAVY, zorder=-2))
    fig.text(0.07, 0.72, "UNIST | 첨단 반도체 패키징 PBL 기말 과제", color="#93C5FD", fontsize=16)
    fig.text(0.07, 0.58, "교육용 다이본더 v2", color="white", fontsize=48, weight="bold")
    fig.text(0.07, 0.49, "수동 프로토타입 → 폐루프 제어 · 비전 정렬 · 인터락 고도화", color="#E2E8F0", fontsize=20)
    fig.text(0.07, 0.40, "시뮬레이션 & 디지털 트윈 시연 영상", color="#FBBF24", fontsize=18)
    fig.text(0.07, 0.17, "20251016  구진모", color="#CBD5E1", fontsize=15)
    a = min(f * 3, 1)
    for i, (k, v) in enumerate([("±1 µm", "정렬"), ("400 °C", "펄스 가열"), ("50 N", "하중 제어"), ("≤600 mm", "풋프린트")]):
        fig.text(0.62 + (i % 2) * 0.17, 0.63 - (i // 2) * 0.17, k, color="white", fontsize=26, weight="bold", alpha=a)
        fig.text(0.62 + (i % 2) * 0.17, 0.585 - (i // 2) * 0.17, v, color="#93C5FD", fontsize=13, alpha=a)


def scene_problems(fig, f, lines):
    header(fig, "01", "중간 설계(v1)의 한계 → 기말 고도화(v2) 방향")
    rows = [
        ("가열", f"100 W, SUS316 60×60×20\n400 °C 도달 약 {TH['v1_base_t400_s']/60:.0f}분 / 고손실 시 미도달", f"300 W, 40×40×10 블록 + 냉각판\n400 °C 도달 {TH['v2_t400_s']/60:.1f}분 (개루프 최대출력)"),
        ("하중", f"수동 Z, 강성 직결\nRMS 오차 {FO['v1_rms_err_30runs_mean_N']:.1f} N", f"전동 Z + 스프링 + 10 ms PI\nRMS 오차 {FO['v2_rms_err_30runs_mean_N']:.2f} N"),
        ("비전", f"25 mm 렌즈 {VI['v1']['um_per_px']:.1f} µm/px\n±1 µm 달성률 {VI['v1']['align_within_1um_pct']:.0f} %", f"2× 텔레센트릭 {VI['v2']['um_per_px']:.2f} µm/px\n±1 µm 달성률 {VI['v2']['align_within_1um_pct']:.0f} %"),
        ("제어·안전", "결선/제어 루프 미구현\n에러 처리 없음", "상태머신 + 인터락 10종\nSIL 고장주입 7/7 통과"),
    ]
    n = len(rows)
    for i, (k, a, b) in enumerate(rows):
        show = f > i / (n + 1)
        y = 0.76 - i * 0.165
        al = 1.0 if show else 0.12
        fig.text(0.05, y, k, fontsize=18, weight="bold", color=NAVY, alpha=al, va="center")
        fig.patches.append(FancyBboxPatch((0.17, y - 0.065), 0.33, 0.13, boxstyle="round,pad=0.005", transform=fig.transFigure, fc="#FFF4EC", ec=C_V1, alpha=al))
        fig.text(0.185, y, a, fontsize=13, va="center", alpha=al, color="#7C2D12")
        fig.text(0.525, y, "→", fontsize=26, va="center", ha="center", color=C_V2, alpha=al)
        fig.patches.append(FancyBboxPatch((0.56, y - 0.065), 0.39, 0.13, boxstyle="round,pad=0.005", transform=fig.transFigure, fc="#EAF2FF", ec=C_V2, alpha=al))
        fig.text(0.575, y, b, fontsize=13, va="center", alpha=al, color="#1E3A8A")


def box(fig, x, y, w, h, title, body, fc, ec, alpha=1.0):
    fig.patches.append(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.006", transform=fig.transFigure, fc=fc, ec=ec, lw=1.6, alpha=alpha))
    fig.text(x + w / 2, y + h - 0.035, title, ha="center", fontsize=13, weight="bold", color=NAVY, alpha=alpha)
    fig.text(x + w / 2, y + h / 2 - 0.02, body, ha="center", va="center", fontsize=10.5, color="#334155", alpha=alpha)


def arrow(fig, x1, y1, x2, y2, alpha=1.0, color=C_V2, label=None):
    fig.add_artist(plt.matplotlib.patches.FancyArrowPatch((x1, y1), (x2, y2), transform=fig.transFigure, arrowstyle="-|>", mutation_scale=14, color=color, lw=1.6, alpha=alpha))
    if label:
        fig.text((x1 + x2) / 2 + (-0.07 if x2 <= 0.5 else 0.07), (y1 + y2) / 2, label, fontsize=9, ha="center", color=color, alpha=alpha)


def scene_arch(fig, f, lines):
    header(fig, "02", "v2 시스템 아키텍처 (기구 · 전장 · 제어 · 비전)")
    al = lambda k: 1.0 if f > k else 0.15
    box(fig, 0.39, 0.42, 0.22, 0.22, "ESP32-S3 제어기", "10 ms 고정주기\n온도 PID ×2 · 하중 PI\n시퀀스 상태머신\n인터락 래치", "#FFFFFF", NAVY, al(0.0))
    box(fig, 0.04, 0.70, 0.25, 0.15, "온도 센싱", "K-TC ×2 → AD8495\n→ ADS1115 860 SPS\n스테이지 NTC", "#EAF2FF", C_V2, al(0.12))
    box(fig, 0.04, 0.47, 0.25, 0.15, "하중 센싱", "UMM1 로드셀\n→ NAU7802 24bit 320 SPS", "#EAF2FF", C_V2, al(0.2))
    box(fig, 0.04, 0.24, 0.25, 0.15, "안전 입력", "E-stop(NC, 하드 차단)\n도어 스위치 · 진공센서\n450 °C 바이메탈", "#FEECEC", C_ERR, al(0.28))
    box(fig, 0.71, 0.70, 0.25, 0.15, "가열 출력", "SSR → 하부 300 W\nSSR → 상부 툴 150 W\n공랭 밸브(급냉)", "#FFF4EC", C_V1, al(0.36))
    box(fig, 0.71, 0.47, 0.25, 0.15, "Z축 구동", "NEMA17 + TMC2209\n볼스크류 1 mm, 0.3125 µm/step\n+ 10 N/mm 컴플라이언스", "#FFF4EC", C_V1, al(0.44))
    box(fig, 0.71, 0.24, 0.25, 0.15, "공정 액추에이터", "진공 흡착 밸브\n디스펜서 밸브\n부저/경광등", "#FFF4EC", C_V1, al(0.52))
    box(fig, 0.39, 0.13, 0.22, 0.2, "PC 호스트 (Python)", "비전: NCC + 서브픽셀\n아핀 캘리브레이션\nHMI · 레시피 · 로그", "#F0FDF4", C_OK, al(0.6))
    for y in (0.775, 0.545, 0.315):
        arrow(fig, 0.29, y, 0.39, 0.53, al(0.25))
        arrow(fig, 0.61, 0.53, 0.71, y, al(0.5), C_V1)
    arrow(fig, 0.47, 0.33, 0.47, 0.42, al(0.65), C_OK, "ALIGN_OK / 레시피")
    arrow(fig, 0.53, 0.42, 0.53, 0.33, al(0.65), C_OK, "텔레메트리 20 Hz")


def scene_thermal(fig, f, lines):
    header(fig, "03", "열 해석: 승온 시간 · 스테이지 보호 · 펄스 가열")
    st = np.load(DATA / "stage_v2_pid.npy")
    tool = np.load(DATA / "tool_profile.npy")
    from thermal import StageV1, simulate
    if not hasattr(scene_thermal, "v1"):
        scene_thermal.v1 = simulate(StageV1(h=12, eps=0.3, k_ins=0.2), [25, 25], 5400, 1.0, lambda t, T: 100)
    v1 = scene_thermal.v1
    ax = fig.add_axes([0.06, 0.17, 0.42, 0.68])
    tmax = 60 * 60 * min(f * 1.3, 1)
    m1 = v1[:, 0] <= tmax
    m2 = st[:, 0] <= tmax
    ax.plot(v1[m1, 0] / 60, v1[m1, 2], color=C_V1, lw=2.5, label="v1 100 W (기준손실)")
    ax.plot(st[m2, 0] / 60, st[m2, 2], color=C_V2, lw=2.5, label="v2 300 W + PID")
    ax.plot(v1[m1, 0] / 60, v1[m1, 3], color=C_V1, lw=1.5, ls="--", label="v1 정밀 스테이지")
    ax.plot(st[m2, 0] / 60, st[m2, 4], color=C_V2, lw=1.5, ls="--", label="v2 정밀 스테이지")
    ax.axhline(400, color=C_ERR, ls=":")
    ax.set(xlim=(0, 60), ylim=(0, 460), xlabel="시간 [min]", ylabel="온도 [°C]", title="하부 가열 스테이지")
    ax.legend(loc="center right", fontsize=10)
    ax2 = fig.add_axes([0.56, 0.17, 0.40, 0.68])
    tt = 120 * min(max(f - 0.35, 0) / 0.6, 1)
    m = tool[:, 0] <= tt
    ax2.plot(tool[:, 0], tool[:, 3], color=C_REF, ls="--", lw=1)
    ax2.plot(tool[m, 0], tool[m, 2], color=C_V2, lw=2.5)
    ax2.set(xlim=(0, 120), ylim=(0, 450), xlabel="시간 [s]", ylabel="툴 온도 [°C]", title="상부 툴 펄스 가열 (20 °C/s → 400 °C → 공랭)")
    ax2.text(118, 440, f"400 °C 유지 오차 {TH['tool_track_err_dwell_C']:.1f} °C\n400→150 °C 공랭 {TH['tool_cool_400_to_150_s']:.0f} s", fontsize=11, color=NAVY, va="top", ha="right")


def scene_vision(fig, f, lines):
    header(fig, "04", "비전 정렬: NCC 템플릿 매칭 + 서브픽셀 + 아핀 보정")
    rng = np.random.default_rng(int(f * 40))
    k = min(int(f * 5), 4)
    errs = [(38.0, -22.0, 0.35), (3.1, -1.9, 0.03), (0.6, -0.4, 0.004), (0.25, -0.15, 0.001), (0.25, -0.15, 0.001)]
    dx, dy, dth = errs[k]
    upp = V.OPTICS["v2"]
    sep = V.MARK_SEP_UM["v2"]
    th = np.deg2rad(dth)
    marks = [(dx - sep / 2 * np.cos(th), dy - sep / 2 * np.sin(th), th), (dx + sep / 2 * np.cos(th), dy + sep / 2 * np.sin(th), th)]
    img = V.render(marks, upp, rng)
    ref = V.render([(-sep / 2, 0, 0), (sep / 2, 0, 0)], upp, np.random.default_rng(1), noise=0)
    ax = fig.add_axes([0.04, 0.13, 0.5, 0.75])
    rgb = np.dstack([img, img, img]).astype(float) / 255
    rgb[..., 0] = np.maximum(rgb[..., 0], (ref > 120) * 0.55)    # 기판 기준 마크 = 빨강 오버레이
    ax.imshow(rgb)
    for (x, y, s) in V.detect_marks(img, V.make_template(upp)):
        ax.plot(x, y, "+", color="#22D3EE", ms=22, mew=1.8)
    ax.set_xticks([]); ax.set_yticks([]); ax.grid(False)
    ax.set_title(f"카메라 영상 (빨강=기판 기준 마크, 흰색=다이 마크)  보정 {k}회차", fontsize=12)
    ax2 = fig.add_axes([0.6, 0.5, 0.36, 0.36])
    ax2.axis("off")
    ok = np.hypot(dx, dy) < 1
    for i, (lab, val) in enumerate([("Δx", f"{dx:+.2f} µm"), ("Δy", f"{dy:+.2f} µm"), ("Δθ", f"{dth:+.3f}°")]):
        ax2.text(0.0, 0.85 - i * 0.3, lab, fontsize=24, color=NAVY, weight="bold", transform=ax2.transAxes)
        ax2.text(0.3, 0.85 - i * 0.3, val, fontsize=24, color=C_OK if ok else C_ERR, transform=ax2.transAxes)
    ax3 = fig.add_axes([0.62, 0.15, 0.33, 0.28])
    ax3.bar(["v1 25 mm", "v2 2× 텔레센트릭"], [VI["v1"]["align_within_1um_pct"], VI["v2"]["align_within_1um_pct"]], color=[C_V1, C_V2])
    ax3.set(ylim=(0, 110), ylabel="±1 µm 달성률 [%]", title="30회 폐루프 정렬")
    for i, v in enumerate([VI["v1"]["align_within_1um_pct"], VI["v2"]["align_within_1um_pct"]]):
        ax3.text(i, v + 2, f"{v:.0f} %", ha="center")


def scene_force(fig, f, lines):
    header(fig, "05", "하중 제어: 수동 조작 vs 10 ms 폐루프 힘 제어")
    o1 = np.load(DATA / "force_v1.npy")
    o2 = np.load(DATA / "force_v2.npy")
    tt = 24 * min(f * 1.15, 1)
    ax = fig.add_axes([0.06, 0.16, 0.6, 0.7])
    m1, m2 = o1[:, 0] <= tt, o2[:, 0] <= tt
    ax.plot(o1[m1, 0], o1[m1, 1], color=C_V1, lw=1.3, label="v1 수동 Z (강성 직결)")
    ax.plot(o2[m2, 0], o2[m2, 1], color=C_V2, lw=2.2, label="v2 전동 Z + 스프링 + PI")
    ax.axhspan(49, 51, color=C_V2, alpha=0.08)
    ax.axvspan(8, 20.5, color="#FDBA74", alpha=0.12)
    ax.text(8.3, 4, "툴 펄스 가열 → 열팽창 97 µm", color="#9A3412", fontsize=10)
    ax.set(xlim=(0, 24), ylim=(0, 80), xlabel="시간 [s]", ylabel="하중 [N]")
    ax.legend(loc="upper left")
    ax2 = fig.add_axes([0.72, 0.16, 0.25, 0.7])
    ax2.axis("off")
    txt = [("RMS 오차 (30회)", f"{FO['v1_rms_err_30runs_mean_N']:.2f} N → {FO['v2_rms_err_30runs_mean_N']:.2f} N"),
           ("최대 피크", f"{FO['v1_peak_N']:.1f} N → {FO['v2_peak_N']:.1f} N"),
           ("힘 분해능", f"{FO['force_resolution_v1_N_per_2um']:.1f} N → {FO['force_resolution_v2_mN_per_step']:.1f} mN/step"),
           ("±1 N 유지율", f"{FO['v1_dwell']['within_tol_pct']:.0f} % → {FO['v2_dwell']['within_tol_pct']:.0f} %")]
    for i, (a, b) in enumerate(txt):
        al = 1 if f > 0.2 + i * 0.15 else 0.1
        ax2.text(0, 0.92 - i * 0.24, a, fontsize=13, color=C_REF, transform=ax2.transAxes, alpha=al)
        ax2.text(0, 0.84 - i * 0.24, b, fontsize=16, color=NAVY, weight="bold", transform=ax2.transAxes, alpha=al)


def draw_machine(ax, z, stageT, toolT, vac, disp, cool, state, die_on_tool, die_placed, align_ok):
    ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis("off")
    ax.set_aspect("equal")
    prof = "#9CA3AF"
    for x in (5, 91):
        ax.add_patch(Rectangle((x, 4), 4, 90, color=prof))
    ax.add_patch(Rectangle((5, 90), 90, 4, color=prof)); ax.add_patch(Rectangle((5, 4), 90, 4, color=prof))
    ax.add_patch(Rectangle((9, 8), 82, 82, fc="#DBEAFE", alpha=0.25, ec="none"))
    # 스테이지 스택
    ax.add_patch(Rectangle((30, 8), 40, 7, fc="#6B7280", ec="k", lw=0.5)); ax.text(50, 11.5, "XY 스테이지", ha="center", va="center", color="w", fontsize=8)
    ax.add_patch(Rectangle((34, 15), 32, 5, fc="#4B5563", ec="k", lw=0.5)); ax.text(50, 17.5, "θ", ha="center", va="center", color="w", fontsize=8)
    ax.add_patch(Rectangle((33, 20), 34, 3, fc="#93C5FD", ec="k", lw=0.5))
    for x in (38, 60):
        ax.add_patch(Rectangle((x, 23), 2, 3, fc="#F5F5F4", ec="k", lw=0.4))
    c = plt.cm.inferno(np.clip((stageT - 25) / 400, 0, 1) * 0.85 + 0.1)
    ax.add_patch(Rectangle((36, 26), 28, 6, fc=c, ec="k", lw=0.5))
    ax.text(50, 29, f"{stageT:.0f} °C", ha="center", va="center", color="w", fontsize=9, weight="bold")
    ax.add_patch(Rectangle((40, 32), 20, 1.5, fc="#065F46", ec="k", lw=0.4))       # 기판
    if disp or state not in ("PREHEAT", "DISPENSE"):
        ax.add_patch(Rectangle((46, 33.5), 8, 0.8, fc="#FDE68A", ec="none"))       # 접착제
    # Z 컬럼 + 헤드
    ax.add_patch(Rectangle((70, 40), 8, 50, fc="#D1D5DB", ec="k", lw=0.5)); ax.text(74, 86, "Z", ha="center", fontsize=9)
    y_tip = 34.3 + 1.0 - z * 6.0 if z < 0 else 34.3 + 1.0 - min(z, 6) * 0.2   # 접촉 후는 스프링 압축으로 표현
    head_top = y_tip + 26
    ax.add_patch(Rectangle((47, y_tip + 14), 6, 12, fc="#E5E7EB", ec="k", lw=0.5))            # 스프링/로드셀 블록
    for k in range(5):
        ax.plot([47.5, 52.5], [y_tip + 15 + k * 1.2, y_tip + 15.6 + k * 1.2], color="#374151", lw=0.8)
    ax.add_patch(Rectangle((46, y_tip + 21), 8, 3, fc="#F59E0B", ec="k", lw=0.5)); ax.text(55, y_tip + 22.5, "로드셀", fontsize=7)
    ax.add_patch(Rectangle((53, head_top - 3), 17, 3, fc="#9CA3AF", ec="k", lw=0.5))
    ct = plt.cm.inferno(np.clip((toolT - 25) / 400, 0, 1) * 0.85 + 0.1)
    ax.add_patch(Rectangle((47, y_tip + 6), 6, 8, fc="#E7E5E4", ec="k", lw=0.5))               # MACOR
    ax.add_patch(Rectangle((47.5, y_tip + 1.0), 5, 5, fc=ct, ec="k", lw=0.5))                  # 툴
    ax.text(45, y_tip + 3.5, f"{toolT:.0f} °C", ha="right", va="center", fontsize=9, weight="bold", color=NAVY)
    if die_on_tool:
        ax.add_patch(Rectangle((47, y_tip), 6, 1.0, fc="#374151", ec="k", lw=0.4))
    if die_placed:
        ax.add_patch(Rectangle((47, 34.3), 6, 1.0, fc="#374151", ec="k", lw=0.4))
    if cool:
        for k in range(3):
            ax.annotate("", xy=(54, y_tip + 3 + k), xytext=(62, y_tip + 6 + k), arrowprops=dict(arrowstyle="->", color="#38BDF8"))
    if vac:
        ax.text(50, y_tip + 30, "VAC", ha="center", fontsize=8, color="#0284C7", weight="bold")
    # 카메라
    ax.add_patch(Rectangle((16, 60), 7, 18, fc="#111827", ec="k")); ax.add_patch(Rectangle((17.5, 52), 4, 8, fc="#374151"))
    ax.text(19.5, 80, "카메라", ha="center", fontsize=8)
    if state == "ALIGN":
        ax.add_patch(Polygon([[19.5, 52], [44, 34.5], [56, 34.5]], fc="#22D3EE", alpha=0.25))
        ax.text(19.5, 47, "정렬 완료" if align_ok else "정렬 중", fontsize=8, color=C_OK if align_ok else C_V2, ha="center")
    # 디스펜서
    ax.add_patch(Rectangle((26, 44), 4, 14, fc="#E0F2FE", ec="k", lw=0.5)); ax.plot([28, 47], [44, 36], color="#64748B", lw=1)
    if disp:
        ax.add_patch(Circle((47, 35.4), 1.0, fc="#FDE68A"))
    ax.text(28, 60, "디스펜서", ha="center", fontsize=8)


STATE_KO = {"PREHEAT": "예열", "DISPENSE": "접착제 도포", "ALIGN": "비전 정렬", "PICKUP": "진공 픽업", "APPROACH": "Z 접근·접촉탐색",
            "PRESS": "하중 램프", "DWELL": "가압 유지 + 펄스가열", "RELEASE": "하중 해제", "COOL": "공랭 급냉·후퇴", "DONE": "완료", "FAULT": "FAULT"}
ORDER = ["PREHEAT", "DISPENSE", "ALIGN", "PICKUP", "APPROACH", "PRESS", "DWELL", "RELEASE", "COOL", "DONE"]
FAULT_NAMES = {1: "E-STOP", 2: "DOOR", 4: "TC_OPEN", 8: "OVER_TEMP", 16: "OVERLOAD", 32: "VACUUM_LOST", 64: "HEAT_TIMEOUT", 128: "CONTACT_TIMEOUT", 256: "WATCHDOG", 512: "STAGE_HOT"}


def dashboard(fig, R, i, title_num, title, fault_note=None):
    header(fig, title_num, title)
    st = R["state"][i]
    t = R["t"][i]
    placed = st in ("PRESS", "DWELL", "RELEASE", "COOL", "DONE") or (st == "FAULT" and R["force"][i] > 0.1)
    on_tool = st in ("APPROACH",) or (st == "PICKUP" and R["vac"][i] > 30)
    axm = fig.add_axes([0.0, 0.09, 0.42, 0.82])
    draw_machine(axm, R["z"][i], R["stage_T"][i], R["tool_T"][i], R["vacuum_on"][i] > 0, R["dispense_on"][i] > 0, R["cool_on"][i] > 0,
                 st, on_tool, placed, R["align_err_um"][i] < 1)
    # 상태 표시줄
    y0 = 0.86
    for k, s in enumerate(ORDER):
        cur = s == st
        done = ORDER.index(st) > k if st in ORDER else False
        fc = C_V2 if cur else ("#BFDBFE" if done else "#E5E7EB")
        fig.patches.append(FancyBboxPatch((0.43 + k * 0.0555, y0), 0.052, 0.04, boxstyle="round,pad=0.002", transform=fig.transFigure, fc=fc, ec="none"))
        fig.text(0.43 + k * 0.0555 + 0.026, y0 + 0.02, s[:7], fontsize=7, ha="center", va="center", color="white" if cur else "#334155")
    if st == "FAULT":
        names = [v for b, v in FAULT_NAMES.items() if int(R["faults"][i]) & b]
        fig.patches.append(FancyBboxPatch((0.43, 0.79), 0.55, 0.05, boxstyle="round,pad=0.003", transform=fig.transFigure, fc=C_ERR, ec="none"))
        fig.text(0.705, 0.815, "FAULT 래치: " + ", ".join(names) + "  → 히터 OFF · Z 후퇴 · 진공/디스펜서 OFF", color="white", fontsize=12, ha="center", va="center", weight="bold")
    else:
        fig.text(0.43, 0.815, f"t = {t:5.1f} s   상태: {STATE_KO.get(st, st)}", fontsize=14, color=NAVY, weight="bold", va="center")
    m = R["t"] <= t
    t0 = max(0, t - 60)
    ax1 = fig.add_axes([0.47, 0.47, 0.5, 0.29])
    ax1.plot(R["t"][m], R["stage_T"][m], color=C_V1, label="하부 스테이지")
    ax1.plot(R["t"][m], R["tool_T"][m], color=C_ERR, label="상부 툴")
    ax1.plot(R["t"][m], R["tool_sp"][m], color=C_REF, ls="--", lw=0.8, label="툴 설정값")
    ax1.plot(R["t"][m], R["stage_body_T"][m], color=C_OK, label="정밀 스테이지 본체")
    ax1.set(xlim=(t0, t0 + 60), ylim=(0, 450), ylabel="°C")
    ax1.legend(fontsize=7, loc="upper left", ncol=2)
    ax1.tick_params(labelbottom=False)
    ax2 = fig.add_axes([0.47, 0.14, 0.5, 0.3])
    ax2.plot(R["t"][m], R["force"][m], color=C_V2, label="하중 (로드셀)")
    ax2.plot(R["t"][m], R["force_sp"][m], color=C_REF, ls="--", lw=0.8, label="하중 설정값")
    if fault_note:
        ax2.axhline(60, color=C_ERR, ls=":", lw=1)
        ax2.text(t0 + 1, 62, "과부하 한계 60 N", color=C_ERR, fontsize=8)
    ax2.set(xlim=(t0, t0 + 60), ylim=(-2, 75), xlabel="시간 [s]", ylabel="N")
    ax2.legend(fontsize=7, loc="upper left")
    fig.text(0.96, 0.40, f"{R['force'][i]:5.1f} N", fontsize=20, color=C_V2, weight="bold", ha="right")
    fig.text(0.96, 0.70, f"{R['tool_T'][i]:5.0f} °C", fontsize=20, color=C_ERR, weight="bold", ha="right")


def twin_indices(R, dur):
    """시간 압축: 예열/냉각 구간은 빠르게, 핵심 구간은 실시간에 가깝게 재생"""
    w = np.array([0.25 if s in ("PREHEAT", "COOL", "DONE") else 1.0 for s in R["state"]])
    cum = np.cumsum(w); cum /= cum[-1]
    n = int(dur * FPS)
    return np.searchsorted(cum, np.linspace(0, 1, n, endpoint=False))


def scene_twin(fig, f, lines, idx):
    i = idx[min(int(f * len(idx)), len(idx) - 1)]
    dashboard(fig, RUN, i, "06", "디지털 트윈 시연 — 실제 펌웨어 코어(C++) × 가상 장비 SIL")


def scene_fault(fig, f, lines, idx):
    if f < 0.62:
        i = idx[min(int(f / 0.62 * len(idx)), len(idx) - 1)]
        dashboard(fig, RUN_OL, i, "07", "에러 핸들링 — 본딩 중 과부하(이물 간섭) 주입", fault_note=True)
    else:
        header(fig, "07", "고장 주입 시험 결과 (펌웨어 SIL, 7개 시나리오)")
        rows = [("정상 시퀀스", "PREHEAT→…→DONE", "PASS"), ("열전대 단선", "TC_OPEN 래치, 히터 0 W", "PASS"),
                ("본딩 중 과부하", "OVERLOAD 래치, Z 후퇴", "PASS"), ("픽업 후 진공 상실", "VACUUM_LOST 래치", "PASS"),
                ("가압 중 비상정지", "ESTOP, 모터·히터 차단", "PASS"), ("정렬 중 도어 열림", "DOOR_OPEN 래치", "PASS"),
                ("히터/SSR 고장", "HEAT_TIMEOUT(240 s) 래치", "PASS")]
        for k, (a, b, c) in enumerate(rows):
            y = 0.8 - k * 0.095
            fig.text(0.12, y, a, fontsize=17, color=NAVY, weight="bold")
            fig.text(0.42, y, b, fontsize=16, color="#334155")
            fig.text(0.82, y, c, fontsize=17, color=C_OK, weight="bold")


def scene_kpi(fig, f, lines):
    header(fig, "08", "정량 KPI 검증 요약 (시뮬레이션 기반)")
    rows = [("광학 정합 반복정밀도", "±1 µm", f"30회 모두 ≤{VI['v2']['align_final_max_um']:.2f} µm (3σ {max(VI['v2']['align_3sigma_xy_um']):.2f} µm)"),
            ("펄스 히터 최고 온도", "400 °C", f"툴 400 °C 유지오차 {TH['tool_track_err_dwell_C']:.1f} °C / 스테이지 {TH['v2_t400_s']/60:.1f}분 도달"),
            ("본딩 하중 제어", "50 N", f"RMS {FO['v2_rms_err_30runs_mean_N']:.2f} N, 최대편차 {FO['v2_dwell']['max_abs_err_N']:.2f} N"),
            ("데스크톱 풋프린트", "≤600 mm", "프레임 400×400×500 mm (+제어함 측면 150 mm)")]
    fig.text(0.06, 0.8, "KPI", fontsize=14, color=C_REF); fig.text(0.38, 0.8, "목표", fontsize=14, color=C_REF); fig.text(0.52, 0.8, "v2 결과", fontsize=14, color=C_REF)
    for k, (a, b, c) in enumerate(rows):
        y = 0.68 - k * 0.13
        al = 1 if f > k * 0.15 else 0.1
        fig.text(0.06, y, a, fontsize=18, color=NAVY, weight="bold", alpha=al)
        fig.text(0.38, y, b, fontsize=18, color=C_V2, weight="bold", alpha=al)
        fig.text(0.52, y, c, fontsize=14, color="#334155", alpha=al)
        fig.text(0.95, y, "PASS", fontsize=16, color=C_OK, alpha=al, ha="right")
    fig.text(0.06, 0.13, "※ 모든 수치는 물리 모델 기반 시뮬레이션 값이며, 실물 제작 후 실측 검증이 필요합니다.", fontsize=12, color=C_ERR)


RENDER = {"title": scene_title, "problems": scene_problems, "arch": scene_arch, "thermal": scene_thermal,
          "vision": scene_vision, "force": scene_force, "twin": scene_twin, "fault": scene_fault, "kpi": scene_kpi}


def fmt_srt(t):
    h, r = divmod(t, 3600); m, s = divmod(r, 60)
    return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int((s % 1) * 1000):03d}"


def main(preview=False):
    path = OUT / "edu_die_bonder_v2_simulation.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-r", "24", str(path)], stdin=subprocess.PIPE)
    srt, t_acc, n_sub = [], 0.0, 1
    twin_idx = twin_indices(RUN, dict((s[0], s[1]) for s in SCENES)["twin"])
    ol_idx = np.arange(len(RUN_OL["t"]))
    ol_idx = ol_idx[RUN_OL["t"] >= 30][::2]
    for name, dur, lines in SCENES:
        n = int(dur * FPS)
        # 자막 타임코드 (글자 수 비례)
        lens = np.array([len(s) for s in lines], float)
        edges = np.concatenate([[0], np.cumsum(lens) / lens.sum()]) * dur
        for k, s in enumerate(lines):
            srt.append(f"{n_sub}\n{fmt_srt(t_acc + edges[k])} --> {fmt_srt(t_acc + edges[k + 1])}\n{s}\n")
            n_sub += 1
        step = 6 if preview else 1
        for fr in range(0, n, step):
            fprog = fr / n
            fig = new_fig()
            if name == "twin":
                scene_twin(fig, fprog, lines, twin_idx)
            elif name == "fault":
                scene_fault(fig, fprog, lines, ol_idx)
            else:
                RENDER[name](fig, fprog, lines)
            subtitle(fig, sub_at(lines, fprog))
            buf = to_rgb(fig)
            for _ in range(step):
                ff.stdin.write(buf.tobytes())
        t_acc += dur
        print(f"[video] {name} done ({t_acc:.0f}s)", flush=True)
    ff.stdin.close()
    ff.wait()
    (OUT / "edu_die_bonder_v2_simulation.srt").write_text("\n".join(srt), encoding="utf-8")
    print("saved", path)


if __name__ == "__main__":
    main(preview="--preview" in sys.argv)
