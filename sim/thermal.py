"""열 해석 (집중용량 다절점 모델 + 2D 유한차분 정상상태 해석)

v1 (중간 설계) : SUS316 60x60x20 블록, 100 W 카트리지 히터 1개, 단열판 위 직접 적층
v2 (기말 고도화): SUS304 40x40x10 블록, 150 W x 2 (300 W), 지르코니아 스탠드오프 4점 지지
                 + 공랭 냉각판(θ 스테이지 보호) + 상부 펄스 가열 본딩 툴(100 W, 공랭 급냉)

실행: python sim/thermal.py  -> docs/figures/thermal_*.png, data/thermal_results.json
"""
import json
import numpy as np
from scipy.sparse import lil_matrix
from scipy.sparse.linalg import spsolve

from common import plt, FIG, DATA, C_V1, C_V2, C_REF, C_ERR, SIGMA, T_AMB

TK = 273.15


# ---------------------------------------------------------------------------
# 1. 집중용량(lumped) 모델
# ---------------------------------------------------------------------------
def rad(eps, area, T, Ts=T_AMB):
    return eps * SIGMA * area * ((T + TK) ** 4 - (Ts + TK) ** 4)


class StageV1:
    """히터블록(1) -> 단열판 -> θ/XY 스테이지(2) -> 대기"""
    name = "v1: SUS316 60x60x20, 100 W"
    C_block = 7990 * (0.06 * 0.06 * 0.02) * 500          # 287 J/K
    C_stage = 1.2 * 900                                   # Al 스테이지 약 1.2 kg
    A_exp = 0.06 * 0.06 + 4 * 0.06 * 0.02                 # 상면+측면 0.0084 m2
    A_ins = 0.06 * 0.06
    P_max = 100.0

    def __init__(self, h=10.0, eps=0.3, k_ins=0.2, t_ins=0.010):
        self.h, self.eps = h, eps
        self.G_ins = k_ins * self.A_ins / t_ins           # 단열판 전도
        self.G_stage_amb = 8.0 * 0.06                     # 스테이지 외기 방열 (h*A)

    def deriv(self, T, P):
        Tb, Ts = T
        q_loss = self.h * self.A_exp * (Tb - T_AMB) + rad(self.eps, self.A_exp, Tb)
        q_cond = self.G_ins * (Tb - Ts)
        q_s = self.G_stage_amb * (Ts - T_AMB)
        return np.array([(P - q_loss - q_cond) / self.C_block, (q_cond - q_s) / self.C_stage])


class StageV2:
    """히터블록(1) -> ZrO2 스탠드오프 + 복사 -> 공랭 냉각판(2) -> θ/XY 스테이지(3)"""
    name = "v2: SUS304 40x40x10, 300 W + 냉각판"
    C_block = 7900 * (0.04 * 0.04 * 0.01) * 500           # 63 J/K
    C_plate = 2700 * (0.07 * 0.07 * 0.006) * 900          # Al 냉각판
    C_stage = 1.2 * 900
    A_exp = 0.04 * 0.04 + 4 * 0.04 * 0.01                 # 0.0032 m2
    A_bot = 0.04 * 0.04
    P_max = 300.0

    def __init__(self, h=10.0, eps=0.3, fan=True):
        self.h, self.eps = h, eps
        self.G_stand = 4 * 2.5 * (np.pi * 0.002 ** 2) / 0.010   # ZrO2 φ4 L10 x4 = 0.0126 W/K
        self.eps_bot = 0.10                                     # 연마면 + 반사 실드
        self.G_plate_amb = (60.0 if fan else 10.0) * 0.02       # 핀 냉각
        self.G_plate_stage = 0.6                                # 절연 와셔 경유 접촉

    def deriv(self, T, P):
        Tb, Tp, Ts = T
        q_loss = self.h * self.A_exp * (Tb - T_AMB) + rad(self.eps, self.A_exp, Tb)
        q_down = self.G_stand * (Tb - Tp) + rad(self.eps_bot, self.A_bot, Tb, Tp)
        q_pa = self.G_plate_amb * (Tp - T_AMB)
        q_ps = self.G_plate_stage * (Tp - Ts)
        q_sa = 8.0 * 0.06 * (Ts - T_AMB)
        return np.array([(P - q_loss - q_down) / self.C_block,
                         (q_down - q_pa - q_ps) / self.C_plate,
                         (q_ps - q_sa) / self.C_stage])


