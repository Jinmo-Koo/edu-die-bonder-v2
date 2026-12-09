"""3D 유한요소 해석 (FEA)

A. 가열 블록 열-구조 연성 (scikit-fem, 8절점 육면체 요소)
   v2 SUS304 40x40x10 mm 블록, φ6 카트리지 히터 2개, 하면 3점 V홈 키네마틱 마운트.
   ① 정상상태 3D 열전도 → 400 °C 유지 전력, 상면 온도 균일도
   ② 열팽창 → 변위·von Mises 응력·상면 평면도
   비교: v2 키네마틱(3점 V홈) vs v1 방식(한쪽 가장자리 클램프)

B. 4040 프레임 3D 보(beam) 요소 해석 (자체 구현, 12자유도 Euler-Bernoulli 보)
   MISUMI 4040 프로파일 400x400x500 mm 박스 프레임(중간 보강 링, 상부 Z축 지지보)
   ① 50 N 본딩 반력에 의한 하중 경로(프레임) 강성
   ② 고유진동수(모드 해석) - 환경 진동(3.3 Hz, 12 Hz)과 비교

실행: python sim/fea3d.py -> docs/figures/fea_*.png, data/fea_results.json
"""
import json
import numpy as np
from scipy.sparse import csr_matrix, diags
from scipy.sparse.linalg import spsolve
from scipy.linalg import eigh

from skfem import MeshHex, ElementHex1, ElementVector, Basis, FacetBasis, BilinearForm, LinearForm, asm
from skfem.helpers import dot, grad, sym_grad, ddot, trace, eye
from skfem.models.elasticity import linear_elasticity, lame_parameters

from common import plt, FIG, DATA, C_V1, C_V2, C_REF, C_ERR, SIGMA, T_AMB

TK = 273.15
mm = 1e-3

# ---------------------------------------------------------------------------
# A. 가열 블록 3D 열-구조 해석
# ---------------------------------------------------------------------------
# 재료: SUS304 (400 °C 부근 값)
K_SUS = 18.0            # W/mK (16.2 @20 °C -> 약 20 @500 °C, 평균)
E_SUS = 170e9           # Pa (193 GPa @20 °C, 400 °C에서 약 170 GPa)
NU_SUS = 0.29
ALPHA = 17.3e-6         # 1/K (20~400 °C 평균, 1D 해석과 동일)
SY_400 = 125e6          # Pa, SUS304 400 °C 항복강도(약)

L, W, H = 40 * mm, 40 * mm, 10 * mm
HEATERS = [(-12 * mm, 5 * mm), (12 * mm, 5 * mm)]   # (y, z) 중심, x 방향 관통
R_HEATER = 3 * mm
X_HEAT = 17 * mm                                    # 발열 길이 ±17 mm (34 mm)
T_SET = 400.0
DT_SET = T_SET - T_AMB


def h_rad(eps, T=T_SET):
    """복사를 선형화한 등가 열전달계수"""
    a, b = T + TK, T_AMB + TK
    return eps * SIGMA * (a * a + b * b) * (a + b)


H_TOP = 10.0 + h_rad(0.3)          # 상면·측면: 자연대류 + 복사(ε 0.3)
H_BOT = 5.0 + h_rad(0.1)           # 하면: 연마 + 반사 실드(ε 0.1), 갇힌 공기
G_CONTACT = 0.013                  # W/K, ZrO2 스탠드오프 하향 전도 합계 (열 해석과 동일)
PATCH = 2 * mm                     # 키네마틱 볼 접촉부 열전달 패치 2x2 mm
R_KIN = 15 * mm
KIN_ANG = np.deg2rad([90, 210, 330])
KIN_PTS = [(R_KIN * np.cos(a), R_KIN * np.sin(a)) for a in KIN_ANG]


def block_mesh(n_xy=40, n_z=12):
    x = np.linspace(-L / 2, L / 2, n_xy + 1)
    z = np.linspace(0, H, n_z + 1)
    return MeshHex.init_tensor(x, x.copy(), z)


def heater_indicator(x):
    ind = np.zeros_like(x[0])
    for yc, zc in HEATERS:
        ind += ((x[1] - yc) ** 2 + (x[2] - zc) ** 2 <= R_HEATER ** 2) & (np.abs(x[0]) <= X_HEAT)
    return ind


