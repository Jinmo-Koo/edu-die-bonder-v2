// sim_host.cpp — 펌웨어 제어 코어를 가상 장비(플랜트 모델)에 연결한 HIL 대체 시험 (Software-in-the-Loop)
//
// 빌드:  g++ -std=c++17 -O2 -I../core ../core/bonder_core.cpp sim_host.cpp -o sim_host
// 실행:  ./sim_host <scenario> <out.csv>
//   scenario: normal | tc_open | overload | vacuum_lost | estop | door | heater_fail
// 각 시나리오에 대해 기대 동작(정상 완료 또는 해당 FAULT 래치 + 히터 OFF)을 assert 로 검증한다.
#include <cmath>
#include <cstdio>
#include <cstring>
#include <random>
#include <string>
#include "bonder_core.h"

using namespace bonder;

struct Plant {
  // 열 (thermal.py v2 모델과 동일 파라미터)
  double Ts = 25, Tp = 25, Tb = 25;  // 하부 블록, 냉각판, 정밀 스테이지
  double Tt = 25;                    // 상부 툴
  // 기계
  double z = -1.0;                   // 접촉면 기준 Z [mm] (+ 하강)
  double v = 0;
  double vac = 0;                    // 진공 [kPa]
  bool die_on_tool = false;
  bool heater_broken = false;
  double extra_force = 0;            // 과부하 시나리오용 이물/간섭
  std::mt19937 rng{7};
  std::normal_distribution<double> n01{0.0, 1.0};

  static double rad(double eps, double A, double T, double Ta = 25) {
    const double s = 5.670374e-8, K = 273.15;
    return eps * s * A * (std::pow(T + K, 4) - std::pow(Ta + K, 4));
  }
  void step(const Outputs& o, double dt) {
    double Ps = heater_broken ? 0 : o.stage_heater_w, Pt = heater_broken ? 0 : o.tool_heater_w;
    // 하부 스테이지 3절점
    double Cb = 63.2, Cp = 79.4, Cst = 1080;
    double qloss = 10 * 0.0032 * (Ts - 25) + rad(0.3, 0.0032, Ts);
    double qdown = 0.01257 * (Ts - Tp) + rad(0.1, 0.0016, Ts, Tp);
    double qpa = 1.2 * (Tp - 25), qps = 0.6 * (Tp - Tb), qsa = 0.48 * (Tb - 25);
    Ts += dt * (Ps - qloss - qdown) / Cb;
    Tp += dt * (qdown - qpa - qps) / Cp;
    Tb += dt * (qps - qsa) / Cst;
    // 툴
    double h = o.cool_air_on ? 180 : 10, At = 0.0007;
    double qt = h * At * (Tt - 25) + rad(0.3, At, Tt) + 0.05 * (Tt - 25);
    Tt += dt * (Pt - qt) / 5.925;
    // Z (속도 1차 지연 5 ms, 0.3125 µm 양자화는 생략: 1 ms 적분)
    v += (o.z_vel_mm_s - v) * dt / 0.005;
    z += v * dt;
    // 진공
    double target = (o.vacuum_on && die_on_tool) ? 70 : (o.vacuum_on ? 8 : 0);
    vac += (target - vac) * dt / 0.1;
  }
  double force(double t) {
    double growth = 17.3e-6 * 15.0 * (Tt - 150);  // 툴 열팽창 [mm]
    double pen = z + growth;
    double ripple = 0.010 * std::sin(2 * M_PI * 12 * t) + 0.006 * std::sin(2 * M_PI * 3.3 * t + 1);
    double F = pen > 0 ? 9.524 * (pen + ripple) : 0.0;
    return std::max(F, 0.0) + extra_force;
  }
};