class BondTool:
    """상부 펄스 가열 본딩 툴 (v2 신규): SUS304 10x10x15 + 150 W 세라믹 히터, 공랭 노즐"""
    C = 7900 * (0.010 * 0.010 * 0.015) * 500              # 5.9 J/K
    A = 4 * 0.010 * 0.015 + 0.010 * 0.010
    P_max = 150.0
    G_mount = 0.05                                        # MACOR 단열 홀더

    def deriv(self, T, P, cooling):
        h = 180.0 if cooling else 10.0
        q = h * self.A * (T[0] - T_AMB) + rad(0.3, self.A, T[0]) + self.G_mount * (T[0] - T_AMB)
        return np.array([(P - q) / self.C])


class PID:
    """위치형 PID + 조건부 적분(anti-windup) + 미분 필터. dt 고정."""

    def __init__(self, kp, ki, kd, umin, umax, dt, antiwindup=True, tau_d=0.5):
        self.kp, self.ki, self.kd = kp, ki, kd
        self.umin, self.umax, self.dt = umin, umax, dt
        self.aw = antiwindup
        self.tau = tau_d
        self.i = 0.0
        self.d = 0.0
        self.prev = None

    def __call__(self, sp, pv):
        e = sp - pv
        if self.prev is None:
            self.prev = pv
        # 측정값 미분 (setpoint kick 방지) + 1차 필터
        draw = -(pv - self.prev) / self.dt
        self.d += (draw - self.d) * self.dt / (self.tau + self.dt)
        self.prev = pv
        u_unsat = self.kp * e + self.i + self.kd * self.d
        u = min(max(u_unsat, self.umin), self.umax)
        if not self.aw or (u == u_unsat) or (np.sign(e) != np.sign(u_unsat - u)):
            self.i += self.ki * e * self.dt
        return u


def simulate(model, T0, t_end, dt, power_fn):
    n = int(t_end / dt)
    T = np.array(T0, float)
    out = np.zeros((n, len(T0) + 2))
    for k in range(n):
        t = k * dt
        P = power_fn(t, T)
        # RK2 (Heun)
        d1 = model.deriv(T, P)
        d2 = model.deriv(T + dt * d1, P)
        T = T + 0.5 * dt * (d1 + d2)
        out[k] = [t, P, *T]
    return out


def time_to(out, col, target):
    idx = np.where(out[:, col] >= target)[0]
    return float(out[idx[0], 0]) if len(idx) else None


# ---------------------------------------------------------------------------
# 2. 2D 유한차분 정상상태 (블록 단면 x-z): 상면 온도 균일도
# ---------------------------------------------------------------------------
def fdm_section(W, H, heaters, k=16.0, h_top=35.0, h_side=35.0, h_bot=8.0, T_mean_target=400.0, n_per_mm=2):
    """W,H [mm], heaters=[(x_mm, z_mm, r_mm)], 경계: 대류+복사 선형화 h.
    단위 깊이당 발열을 정해 상면 평균 온도가 목표가 되도록 스케일링(선형 문제)."""
    nx, nz = int(W * n_per_mm) + 1, int(H * n_per_mm) + 1
    dx = 1e-3 / n_per_mm
    N = nx * nz
    A = lil_matrix((N, N))
    b = np.zeros(N)
    xs = np.linspace(0, W, nx)
    zs = np.linspace(0, H, nz)
    q = np.zeros((nz, nx))
    for (hx, hz, r) in heaters:
        X, Z = np.meshgrid(xs, zs)
        q[(X - hx) ** 2 + (Z - hz) ** 2 <= r ** 2] = 1.0
    q /= q.sum() * dx * dx                      # 단위 깊이당 총 1 W/m
    idx = lambda i, j: j * nx + i
    for j in range(nz):
        for i in range(nx):
            p = idx(i, j)
            diag = 0.0
            for (ii, jj) in [(i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1)]:
                if 0 <= ii < nx and 0 <= jj < nz:
                    A[p, idx(ii, jj)] = -k
                    diag += k
                else:
                    hb = h_top if jj >= nz else (h_bot if jj < 0 else h_side)
                    diag += hb * dx           # 경계 대류 (ΔT 기준, 외기 0)
            A[p, p] = diag
            b[p] = q[j, i] * dx * dx
    theta = spsolve(A.tocsr(), b).reshape(nz, nx)   # 외기 대비 온도상승 (W/m 당)
    scale = (T_mean_target - T_AMB) / theta[-1].mean()
    T = T_AMB + theta * scale
    return xs, zs, T, scale  # scale = 필요한 단위깊이 발열 [W/m]


