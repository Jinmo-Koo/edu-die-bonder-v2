"""광학 비전 얼라인먼트: 피듀셜 검출(NCC + 서브픽셀) / 아핀 캘리브레이션 / 폐루프 정렬 몬테카를로

광학계 비교
  v1: Basler ace 2 (2448x2048, 3.45 µm 픽셀) + 25 mm C마운트 렌즈, 배율 약 0.33x -> 10.4 µm/px
  v2: 같은 카메라 + 2x 텔레센트릭 렌즈 + 동축 조명                -> 1.725 µm/px, FOV 4.2 x 3.5 mm

알고리즘
  1) 십자형 피듀셜 2개(다이 대각) 를 NCC 템플릿 매칭(cv2.TM_CCOEFF_NORMED)으로 검출
  2) 상관 피크 주변 3x3 포물선 보간 -> 서브픽셀 위치
  3) 9점 그리드 이동으로 픽셀->스테이지 아핀 행렬 최소자승 추정
  4) 두 마크 중점 = (Δx, Δy), 두 마크 방향각 차 = Δθ 계산 -> 스테이지 보정 이동 -> 반복

실행: python sim/vision.py -> docs/figures/vision_*.png, data/vision_results.json
"""
import json
import numpy as np
import cv2
from common import plt, FIG, DATA, C_V1, C_V2, C_REF, C_ERR

PIX_UM = 3.45
OPTICS = {"v1": 3.45 / 0.33, "v2": 3.45 / 2.0}   # µm / px (물체면)
IMG_W, IMG_H = 640, 512                           # 계산 속도를 위해 ROI 크롭 영상 사용
MARK_SEP_UM = {"v1": 3000.0, "v2": 600.0}         # 두 피듀셜 간 거리 (FOV 안에 들어가도록)


def render(marks_um, um_per_px, rng, noise=4.0, blur=1.2, illum=0.15):
    """물체면 좌표(µm, 영상 중심 기준)의 십자 마크들을 8bit 영상으로 렌더링 (4x 슈퍼샘플)."""
    ss = 4
    H, W = IMG_H * ss, IMG_W * ss
    img = np.full((H, W), 60.0, np.float32)
    arm, thick = 60.0, 8.0     # µm
    for (x, y, th) in marks_um:
        cx = W / 2 + x / um_per_px * ss
        cy = H / 2 + y / um_per_px * ss
        L = arm / um_per_px * ss
        T = max(thick / um_per_px * ss, 2.0)
        for ang in (th, th + np.pi / 2):
            d = np.array([np.cos(ang), np.sin(ang)])
            p1 = (cx - d[0] * L, cy - d[1] * L)
            p2 = (cx + d[0] * L, cy + d[1] * L)
            cv2.line(img, (int(p1[0] * 16), int(p1[1] * 16)), (int(p2[0] * 16), int(p2[1] * 16)),
                     200.0, int(round(T)), cv2.LINE_AA, shift=4)
    img = cv2.resize(img, (IMG_W, IMG_H), interpolation=cv2.INTER_AREA)
    yy, xx = np.mgrid[0:IMG_H, 0:IMG_W]
    img *= 1 + illum * (xx / IMG_W - 0.5)            # 조명 불균일
    img = cv2.GaussianBlur(img, (0, 0), blur)          # 광학 PSF
    img += rng.normal(0, noise, img.shape)
    return np.clip(img, 0, 255).astype(np.uint8)


def make_template(um_per_px):
    rng = np.random.default_rng(0)
    big = render([(0, 0, 0)], um_per_px, rng, noise=0, illum=0)
    half = int(np.ceil(80 / um_per_px)) + 3
    cy, cx = IMG_H // 2, IMG_W // 2
    return big[cy - half: cy + half + 1, cx - half: cx + half + 1]


def subpixel_peak(R, x, y):
    def para(a, b, c):
        den = a - 2 * b + c
        return 0.0 if den == 0 else 0.5 * (a - c) / den
    dx = para(R[y, x - 1], R[y, x], R[y, x + 1]) if 0 < x < R.shape[1] - 1 else 0.0
    dy = para(R[y - 1, x], R[y, x], R[y + 1, x]) if 0 < y < R.shape[0] - 1 else 0.0
    return x + dx, y + dy


# 실환경 서브픽셀 한계(렌즈 왜곡 잔차, 마크 가장자리 거칠기, defocus): 문헌상 NCC 실용 정확도
# 1/10~1/20 px 수준 -> 검출 좌표에 σ = 0.07 px 의 비반복 오차를 추가하여 보수적으로 평가
SUBPX_SIGMA = 0.07
_RNG_DET = np.random.default_rng(2026)


