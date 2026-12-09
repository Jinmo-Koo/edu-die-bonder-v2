"""본딩 하중 제어 시뮬레이션

v1: 수동 Z 스테이지(LV-143) -> 로드셀 -> 금속 팁. 강성 직결(약 200 N/mm),
    작업자가 표시기를 보고 마이크로미터를 돌려 50 N을 맞춤 (반응지연·조작 분해능 모델).
v2: 스테퍼 + 볼스크류(리드 1 mm, 1/16 마이크로스텝 = 0.3125 µm/step)
    + 컴플라이언스 스프링(10 N/mm) + 로드셀(NAU7802, 320 SPS) + 10 ms 힘 PI 제어.

두 경우 모두 dwell 중 본딩 툴 펄스 가열(150 -> 400 °C)에 따른 툴 열팽창(약 97 µm)이 외란으로 작용.

실행: python sim/force.py -> docs/figures/force_*.png, data/force_results.json
"""
import json
import numpy as np
from common import plt, FIG, DATA, C_V1, C_V2, C_REF, C_ERR

rng = np.random.default_rng(7)

DT = 0.001          # 플랜트 적분 1 ms
CTRL_DT = 0.010     # 제어 주기 10 ms
F_TARGET = 50.0
STEP_UM = 1000.0 / (200 * 16)   # 0.3125 µm
TOOL_GROWTH_MM = 0.097          # thermal.py 결과 (SUS304 15 mm, ΔT 375 K)
T_END = 24.0


def tool_expansion(t, t0=8.0):
    """dwell 중 t0부터 12.5 s 동안 150->400 °C 램프 -> 선형 팽창, 이후 유지"""
    return TOOL_GROWTH_MM * np.clip((t - t0) / 12.5, 0, 1)


def contact_force(z, t, z_contact, k_eff):
    """접촉력 + 환경 진동(팬·바닥, 12 Hz/3.3 Hz) 리플. 진동 변위 진폭 ~10 µm 가정"""
    pen = z + tool_expansion(t) - z_contact
    if pen <= 0:
        return 0.0
    ripple_mm = 0.010 * np.sin(2 * np.pi * 12 * t) + 0.006 * np.sin(2 * np.pi * 3.3 * t + 1.0)
    return max(k_eff * (pen + ripple_mm), 0.0)


def sim_v1(seed=1):
    """수동 조작 모델: 작업자는 0.25 s마다 표시값을 읽고 노브를 돌림.
    한 번에 돌리는 양 = 오차 비례 + 30 % 조작 산포, 최소 눈금 0.002 mm (2 µm)."""
    r = np.random.default_rng(seed)
    k_eff = 200.0                    # N/mm, 강성 직결
    z_contact = 5.0 + r.normal(0, 0.05)
    z = z_contact - 0.03             # 육안 근접 후 미세 조정 시작
    t_obs, react = 0.0, 0.25
    pending = []                     # (적용시각, Δz)
    disp = 0.0
    out = []
    phase = "press"
    for k in range(int(T_END / DT)):
        t = k * DT
        F = contact_force(z, t, z_contact, k_eff)
        if k % int(0.2 / DT) == 0:   # 표시기 갱신 5 Hz
            disp = F + r.normal(0, 0.1)
        if t >= 20.0:
            phase = "release"
        if t >= t_obs:
            t_obs += react + abs(r.normal(0, 0.08))
            if phase == "press":
                e = F_TARGET - disp
                if abs(e) > 1.0:
                    dz = 0.7 * e / k_eff * (1 + r.normal(0, 0.3))
                    dz = np.round(dz / 0.002) * 0.002
                    pending.append((t + 0.15, dz))
            else:
                pending.append((t + 0.15, -0.05))
        for p in [p for p in pending if p[0] <= t]:
            z += p[1]
            pending.remove(p)
        out.append((t, F, F_TARGET if phase == "press" else 0.0))
    return np.array(out)


def sim_v2(seed=1, load_noise=0.08):
    r = np.random.default_rng(seed)
    k_s, k_m = 10.0, 200.0
    k_eff = 1 / (1 / k_s + 1 / k_m)  # 9.52 N/mm
    z_contact = 5.0 + r.normal(0, 0.05)
    z = z_contact - 1.0              # 1 mm 위에서 자동 접근 시작
    v_cmd = v = 0.0
    steps_acc = 0.0
    kp, ki = 0.8, 2.0                # [mm/s per N], [mm/s per N·s]  (폐루프 대역폭 ≈ k_eff·kp ≈ 7.6 rad/s)
    integ = 0.0
    mode = "approach"
    t_contact = None
    adc_F = 0.0
    out = []
    for k in range(int(T_END / DT)):
        t = k * DT
        F = contact_force(z, t, z_contact, k_eff)
        if k % 3 == 0:                                    # NAU7802 ~320 SPS
            adc_F = F + r.normal(0, load_noise)
        if k % int(CTRL_DT / DT) == 0:
            if mode == "approach":
                v_cmd = 1.0 if z < z_contact - 0.3 else 0.2   # 고속 -> 저속 탐색
                sp = 0.0
                if adc_F > 0.5:                                # 접촉 검출
                    mode, t_contact = "force", t
            if mode == "force":
                tr = t - t_contact
                sp = F_TARGET * min(tr / 1.0, 1.0)             # 1 s 램프
                if t >= 20.0:
                    mode = "release"
            if mode == "release":
                sp = max(F_TARGET * (1 - (t - 20.0) / 1.0), 0.0)
            if mode in ("force", "release"):
                e = sp - adc_F
                ff = (F_TARGET / 1.0) / k_eff if (t - t_contact) < 1.0 else 0.0   # 램프 속도 FF
                if mode == "release":
                    ff = -(F_TARGET / 1.0) / k_eff if t < 21.0 else 0.0
                u = ff + kp * e + integ
                u_sat = float(np.clip(u, -8.0, 8.0))
                if u == u_sat:
                    integ += ki * e * CTRL_DT                 # anti-windup
                v_cmd = u_sat
            out_sp = sp
        # 스테퍼: 속도 1차 지연(5 ms) + 마이크로스텝 양자화
        v += (v_cmd - v) * DT / 0.005
        steps_acc += v * DT / (STEP_UM * 1e-3)
        n = int(steps_acc)
        steps_acc -= n
        z += n * STEP_UM * 1e-3
        out.append((t, F, out_sp, adc_F))
    return np.array(out), t_contact