def main():
    res = {}
    # ---- (a) 승온: v1 기준/고손실, v2 최대출력 개루프 ----
    v1b = StageV1(h=12, eps=0.3, k_ins=0.2)   # 중간발표 '기준 열손실 약 44분'에 보정
    v1h = StageV1(h=20, eps=0.6, k_ins=0.5)
    v2 = StageV2()
    o1b = simulate(v1b, [T_AMB, T_AMB], 5400, 0.5, lambda t, T: v1b.P_max)
    o1h = simulate(v1h, [T_AMB, T_AMB], 5400, 0.5, lambda t, T: v1h.P_max)
    o2 = simulate(v2, [T_AMB] * 3, 5400, 0.05, lambda t, T: v2.P_max if T[0] < 600 else 0)
    res["v1_base_t400_s"] = time_to(o1b, 2, 400)
    res["v1_base_Tmax"] = float(o1b[-1, 2])
    res["v1_high_t400_s"] = time_to(o1h, 2, 400)
    res["v1_high_Tmax"] = float(o1h[-1, 2])
    res["v2_t400_s"] = time_to(o2, 2, 400)

    # ---- (b) v2 PID 정온 제어 + 스테이지 온도 (anti-windup 비교) ----
    dt = 0.01  # 10 ms 제어주기
    def run_pid(aw):
        sp_final = 400.0
        if aw:   # 개선: anti-windup + 3 °C/s 램프 + 열용량/손실 피드포워드
            pid = PID(kp=12.0, ki=0.05, kd=20.0, umin=-v2.P_max, umax=v2.P_max, dt=dt, antiwindup=True)
        else:    # 개선 전: step 설정 + 적분 와인드업 (ki 크게)
            pid = PID(kp=12.0, ki=0.25, kd=20.0, umin=0, umax=v2.P_max, dt=dt, antiwindup=False)
        def pfn(t, T):
            if not aw:
                return pid(sp_final, T[0])
            rate = 3.0 if T_AMB + 3.0 * t < sp_final else 0.0
            sp = min(T_AMB + 3.0 * t, sp_final)
            ff = v2.C_block * rate + 0.078 * (sp - T_AMB)
            return min(max(ff + pid(sp, T[0]), 0.0), v2.P_max)
        return simulate(v2, [T_AMB] * 3, 1800, dt, pfn)
    o_aw = run_pid(True)
    o_nw = run_pid(False)
    for key, o in [("v2_pid_aw", o_aw), ("v2_pid_noaw", o_nw)]:
        Tb = o[:, 2]
        res[key + "_overshoot_C"] = float(max(Tb.max() - 400, 0))
        band = np.where(np.abs(Tb - 400) > 2.0)[0]
        res[key + "_settle_2C_s"] = float(o[band[-1], 0]) if len(band) else 0.0
        res[key + "_P_ss_W"] = float(o[-1000:, 1].mean())
    res["v2_stage_T_after30min"] = float(o_aw[-1, 4])
    res["v2_plate_T_after30min"] = float(o_aw[-1, 3])
    res["v1_stage_T_after90min"] = float(o1b[-1, 3])

    # ---- (c) 본딩 툴 펄스 가열 프로파일 ----
    tool = BondTool()
    pidt = PID(kp=6.0, ki=0.5, kd=0.3, umin=-tool.P_max, umax=tool.P_max, dt=dt)
    def tool_sp(t):
        if t < 20: return 150.0
        if t < 32.5: return 150 + (400 - 150) * (t - 20) / 12.5  # 20 °C/s 램프
        if t < 45: return 400.0                                  # dwell 12.5 s
        return 100.0
    n = int(120 / dt)
    T = np.array([150.0])
    ot = np.zeros((n, 4))
    for k in range(n):
        t = k * dt
        sp = tool_sp(t)
        cool = t >= 45
        rate = (tool_sp(t + dt) - sp) / dt
        ff = tool.C * rate + 0.075 * (sp - T_AMB)        # 열용량+손실 피드포워드
        P = 0.0 if cool else min(max(ff + pidt(sp, T[0]), 0.0), tool.P_max)
        d1 = tool.deriv(T, P, cool)
        d2 = tool.deriv(T + dt * d1, P, cool)
        T = T + 0.5 * dt * (d1 + d2)
        ot[k] = [t, P, T[0], sp]
    res["tool_track_err_dwell_C"] = float(np.abs(ot[(ot[:, 0] > 35) & (ot[:, 0] < 45), 2] - 400).max())
    i_cool = np.where((ot[:, 0] > 45) & (ot[:, 2] < 150))[0]
    res["tool_cool_400_to_150_s"] = float(ot[i_cool[0], 0] - 45) if len(i_cool) else None
    np.save(DATA / "tool_profile.npy", ot)
    np.save(DATA / "stage_v2_pid.npy", o_aw[::10])

    # ---- (d) 2D FDM 단면 균일도 ----
    xs1, zs1, T1, s1 = fdm_section(60, 20, [(30, 10, 3)], k=16.3)            # v1 SUS316 히터 1개
    xs2, zs2, T2, s2 = fdm_section(40, 10, [(10, 5, 3), (30, 5, 3)], k=16.2)  # v2 히터 2개
    def die_dT(xs, T, W):
        m = np.abs(xs - W / 2) <= 5.0   # 중앙 10 mm 다이 영역
        top = T[-1, m]
        return float(top.max() - top.min())
    res["v1_top_dT_die_C"] = die_dT(xs1, T1, 60)
    res["v2_top_dT_die_C"] = die_dT(xs2, T2, 40)
    res["v1_top_dT_full_C"] = float(T1[-1].max() - T1[-1].min())
    res["v2_top_dT_full_C"] = float(T2[-1].max() - T2[-1].min())

    # ---- (e) 열팽창: 정렬 위치 drift ----
    a316, a304, dT = 16.0e-6, 17.3e-6, 375.0
    res["v1_free_expansion_mm"] = a316 * 60 * dT
    res["v1_center_drift_um_one_side_clamp"] = a316 * 30e-3 * dT * 1e6
    res["v2_free_expansion_mm"] = a304 * 40 * dT
    res["tool_z_growth_um"] = a304 * 15e-3 * dT * 1e6

    # ---------------------------- 그림 ----------------------------
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.4))
    ax[0].plot(o1b[:, 0] / 60, o1b[:, 2], color=C_V1, label="v1 기준손실 (100 W)")
    ax[0].plot(o1h[:, 0] / 60, o1h[:, 2], color=C_V1, ls="--", label="v1 고손실 (100 W)")
    ax[0].plot(o_aw[:, 0] / 60, o_aw[:, 2], color=C_V2, ls=":", lw=2, label="v2 PID 400 °C (3 °C/s 램프)")
    ax[0].axhline(400, color=C_ERR, lw=1, ls="--")
    ax[0].text(70, 410, "목표 400 °C", color=C_ERR)
    ax[0].set(xlabel="시간 [min]", ylabel="히터 블록 온도 [°C]", title="하부 가열 스테이지 승온 비교", xlim=(0, 90), ylim=(0, 480))
    ax[0].legend(fontsize=8, loc="lower right")
    ax[1].plot(o1b[:, 0] / 60, o1b[:, 3], color=C_V1, label="v1 θ/XY 스테이지 (단열판 직결)")
    ax[1].plot(o_aw[:, 0] / 60, o_aw[:, 4], color=C_V2, label="v2 θ/XY 스테이지 (스탠드오프+냉각판)")
    ax[1].plot(o_aw[:, 0] / 60, o_aw[:, 3], color=C_V2, ls="--", label="v2 냉각판")
    ax[1].axhline(40, color=C_REF, ls="--", lw=1)
    ax[1].text(1, 42, "정밀 스테이지 권장 사용온도 상한(가정) 40 °C", color=C_REF, fontsize=8)
    ax[1].set(xlabel="시간 [min]", ylabel="온도 [°C]", title="하부 정밀 스테이지 온도 상승", xlim=(0, 90))
    ax[1].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "thermal_heatup.png")
    plt.close(fig)

    fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))
    m = o_nw[:, 0] < 600
    ax[0].plot(o_nw[m, 0], o_nw[m, 2], color=C_V1, label="PID (step, anti-windup 없음)")
    m = o_aw[:, 0] < 600
    ax[0].plot(o_aw[m, 0], o_aw[m, 2], color=C_V2, label="PID + anti-windup + 램프")
    ax[0].axhline(400, color=C_ERR, ls="--", lw=1)
    ax[0].set(xlabel="시간 [s]", ylabel="블록 온도 [°C]", title="온도 PID: 적분 와인드업 개선", ylim=(0, 650))
    ax[0].legend(fontsize=8)
    ax[1].plot(ot[:, 0], ot[:, 3], color=C_REF, ls="--", label="설정 프로파일")
    ax[1].plot(ot[:, 0], ot[:, 2], color=C_V2, label="본딩 툴 온도")
    ax2 = ax[1].twinx()
    ax2.fill_between(ot[:, 0], ot[:, 1], color=C_V1, alpha=0.2, step="mid")
    ax2.set_ylabel("히터 출력 [W]", color=C_V1)
    ax2.set_ylim(0, 400)
    ax2.grid(False)
    ax[1].axvspan(45, 120, color="#93C5FD", alpha=0.15)
    ax[1].text(70, 300, "공랭 급냉", color=C_V2)
    ax[1].set(xlabel="시간 [s]", ylabel="온도 [°C]", title="상부 본딩 툴 펄스 가열 (예열 150 → 20 °C/s → 400 °C → 급냉)", ylim=(0, 450))
    ax[1].legend(fontsize=8, loc="upper left")
    fig.tight_layout()
    fig.savefig(FIG / "thermal_pid_pulse.png")
    plt.close(fig)

    fig, ax = plt.subplots(2, 1, figsize=(10, 5.2), gridspec_kw={"height_ratios": [20, 10]})
    vmin = min(T1.min(), T2.min()); vmax = max(T1.max(), T2.max())
    im = ax[0].imshow(T1, origin="lower", extent=[0, 60, 0, 20], cmap="inferno", vmin=vmin, vmax=vmax, aspect="equal")
    ax[0].set_title(f"v1 단면 (60x20, 히터 1개): 다이영역(10 mm) 상면 ΔT = {res['v1_top_dT_die_C']:.1f} °C, 전체 ΔT = {res['v1_top_dT_full_C']:.1f} °C", fontsize=9)
    ax[1].imshow(T2, origin="lower", extent=[0, 40, 0, 10], cmap="inferno", vmin=vmin, vmax=vmax, aspect="equal")
    ax[1].set_title(f"v2 단면 (40x10, 히터 2개): 다이영역 상면 ΔT = {res['v2_top_dT_die_C']:.1f} °C, 전체 ΔT = {res['v2_top_dT_full_C']:.1f} °C", fontsize=9)
    for a in ax:
        a.set_xlabel("x [mm]"); a.set_ylabel("z [mm]"); a.grid(False)
    ax[1].set_xlim(-10, 50)
    fig.colorbar(im, ax=ax, label="온도 [°C]", shrink=0.9)
    fig.savefig(FIG / "thermal_fdm_section.png", bbox_inches="tight")
    plt.close(fig)

    res = {k: (round(v, 3) if isinstance(v, float) else v) for k, v in res.items()}
    (DATA / "thermal_results.json").write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