def solve_thermal(m):
    e = ElementHex1()
    ib = Basis(m, e)

    @BilinearForm
    def cond(u, v, w):
        return K_SUS * dot(grad(u), grad(v))

    @BilinearForm
    def robin(u, v, w):
        return w.h * u * v

    # 히터 체적 발열: 총 1 W 로 정규화 후 선형성으로 스케일
    vol_heat = asm(LinearForm(lambda v, w: heater_indicator(w.x) * v), ib).sum()

    @LinearForm
    def src(v, w):
        return heater_indicator(w.x) / vol_heat * v

    K = asm(cond, ib)
    f = asm(src, ib)
    # 경계: 상면·측면 / 하면(접촉 패치 제외) / 접촉 패치
    top_side = m.facets_satisfying(lambda x: (x[2] > H - 1e-9) | (np.abs(x[0]) > L / 2 - 1e-9) | (np.abs(x[1]) > W / 2 - 1e-9))
    bot = m.facets_satisfying(lambda x: x[2] < 1e-9)
    in_patch = lambda x: np.any([(np.abs(x[0] - px) <= PATCH / 2 + 1e-9) & (np.abs(x[1] - py) <= PATCH / 2 + 1e-9) for px, py in KIN_PTS], axis=0)
    bot_patch = bot[in_patch(m.p[:, m.facets[:, bot]].mean(axis=1))]
    bot_free = np.setdiff1d(bot, bot_patch)
    a_patch = len(bot_patch) * (L / 40) ** 2
    h_c = G_CONTACT / a_patch
    for fac, h in [(top_side, H_TOP), (bot_free, H_BOT), (bot_patch, h_c)]:
        fb = FacetBasis(m, e, facets=fac)
        K = K + asm(robin, fb, h=h)
    dT1 = spsolve(K.tocsr(), f)                         # 1 W 일 때 온도 상승
    # 상면 다이 영역(중앙 10x10 mm) 평균이 400 °C 가 되도록 전력 결정
    p = m.p
    top = np.abs(p[2] - H) < 1e-9
    die = top & (np.abs(p[0]) <= 5 * mm) & (np.abs(p[1]) <= 5 * mm)
    P = DT_SET / dT1[die].mean()
    T = T_AMB + P * dT1
    # 손실 분해
    loss = {}
    for name, fac, h in [("top_side", top_side, H_TOP), ("bottom", bot_free, H_BOT), ("contact", bot_patch, h_c)]:
        fb = FacetBasis(m, e, facets=fac)
        loss[name] = float(asm(LinearForm(lambda v, w: w.h * (w.T - T_AMB) * v), fb, h=h, T=fb.interpolate(T)).sum())
    return ib, T, P, loss, top, die


def solve_mech(m, ib_s, T, support):
    """support: 'kinematic' (3점 V홈) | 'clamp' (한쪽 가장자리 클램프, v1 방식)"""
    e = ElementVector(ElementHex1())
    ib = ib_s.with_element(e)
    lam, mu = lame_parameters(E_SUS, NU_SUS)
    K = asm(linear_elasticity(lam, mu), ib)
    dTq = ib_s.interpolate(T - T_AMB)

    @LinearForm
    def therm(v, w):
        return (3 * lam + 2 * mu) * ALPHA * w.dT * trace(sym_grad(v))

    f = asm(therm, ib, dT=dTq)
    p = m.p
    nd = ib.nodal_dofs                                  # (3, n_nodes)
    K = K.tolil()
    pen = 1e4 * K.diagonal().max()
    if support == "kinematic":
        # 볼 3개가 반경 방향 V홈에 앉음: 각 점에서 수직(uz) + 접선 방향 구속 = 6자유도
        for ang, (px, py) in zip(KIN_ANG, KIN_PTS):
            n = np.argmin((p[0] - px) ** 2 + (p[1] - py) ** 2 + p[2] ** 2)
            r = np.array([p[0, n], p[1, n]]) / np.hypot(p[0, n], p[1, n])   # 실제 접촉점의 반경 방향 = V홈 방향
            t = np.array([-r[1], r[0]])
            ux, uy, uz = nd[0, n], nd[1, n], nd[2, n]
            K[uz, uz] += pen
            for i, a in enumerate((ux, uy)):
                for j, b in enumerate((ux, uy)):
                    K[a, b] += pen * t[i] * t[j]
    else:
        # v1 방식: 블록 한쪽 가장자리(x = -20 mm) 하면 모서리를 기준면에 밀착·클램프
        # (모서리선 x·z 구속, 모서리 방향(y) 팽창은 미끄러짐 허용, 모서리 중앙점만 y 구속)
        sel = np.where((p[2] < 1e-9) & (p[0] < -L / 2 + 1e-9))[0]
        for n in sel:
            for c in (0, 2):
                K[nd[c, n], nd[c, n]] += pen
        n0 = sel[np.argmin(np.abs(p[1, sel]))]
        K[nd[1, n0], nd[1, n0]] += pen
    u = spsolve(K.tocsr(), f)
    U = u[nd]                                           # (3, n_nodes)
    # 응력 (요소 적분점)
    w = ib.interpolate(u)
    eps = sym_grad(w)
    th = ALPHA * dTq
    epm = eps - th * eye(np.ones_like(th), 3)
    sig = 2 * mu * epm + lam * trace(epm) * eye(np.ones_like(th), 3)
    s = sig
    vm = np.sqrt(0.5 * ((s[0, 0] - s[1, 1]) ** 2 + (s[1, 1] - s[2, 2]) ** 2 + (s[2, 2] - s[0, 0]) ** 2)
                 + 3 * (s[0, 1] ** 2 + s[1, 2] ** 2 + s[2, 0] ** 2))
    vm_el = vm.max(axis=1)
    return U, vm_el