int main(int argc, char** argv) {
  std::string sc = argc > 1 ? argv[1] : "normal";
  const char* path = argc > 2 ? argv[2] : "run.csv";
  FILE* fp = std::fopen(path, "w");
  std::fprintf(fp, "t,state,faults,stage_T,tool_T,tool_sp,stage_body_T,force,force_sp,z,vac,stage_W,tool_W,z_vel,vacuum_on,dispense_on,cool_on,align_err_um\n");

  Plant P;
  P.Ts = 25; P.Tt = 25;
  Controller C;
  Recipe r; C.setRecipe(r);
  C.start();
  Inputs in; Outputs out;
  const double dt_plant = 0.001;
  double t = 0, align_err = 48.0;  // 비전 정렬 잔차 (호스트 vision 모듈 결과를 단순화: 반복마다 1/12)
  double t_align = 0;
  bool fault_injected = false;
  int k = 0;
  const double T_END = 400;
  while (t < T_END) {
    // ----- 센서 -----
    in.stage_temp_c = (float)(P.Ts + 0.3 * P.n01(P.rng));
    in.tool_temp_c = (float)(P.Tt + 0.3 * P.n01(P.rng));
    in.stage_body_c = (float)P.Tb;
    in.force_n = (float)(P.force(t) + 0.08 * P.n01(P.rng));
    in.vacuum_kpa = (float)P.vac;
    in.host_alive = true;
    // 비전 정렬: ALIGN 상태에서 0.5 s마다 측정->보정
    if (C.state() == State::ALIGN) {
      t_align += 0.01;
      if (t_align > 0.5) { t_align = 0; align_err = std::max(0.3, align_err / 12.0 + 0.1 * std::fabs(P.n01(P.rng))); }
      in.align_ok = align_err < 1.0;
    } else in.align_ok = false;
    if (C.state() == State::PICKUP && out.vacuum_on) P.die_on_tool = true;

    // ----- 고장 주입 -----
    const char* st = Controller::stateName(C.state());
    if (!fault_injected) {
      if (sc == "tc_open" && C.state() == State::DWELL && C.stateTime() > 3) { fault_injected = true; }
      if (sc == "overload" && C.state() == State::DWELL && C.stateTime() > 2) { fault_injected = true; P.extra_force = 15; }
      if (sc == "vacuum_lost" && C.state() == State::APPROACH && C.stateTime() > 0.5) { fault_injected = true; P.die_on_tool = false; }
      if (sc == "estop" && C.state() == State::PRESS && C.stateTime() > 0.5) { fault_injected = true; }
      if (sc == "door" && C.state() == State::ALIGN) { fault_injected = true; }
      if (sc == "heater_fail" && t > 1.0) { fault_injected = true; P.heater_broken = true; }
    }
    if (fault_injected && sc == "tc_open") in.tool_temp_c = 1372.0f;  // 단선 시 MAX/AD8495 포화값
    if (fault_injected && sc == "estop") in.estop = true;
    if (fault_injected && sc == "door") in.door_open = true;
    if (sc == "overload" && fault_injected && C.state() == State::DWELL) P.z += 0.0;   // 간섭물에 의해 하중 급증

    C.tick(in, out);
    for (int j = 0; j < 10; ++j) P.step(out, dt_plant);   // 10 ms 동안 플랜트 적분
    if (k % 5 == 0)
      std::fprintf(fp, "%.2f,%s,%u,%.2f,%.2f,%.1f,%.2f,%.3f,%.2f,%.4f,%.1f,%.1f,%.1f,%.3f,%d,%d,%d,%.2f\n", t, st, C.faults(), P.Ts, P.Tt,
                   C.toolSetpoint(), P.Tb, P.force(t), C.forceSetpoint(), P.z, P.vac, out.stage_heater_w, out.tool_heater_w, out.z_vel_mm_s,
                   out.vacuum_on, out.dispense_on, out.cool_air_on, align_err);
    t += 0.01; ++k;
    if (C.state() == State::DONE) break;
    if (C.state() == State::FAULT && C.stateTime() > 3.0) break;
  }
  std::fclose(fp);

  // ----- 기대 동작 검증 -----
  auto expect = [&](bool ok, const char* msg) {
    std::printf("[%s] %-12s %s\n", ok ? "PASS" : "FAIL", sc.c_str(), msg);
    return ok ? 0 : 1;
  };
  int fails = 0;
  const uint16_t f = C.faults();
  if (sc == "normal") fails += expect(C.state() == State::DONE && f == 0, "시퀀스 정상 완료 (PREHEAT→...→DONE)");
  else {
    uint16_t want = sc == "tc_open" ? F_TC_OPEN : sc == "overload" ? F_OVERLOAD : sc == "vacuum_lost" ? F_VACUUM_LOST
                  : sc == "estop" ? F_ESTOP : sc == "door" ? F_DOOR_OPEN : F_HEAT_TIMEOUT;
    fails += expect(C.state() == State::FAULT && (f & want), "해당 FAULT 래치");
    fails += expect(out.stage_heater_w == 0 && out.tool_heater_w == 0, "히터 출력 즉시 0 W");
    fails += expect(!out.dispense_on && !out.vacuum_on, "디스펜서/진공 OFF");
  }
  std::printf("       end t=%.2f s, state=%s, faults=0x%03X, stage=%.1f C, tool=%.1f C\n", t, Controller::stateName(C.state()), f, P.Ts, P.Tt);
  return fails;
}