def metrics(o, t0, t1, tol=1.0):
    m = (o[:, 0] >= t0) & (o[:, 0] < t1)
    err = o[m, 1] - F_TARGET
    return dict(rms_err_N=float(np.sqrt(np.mean(err ** 2))), max_abs_err_N=float(np.abs(err).max()),
                within_tol_pct=float(np.mean(np.abs(err) <= tol) * 100))


def main():
    o1 = sim_v1()
    o2, tc = sim_v2()
    res = {"k_eff_v2_N_per_mm": 9.524, "force_resolution_v2_mN_per_step": 9.524 * STEP_UM * 1e-3 * 1e3,
           "force_resolution_v1_N_per_2um": 200 * 0.002}
    res["v1_peak_N"] = float(o1[:, 1].max())
    res["v2_peak_N"] = float(o2[:, 1].max())
    res["v2_contact_time_s"] = tc
    res["v1_dwell"] = metrics(o1, 6.0, 20.0)
    res["v2_dwell"] = metrics(o2, tc + 1.5, 20.0)
    # 정착 시간: 램프 종료 후 ±1 N 진입
    m = o2[:, 0] > tc + 1.0
    bad = np.where(m & (np.abs(o2[:, 1] - 50) > 1.0) & (o2[:, 0] < 20))[0]
    res["v2_settle_after_ramp_s"] = float(o2[bad[-1], 0] - (tc + 1.0)) if len(bad) else 0.0
    # 열팽창 외란 동안 최대 편차
    mm = (o2[:, 0] > 8) & (o2[:, 0] < 20.5 - 0.5)
    res["v2_max_dev_during_heating_N"] = float(np.abs(o2[mm, 1] - 50).max())
    mm = (o1[:, 0] > 8) & (o1[:, 0] < 20)
    res["v1_max_dev_during_heating_N"] = float(np.abs(o1[mm, 1] - 50).max())
    # 반복 시행(30회) 통계
    stats = {"v1": [], "v2": []}
    for s in range(30):
        a = sim_v1(seed=100 + s)
        b, tcs = sim_v2(seed=100 + s)
        stats["v1"].append(metrics(a, 6.0, 20.0)["rms_err_N"])
        stats["v2"].append(metrics(b, tcs + 1.5, 20.0)["rms_err_N"])
    res["v1_rms_err_30runs_mean_N"] = float(np.mean(stats["v1"]))
    res["v2_rms_err_30runs_mean_N"] = float(np.mean(stats["v2"]))
    res["v2_rms_err_30runs_max_N"] = float(np.max(stats["v2"]))
    np.save(DATA / "force_v2.npy", o2[::10])
    np.save(DATA / "force_v1.npy", o1[::10])

    fig, ax = plt.subplots(1, 2, figsize=(12, 4.3), gridspec_kw={"width_ratios": [2, 1]})
    ax[0].plot(o1[:, 0], o1[:, 1], color=C_V1, lw=1.2, label="v1 수동 Z (강성 직결, 작업자 조작)")
    ax[0].plot(o2[:, 0], o2[:, 1], color=C_V2, lw=1.4, label="v2 전동 Z + 스프링 + 10 ms 힘 PI")
    ax[0].plot(o2[:, 0], o2[:, 2], color=C_REF, ls="--", lw=1, label="v2 설정 하중 프로파일")
    ax[0].axhspan(49, 51, color=C_V2, alpha=0.08)
    ax[0].axvspan(8, 20.5, color="#FDBA74", alpha=0.12)
    ax[0].text(8.3, 3, "본딩 툴 펄스 가열 → 툴 열팽창 97 µm (외란)", fontsize=8, color="#9A3412")
    ax[0].set(xlabel="시간 [s]", ylabel="본딩 하중 [N]", title="본딩 하중 응답 비교 (목표 50 N, 허용 ±1 N)", ylim=(0, 80))
    ax[0].legend(fontsize=8, loc="upper left")
    labels = ["v1 수동", "v2 폐루프"]
    vals = [res["v1_rms_err_30runs_mean_N"], res["v2_rms_err_30runs_mean_N"]]
    b = ax[1].bar(labels, vals, color=[C_V1, C_V2])
    for bb, v in zip(b, vals):
        ax[1].text(bb.get_x() + bb.get_width() / 2, v, f"{v:.2f} N", ha="center", va="bottom")
    ax[1].axhline(1.0, color=C_ERR, ls="--", lw=1)
    ax[1].text(0.5, 1.05, "KPI ±1 N", color=C_ERR, ha="center", fontsize=8)
    ax[1].set(ylabel="dwell 구간 RMS 오차 [N]", title="30회 반복 평균 RMS 하중 오차")
    fig.tight_layout()
    fig.savefig(FIG / "force_control.png")
    plt.close(fig)

    def rnd(x):
        if isinstance(x, dict):
            return {k: rnd(v) for k, v in x.items()}
        return round(x, 3) if isinstance(x, float) else x
    res = rnd(res)
    (DATA / "force_results.json").write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