def flatness(px, py, uz):
    """최소자승 평면 제거 후 peak-to-valley (기울기는 정렬로 보정 가능)"""
    A = np.c_[px, py, np.ones_like(px)]
    c, *_ = np.linalg.lstsq(A, uz, rcond=None)
    r = uz - A @ c
    return float(r.max() - r.min()), r


def run_block():
    m = block_mesh()
    ib, T, P, loss, top, die = solve_thermal(m)
    p = m.p
    res = {"mesh_nodes": int(m.p.shape[1]), "mesh_elements": int(m.t.shape[1]),
           "P_hold_W": float(P), "loss_W": loss,
           "T_max_C": float(T.max()), "T_top_min_C": float(T[top].min()),
           "dT_die_C": float(T[die].max() - T[die].min()), "dT_top_C": float(T[top].max() - T[top].min()),
           "h_top": H_TOP, "h_bot": H_BOT}
    mech = {}
    for sup in ["kinematic", "clamp"]:
        U, vm = solve_mech(m, ib, T, sup)
        c = np.argmin(p[0] ** 2 + p[1] ** 2 + (p[2] - H) ** 2)
        fl_die, _ = flatness(p[0, die], p[1, die], U[2, die])
        fl_top, r_top = flatness(p[0, top], p[1, top], U[2, top])
        # 지지점 국부 응력 특이성을 피하려고 99 백분위수도 기록
        mech[sup] = {"center_drift_xy_um": float(np.hypot(U[0, c], U[1, c]) / 1e-6),
                     "center_dz_um": float(U[2, c] / 1e-6),
                     "flat_die_um": fl_die / 1e-6, "flat_top_um": fl_top / 1e-6,
                     "vm_max_MPa": float(vm.max() / 1e6), "vm_p99_MPa": float(np.percentile(vm, 99) / 1e6),
                     "safety_vs_yield": float(SY_400 / np.percentile(vm, 99)), "_U": U, "_vm": vm}
    res["mech"] = mech
    return m, T, res