def detect_marks(img, tmpl, n=2):
    R = cv2.matchTemplate(img.astype(np.float32), tmpl.astype(np.float32), cv2.TM_CCOEFF_NORMED)
    pts = []
    Rm = R.copy()
    h, w = tmpl.shape
    for _ in range(n):
        _, score, _, (x, y) = cv2.minMaxLoc(Rm)
        sx, sy = subpixel_peak(R, x, y)
        ex, ey = _RNG_DET.normal(0, SUBPX_SIGMA, 2)
        pts.append((sx + w / 2 - 0.5 + ex, sy + h / 2 - 0.5 + ey, score))
        cv2.rectangle(Rm, (x - w // 2, y - h // 2), (x + w // 2, y + h // 2), -1, -1)
    pts.sort(key=lambda p: p[0])
    return pts


def calibrate(um_per_px, rng, cam_rot_deg=0.7, stage_rep_um=0.3):
    """9점 그리드(±스텝) 이동 -> 검출 픽셀 vs 명령 이동량으로 아핀 추정. 카메라 회전/배율오차 포함."""
    true_rot = np.deg2rad(cam_rot_deg)
    true_scale = 1.012
    tmpl = make_template(um_per_px)
    step = 8 * um_per_px * 10
    P, S = [], []
    for gx in (-1, 0, 1):
        for gy in (-1, 0, 1):
            s = np.array([gx * step, gy * step])
            actual = s + rng.normal(0, stage_rep_um, 2)
            c, sn = np.cos(true_rot), np.sin(true_rot)
            obj = true_scale * np.array([c * actual[0] - sn * actual[1], sn * actual[0] + c * actual[1]])
            img = render([(obj[0], obj[1], true_rot)], um_per_px, rng)
            (px, py, _), = detect_marks(img, tmpl, n=1)
            P.append([px, py, 1.0])
            S.append(s)
    P, S = np.array(P), np.array(S)
    M, *_ = np.linalg.lstsq(P, S, rcond=None)     # [px,py,1] @ M = stage(µm)
    resid = S - P @ M
    return M, (true_rot, true_scale), float(np.sqrt((resid ** 2).sum(1).mean()))


def pix_to_stage(M, px, py):
    return np.array([px, py, 1.0]) @ M


def align_trial(optic, rng, M, cam, stage_res_um=0.5, backlash_um=2.0, max_iter=6, tol_um=0.5):
    """임의 초기 오차(±50 µm, ±0.5°)에서 측정->보정 반복. 스테이지: 분해능 양자화 + 백래시(단방향 접근)"""
    upp = OPTICS[optic]
    tmpl = make_template(upp)
    sep = MARK_SEP_UM[optic]
    true_rot, true_scale = cam
    err = np.array([rng.uniform(-50, 50), rng.uniform(-50, 50)])
    th = np.deg2rad(rng.uniform(-0.5, 0.5))
    hist = []
    for it in range(max_iter + 1):
        # 기판 마크(기준, 고정) 대비 다이 마크 상대 위치를 측정한다고 보고, 다이 마크 두 개를 렌더링
        marks = []
        for s in (-1, 1):
            p = err + s * sep / 2 * np.array([np.cos(th), np.sin(th)])
            c, sn = np.cos(true_rot), np.sin(true_rot)
            obj = true_scale * np.array([c * p[0] - sn * p[1], sn * p[0] + c * p[1]])
            marks.append((obj[0], obj[1], th + true_rot))
        img = render(marks, upp, rng)
        (x1, y1, _), (x2, y2, _) = detect_marks(img, tmpl, n=2)
        s1 = pix_to_stage(M, x1, y1)
        s2 = pix_to_stage(M, x2, y2)
        meas = (s1 + s2) / 2          # 캘리브레이션 원점(티칭 위치) 기준 -> 절편 포함 아핀이 오프셋 흡수
        meas_th = np.arctan2(s2[1] - s1[1], s2[0] - s1[0])
        hist.append(float(np.hypot(*err)))
        if it == max_iter or (np.hypot(*meas) < tol_um and abs(meas_th) < np.deg2rad(0.01)):
            if it < max_iter:
                hist[-1] = float(np.hypot(*err))
            break
        # 보정 이동: 양자화 + 백래시(최종 접근 방향 고정 전략이면 백래시 영향 제거)
        cmd = -meas
        q = np.round(cmd / stage_res_um) * stage_res_um
        moved = q + rng.normal(0, 0.15, 2)            # 스테이지 반복 오차
        moved -= np.sign(q) * backlash_um * (np.abs(q) > 0) * 0.0   # 단방향 접근으로 상쇄
        err = err + moved
        th = th - meas_th + rng.normal(0, np.deg2rad(0.0005))
    return float(np.hypot(*err)), err, np.rad2deg(th), hist


def repeatability(optic, rng, M, cam, n=30):
    """고정된 오프셋(Δx=+12.3, Δy=-7.8 µm) 을 30회 측정 -> 측정 반복정밀도(3σ)"""
    upp = OPTICS[optic]
    tmpl = make_template(upp)
    true = np.array([12.3, -7.8])
    true_rot, true_scale = cam
    sep = MARK_SEP_UM[optic]
    meas = []
    for _ in range(n):
        marks = []
        for s in (-1, 1):
            p = true + s * sep / 2 * np.array([1.0, 0.0])
            c, sn = np.cos(true_rot), np.sin(true_rot)
            obj = true_scale * np.array([c * p[0] - sn * p[1], sn * p[0] + c * p[1]])
            marks.append((obj[0], obj[1], true_rot))
        img = render(marks, upp, rng)
        (x1, y1, _), (x2, y2, _) = detect_marks(img, tmpl, n=2)
        meas.append((pix_to_stage(M, x1, y1) + pix_to_stage(M, x2, y2)) / 2)
    meas = np.array(meas)
    return meas, true


def main():
    rng = np.random.default_rng(42)
    res = {}
    out = {}
    for optic in ("v1", "v2"):
        M, cam, cal_rms = calibrate(OPTICS[optic], rng)
        meas, true = repeatability(optic, rng, M, cam)
        bias = meas.mean(0) - true
        sd = meas.std(0, ddof=1)
        finals, hists = [], []
        for _ in range(30):
            f, e, thf, h = align_trial(optic, rng, M, cam)
            finals.append(e)
            hists.append(h)
        finals = np.array(finals)
        r = np.hypot(finals[:, 0], finals[:, 1])
        res[optic] = dict(um_per_px=round(OPTICS[optic], 3), cal_rms_um=round(cal_rms, 3),
                          meas_bias_um=[round(b, 3) for b in bias], meas_3sigma_um=[round(3 * s, 3) for s in sd],
                          align_final_mean_um=round(float(r.mean()), 3), align_final_max_um=round(float(r.max()), 3),
                          align_3sigma_xy_um=[round(float(3 * finals[:, 0].std(ddof=1)), 3), round(float(3 * finals[:, 1].std(ddof=1)), 3)],
                          align_within_1um_pct=round(float(np.mean(r <= 1.0) * 100), 1),
                          mean_iterations=round(float(np.mean([len(h) - 1 for h in hists])), 2))
        out[optic] = (meas, true, finals, hists)

    # ---- 예시 영상 + 검출 결과 ----
    rng2 = np.random.default_rng(3)
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.6))
    for a, optic in zip(ax, ("v1", "v2")):
        upp = OPTICS[optic]
        sep = MARK_SEP_UM[optic]
        marks = [(-sep / 2 + 20, 10, np.deg2rad(0.3)), (sep / 2 + 20, 10 + sep * np.tan(np.deg2rad(0.3)), np.deg2rad(0.3))]
        img = render(marks, upp, rng2)
        pts = detect_marks(img, make_template(upp))
        a.imshow(img, cmap="gray")
        for (x, y, s) in pts:
            a.plot(x, y, "+", color="#22D3EE", ms=18, mew=1.5)
            a.text(x + 8, y - 12, f"NCC {s:.3f}", color="#22D3EE", fontsize=8)
        a.plot(IMG_W / 2, IMG_H / 2, "x", color="#F43F5E", ms=10)
        a.set_title(f"{optic}: {upp:.2f} µm/px, FOV {IMG_W * upp / 1000:.2f} x {IMG_H * upp / 1000:.2f} mm (ROI)", fontsize=10)
        a.grid(False); a.set_xticks([]); a.set_yticks([])
    fig.tight_layout()
    fig.savefig(FIG / "vision_detection.png")
    plt.close(fig)

    fig, ax = plt.subplots(1, 3, figsize=(13, 4.2))
    for optic, col in (("v1", C_V1), ("v2", C_V2)):
        meas, true, finals, hists = out[optic]
        ax[0].scatter(meas[:, 0] - true[0], meas[:, 1] - true[1], s=14, color=col, label=f"{optic} 측정 30회")
        ax[1].scatter(finals[:, 0], finals[:, 1], s=14, color=col, label=f"{optic} 정렬 후 잔류오차")
        for h in hists:
            ax[2].semilogy(range(len(h)), np.maximum(h, 1e-2), color=col, alpha=0.35)
    for a in ax[:2]:
        circ = plt.Circle((0, 0), 1.0, fill=False, color=C_ERR, ls="--")
        a.add_patch(circ)
        a.set_aspect("equal")
        a.set_xlabel("Δx [µm]"); a.set_ylabel("Δy [µm]")
        a.legend(fontsize=8)
    ax[0].set_title("측정 반복성 (고정 오프셋, 빨간 원=±1 µm)", fontsize=10)
    ax[1].set_title("폐루프 정렬 30회 최종 오차", fontsize=10)
    ax[0].set_xlim(-8, 8); ax[0].set_ylim(-8, 8)
    lim = max(4.0, float(np.abs(out["v1"][2]).max()) * 1.1)
    ax[1].set_xlim(-lim, lim); ax[1].set_ylim(-lim, lim)
    ax[2].axhline(1.0, color=C_ERR, ls="--", lw=1)
    ax[2].set(xlabel="보정 반복 횟수", ylabel="위치 오차 |Δ| [µm]", title="반복 보정 수렴 (주황 v1 / 파랑 v2)")
    fig.tight_layout()
    fig.savefig(FIG / "vision_repeatability.png")
    plt.close(fig)

    (DATA / "vision_results.json").write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