def plot_block(m, T, res):
    p = m.p
    top = np.abs(p[2] - H) < 1e-9
    fig = plt.figure(figsize=(15, 4.6))
    # (a) 3D 외곽면 온도 (변형 200배 과장)
    ax = fig.add_subplot(1, 3, 1, projection="3d")
    U = res["mech"]["kinematic"]["_U"]
    sc = 30.0
    norm = plt.Normalize(T.min(), T.max())
    cmap = plt.get_cmap("inferno")
    nx = len(np.unique(p[0])); nz = len(np.unique(p[2]))
    xs = np.unique(p[0])
    zs = np.unique(p[2])

    def node_grid(sel_fn, a_vals, b_vals, key):
        idx = np.full((len(a_vals), len(b_vals)), -1)
        for i, a in enumerate(a_vals):
            for j, b in enumerate(b_vals):
                idx[i, j] = sel_fn(a, b)
        return idx

    lut = {tuple(np.round(p[:, i] / mm, 6)): i for i in range(p.shape[1])}
    g = lambda x, y, z: lut[(round(x / mm, 6), round(y / mm, 6), round(z / mm, 6))]
    faces = [
        node_grid(lambda a, b: g(a, b, H), xs, xs, "top"),
        node_grid(lambda a, b: g(a, -W / 2, b), xs, zs, "front"),
        node_grid(lambda a, b: g(L / 2, a, b), xs, zs, "right"),
    ]
    for idx in faces:
        X = (p[0, idx] + sc * U[0, idx]) / mm
        Y = (p[1, idx] + sc * U[1, idx]) / mm
        Z = (p[2, idx] + sc * U[2, idx]) / mm
        ax.plot_surface(X, Y, Z, facecolors=cmap(norm(T[idx])), shade=False, linewidth=0, antialiased=False, rstride=1, cstride=1)
    for (px, py) in KIN_PTS:
        ax.scatter([px / mm], [py / mm], [-0.8], color=C_V2, s=40, depthshade=False)
    ax.set_xlim(-24, 24); ax.set_ylim(-24, 24); ax.set_zlim(-1, 14)
    ax.set_xticks([-20, 0, 20]); ax.set_yticks([-20, 0, 20]); ax.set_zticks([0, 10])
    ax.set_box_aspect((4, 4, 1.6))
    ax.set_xlabel("x [mm]"); ax.set_ylabel("y [mm]"); ax.set_zlabel("z [mm]", labelpad=-2)
    ax.view_init(28, -58)
    ax.set_title(f"3D 온도 분포 · 열변형 ×{sc:.0f} (v2, 3점 V홈)", fontsize=11)
    m_ = plt.cm.ScalarMappable(norm=norm, cmap=cmap)
    fig.colorbar(m_, ax=ax, shrink=0.6, pad=0.12, label="°C")

    # (b) 상면 온도 맵
    ax = fig.add_subplot(1, 3, 2)
    tc = ax.tricontourf(p[0, top] / mm, p[1, top] / mm, T[top], 30, cmap="inferno")
    ax.add_patch(plt.Rectangle((-5, -5), 10, 10, fill=False, ec="w", lw=1.5, ls="--"))
    for yc, _ in HEATERS:
        ax.plot([-X_HEAT / mm, X_HEAT / mm], [yc / mm, yc / mm], color="w", lw=0.8, alpha=0.7)
    for (px, py) in KIN_PTS:
        ax.plot(px / mm, py / mm, "o", color="#7dd3fc", ms=6)
    ax.set_aspect("equal"); ax.grid(False)
    ax.set_title(f"상면 온도: 다이 영역 ΔT {res['dT_die_C']:.2f} °C, 전체 {res['dT_top_C']:.1f} °C", fontsize=11)
    ax.set_xlabel("x [mm]"); ax.set_ylabel("y [mm]")
    fig.colorbar(tc, ax=ax, label="°C")

    # (c) 지지 방식 비교
    ax = fig.add_subplot(1, 3, 3)
    k, c = res["mech"]["kinematic"], res["mech"]["clamp"]
    labels = ["중심 XY 이동\n[µm]", "다이 영역 평면도\n[µm]", "상면 평면도\n[µm]", "응력 99%\n[MPa]"]
    v1 = [c["center_drift_xy_um"], c["flat_die_um"], c["flat_top_um"], c["vm_p99_MPa"]]
    v2 = [k["center_drift_xy_um"], k["flat_die_um"], k["flat_top_um"], k["vm_p99_MPa"]]
    xx = np.arange(4)
    b1 = ax.bar(xx - 0.2, v1, 0.4, color=C_V1, label="한쪽 클램프 (v1 방식)")
    b2 = ax.bar(xx + 0.2, v2, 0.4, color=C_V2, label="3점 V홈 키네마틱 (v2)")
    for bars in (b1, b2):
        for b in bars:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height(), f"{b.get_height():.2f}" if b.get_height() < 10 else f"{b.get_height():.0f}",
                    ha="center", va="bottom", fontsize=8.5)
    ax.set_yscale("log"); ax.set_ylim(0.05, max(v1 + v2) * 40)
    ax.set_xticks(xx); ax.set_xticklabels(labels, fontsize=9)
    ax.legend(fontsize=8.5, loc="upper right")
    ax.set_title("지지 방식에 따른 열변형·응력 (400 °C)", fontsize=11)
    fig.tight_layout()
    fig.savefig(FIG / "fea_block.png")
    plt.close(fig)


# ---------------------------------------------------------------------------
# B. 4040 프레임 3D 보 요소 해석
# ---------------------------------------------------------------------------
E_AL = 69e9
G_AL = 26e9
RHO_AL = 2700.0
# MISUMI 4040(8 시리즈) 단면 성질 근사값 (카탈로그 확인 필요)
A_4040 = 5.6e-4       # m2 (단위질량 약 1.5 kg/m)
I_4040 = 9.9e-8       # m4 (약 9.9 cm4, 양축 동일)
J_4040 = 1.6e-8       # m4 (슬롯 개단면 비틀림 상수, 보수적 가정)
M_HEAD = 1.6          # kg  Z 모듈+NEMA17+로드셀+툴+상판 (상부 지지보 중앙)
FX = FY = 0.36        # 기둥 중심 간격 (외곽 400 mm)
HZ = 0.48             # 상부 링 높이(중심), 프레임 높이 500 mm
RINGS = [0.02, 0.30, 0.48]
X_TOPBEAM = 0.045     # 상부 Z축 지지보 2개 (x = ±45 mm, y 방향)


def frame_model(joint="rigid"):
    """노드·요소 생성. joint='semi' 이면 수평부재 양 끝 15 mm 를 굽힘강성 5 %로 (브래킷 결합 유연성 근사)."""
    nodes, elems = [], []

    def node(x, y, z):
        for i, q in enumerate(nodes):
            if np.allclose(q, (x, y, z), atol=1e-9):
                return i
        nodes.append((x, y, z)); return len(nodes) - 1

    def member(a, b, nseg, horizontal):
        pa, pb = np.array(nodes[a]), np.array(nodes[b])
        Lm = np.linalg.norm(pb - pa)
        if horizontal and joint == "semi":
            c = 0.015 / Lm
            ts = [0, c] + list(np.linspace(c, 1 - c, nseg + 1)[1:-1]) + [1 - c, 1]
            flex = [True] + [False] * (len(ts) - 3) + [True]
        else:
            ts = list(np.linspace(0, 1, nseg + 1)); flex = [False] * nseg
        ids = [a] + [node(*(pa + t * (pb - pa))) for t in ts[1:-1]] + [b]
        for k in range(len(ids) - 1):
            elems.append((ids[k], ids[k + 1], 0.05 if flex[k] else 1.0))
        return ids

    cs = [(-FX / 2, -FY / 2), (FX / 2, -FY / 2), (FX / 2, FY / 2), (-FX / 2, FY / 2)]
    base = [node(x, y, 0.0) for x, y in cs]
    ring_nodes = {z: [node(x, y, z) for x, y in cs] for z in RINGS}
    # 기둥 (0 -> 0.02 -> 0.30 -> 0.48 -> 0.50)
    for k, (x, y) in enumerate(cs):
        chain = [base[k]] + [ring_nodes[z][k] for z in RINGS] + [node(x, y, 0.50)]
        for a, b in zip(chain[:-1], chain[1:]):
            member(a, b, max(2, int(round((nodes[b][2] - nodes[a][2]) / 0.05))), False)
    # 링 (z = 0.02, 0.30, 0.48), 상부 링 y방향 보에는 Z 지지보 연결점 추가
    for z in RINGS:
        r = ring_nodes[z]
        for k in range(4):
            a, b = r[k], r[(k + 1) % 4]
            if z == HZ and k in (0, 2):     # y = ±FY/2 인 x방향 보: x=±45 mm 에 연결점
                xs = sorted([nodes[a][0], -X_TOPBEAM, X_TOPBEAM, nodes[b][0]], reverse=nodes[a][0] > nodes[b][0])
                pts = [a] + [node(xv, nodes[a][1], z) for xv in xs[1:3]] + [b]
                for s, t_ in zip(pts[:-1], pts[1:]):
                    member(s, t_, 3, True)
            else:
                member(a, b, 8, True)
    # 상부 Z축 지지보 2개 (y 방향), 중앙 노드에 헤드 질량, 본딩 반력 작용
    head_nodes = []
    for xv in (-X_TOPBEAM, X_TOPBEAM):
        a, b = node(xv, -FY / 2, HZ), node(xv, FY / 2, HZ)
        ids = member(a, b, 8, True)
        head_nodes.append(node(xv, 0.0, HZ))
    return np.array(nodes), elems, base, head_nodes


def beam_mats(p1, p2, EIfac):
    Lb = np.linalg.norm(p2 - p1)
    EA, EI, GJ = E_AL * A_4040, E_AL * I_4040 * EIfac, G_AL * J_4040 * EIfac
    k = np.zeros((12, 12))
    k[[0, 6], [0, 6]] = EA / Lb; k[0, 6] = k[6, 0] = -EA / Lb
    k[[3, 9], [3, 9]] = GJ / Lb; k[3, 9] = k[9, 3] = -GJ / Lb
    for (v, th, sgn) in [(1, 5, 1), (2, 4, -1)]:
        a = EI / Lb ** 3
        idx = [v, th, v + 6, th + 6]
        kb = a * np.array([[12, 6 * Lb, -12, 6 * Lb], [6 * Lb, 4 * Lb ** 2, -6 * Lb, 2 * Lb ** 2],
                           [-12, -6 * Lb, 12, -6 * Lb], [6 * Lb, 2 * Lb ** 2, -6 * Lb, 4 * Lb ** 2]])
        S = np.diag([1, sgn, 1, sgn])
        kb = S @ kb @ S
        for i in range(4):
            for j in range(4):
                k[idx[i], idx[j]] += kb[i, j]
    mL = RHO_AL * A_4040 * Lb
    mlump = np.zeros(12); mlump[[0, 1, 2, 6, 7, 8]] = mL / 2
    mlump[[3, 4, 5, 9, 10, 11]] = mL * Lb ** 2 / 24 + 1e-9
    # 국부 -> 전역 변환
    ex = (p2 - p1) / Lb
    ref = np.array([0, 0, 1.0]) if abs(ex[2]) < 0.9 else np.array([1.0, 0, 0])
    ey = np.cross(ref, ex); ey /= np.linalg.norm(ey); ez = np.cross(ex, ey)
    R = np.vstack([ex, ey, ez])
    Tm = np.kron(np.eye(4), R)
    return Tm.T @ k @ Tm, mlump


def run_frame(joint="rigid", support="pinned"):
    P, elems, base, head = frame_model(joint)
    n = len(P); ndof = 6 * n
    K = np.zeros((ndof, ndof)); M = np.zeros(ndof)
    for a, b, f in elems:
        ke, me = beam_mats(P[a], P[b], f)
        idx = np.r_[6 * a:6 * a + 6, 6 * b:6 * b + 6]
        K[np.ix_(idx, idx)] += ke; M[idx] += me
    for h in head:
        M[6 * h:6 * h + 3] += M_HEAD / 2
    fixed = []
    for bnode in base:
        fixed += list(range(6 * bnode, 6 * bnode + (3 if support == "pinned" else 6)))
    free = np.setdiff1d(np.arange(ndof), fixed)
    Kf = K[np.ix_(free, free)]
    # 정적: 본딩 50 N 반력이 상부 지지보 중앙을 위로 밀어 올림 (25 N x 2)
    F = np.zeros(ndof)
    for h in head:
        F[6 * h + 2] = 25.0
    u = np.zeros(ndof); u[free] = np.linalg.solve(Kf, F[free])
    dz = np.mean([u[6 * h + 2] for h in head])
    k_frame = 50.0 / dz
    # 모드 해석
    w2, V = eigh(Kf, np.diag(M[free]))
    fr = np.sqrt(np.clip(w2, 0, None)) / (2 * np.pi)
    modes = np.zeros((ndof, 6)); modes[free] = V[:, :6]
    return {"P": P, "elems": elems, "u": u, "modes": modes, "freq": fr[:6], "k_frame": k_frame, "dz_um": dz / 1e-6,
            "mass_kg": float(M[0::6].sum())}


def mode_label(mode, n):
    d = mode.reshape(n, 6)[:, :3]
    s = np.abs(d).sum(axis=0)
    r = mode.reshape(n, 6)[:, 3:].copy()
    ax = "xyz"[int(np.argmax(s))]
    return {"x": "x 방향 좌우 흔들림", "y": "y 방향 앞뒤 흔들림", "z": "상부 지지보 상하 진동"}[ax]


def plot_frame(fr_r, fr_s):
    P, elems = fr_r["P"], fr_r["elems"]
    fig = plt.figure(figsize=(15, 4.8))
    n = len(P)

    def draw(ax, disp, sc, title, color):
        for a, b, _ in elems:
            ax.plot(*np.c_[P[a], P[b]] * 1000, color="#c7ccd6", lw=1.0)
            pa = (P[a] + sc * disp[6 * a:6 * a + 3]) * 1000
            pb = (P[b] + sc * disp[6 * b:6 * b + 3]) * 1000
            ax.plot(*np.c_[pa, pb], color=color, lw=2.0)
        ax.set_box_aspect((1, 1, 1.3)); ax.view_init(22, -55)
        ax.set_xticks([-200, 0, 200]); ax.set_yticks([-200, 0, 200])
        ax.set_xlabel("x [mm]"); ax.set_ylabel("y [mm]"); ax.set_zlabel("z [mm]")
        ax.set_title(title, fontsize=11)

    ax = fig.add_subplot(1, 3, 1, projection="3d")
    u = fr_r["u"]; sc = 0.06 / np.abs(u).max()
    draw(ax, u, sc, f"50 N 본딩 반력: 상부 지지보 {fr_r['dz_um']:.1f} µm 상승\n(변형 ×{sc:.0f}, 프레임 강성 {fr_r['k_frame']/1e6:.1f} N/µm)", C_ERR)
    ax = fig.add_subplot(1, 3, 2, projection="3d")
    md = fr_r["modes"][:, 0]; sc = 0.08 / np.abs(md.reshape(n, 6)[:, :3]).max()
    draw(ax, md, sc, f"1차 모드 {fr_r['freq'][0]:.0f} Hz ({mode_label(md, n)})", C_V2)
    ax = fig.add_subplot(1, 3, 3)
    k = np.arange(1, 7)
    ax.bar(k - 0.2, fr_r["freq"], 0.4, color=C_V2, label="강결합(브래킷 강체)")
    ax.bar(k + 0.2, fr_s["freq"], 0.4, color="#7aa6d8", label="반강결합(결합부 강성 5 %)")
    ax.axhline(12, color=C_ERR, ls="--", lw=1.2, label="환경 진동 12 Hz (팬·바닥)")
    ax.axhline(3.3, color=C_ERR, ls=":", lw=1.2, label="환경 진동 3.3 Hz")
    for kk, f in zip(k, fr_s["freq"]):
        ax.text(kk + 0.2, f, f"{f:.0f}", ha="center", va="bottom", fontsize=8)
    ax.set_yscale("log"); ax.set_ylim(2, max(fr_r["freq"]) * 8)
    ax.set_xlabel("모드 차수"); ax.set_ylabel("고유진동수 [Hz]")
    ax.set_title("프레임 고유진동수 vs 환경 진동", fontsize=11)
    ax.legend(fontsize=8.5, loc="upper left", ncol=2)
    fig.tight_layout()
    fig.savefig(FIG / "fea_frame.png")
    plt.close(fig)


def main():
    m, T, blk = run_block()
    plot_block(m, T, blk)
    fr_r = run_frame("rigid")
    fr_s = run_frame("semi")
    plot_frame(fr_r, fr_s)
    k_v2_spring = 10.0
    k_struct_assumed = 200.0
    kf = fr_s["k_frame"] / 1000          # N/mm (보수적: 반강결합)
    k_eff_old = 1 / (1 / k_v2_spring + 1 / k_struct_assumed)
    k_eff_new = 1 / (1 / k_v2_spring + 1 / k_struct_assumed + 1 / kf)
    out = {
        "block": {k: v for k, v in blk.items() if k != "mech"},
        "block_mech": {s: {k: v for k, v in d.items() if not k.startswith("_")} for s, d in blk["mech"].items()},
        "frame_rigid": {"freq_Hz": [float(f) for f in fr_r["freq"]], "k_frame_N_per_mm": fr_r["k_frame"] / 1000, "dz_um_50N": fr_r["dz_um"]},
        "frame_semi": {"freq_Hz": [float(f) for f in fr_s["freq"]], "k_frame_N_per_mm": fr_s["k_frame"] / 1000, "dz_um_50N": fr_s["dz_um"]},
        "frame_mass_kg": fr_r["mass_kg"],
        "k_eff_v2_old_N_per_mm": k_eff_old, "k_eff_v2_with_frame_N_per_mm": k_eff_new,
        "assumptions": {"A_4040_m2": A_4040, "I_4040_m4": I_4040, "J_4040_m4": J_4040, "M_head_kg": M_HEAD,
                        "E_SUS_400C": E_SUS, "alpha": ALPHA, "k_SUS": K_SUS, "h_top": H_TOP, "h_bot": H_BOT, "G_contact": G_CONTACT},
    }
    (DATA / "fea_results.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
