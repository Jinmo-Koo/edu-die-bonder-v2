// bonder_core.h — 교육용 다이본더 v2 제어 코어 (하드웨어 독립, 호스트 단위시험 가능)
//
// 10 ms 주기 tick()에서 다음을 수행한다.
//   1) 센서 입력 검증(열전대 단선, 로드셀 범위, 진공, 도어, 비상정지, 통신 워치독)
//   2) 본딩 시퀀스 상태머신 진행
//   3) 온도 PID(하부 스테이지, 상부 툴) + 하중 PI(Z축 속도 지령) 계산
//   4) 인터락 발생 시 히터 OFF, Z 정지/후퇴, FAULT 래치 (리셋 명령 전까지 유지)
#pragma once
#include <stdint.h>

namespace bonder {

constexpr float kDt = 0.010f;  // 제어 주기 [s]

enum class State : uint8_t {
  IDLE, PREHEAT, DISPENSE, ALIGN, PICKUP, APPROACH, PRESS, DWELL, RELEASE, COOL, DONE, FAULT
};

enum Fault : uint16_t {
  F_NONE        = 0,
  F_ESTOP       = 1 << 0,
  F_DOOR_OPEN   = 1 << 1,
  F_TC_OPEN     = 1 << 2,   // 열전대 단선/범위 이탈
  F_OVER_TEMP   = 1 << 3,   // 소프트 상한 초과 (하드웨어 서모스탯은 별도)
  F_OVERLOAD    = 1 << 4,   // 하중 상한 초과
  F_VACUUM_LOST = 1 << 5,   // 픽업 후 진공 상실 (다이 낙하)
  F_HEAT_TIMEOUT= 1 << 6,   // 승온 시간 초과 (히터/SSR 고장 추정)
  F_CONTACT_TIMEOUT = 1 << 7, // 접근 중 접촉 미검출
  F_WATCHDOG    = 1 << 8,   // 호스트 통신 끊김
  F_STAGE_HOT   = 1 << 9,   // 정밀 스테이지 과열
};

struct Recipe {
  float stage_temp_c   = 150.0f;  // 하부 기판 예열 온도
  float tool_temp_c    = 400.0f;  // 상부 툴 본딩 온도
  float tool_ramp_cps  = 20.0f;   // 툴 승온 속도 [°C/s]
  float force_n        = 50.0f;   // 본딩 하중
  float force_ramp_s   = 1.0f;
  float dwell_s        = 16.0f;  // 툴 램프(12.5 s) + 400 °C 유지 3.5 s
  float dispense_s     = 0.8f;    // 디스펜서 토출 시간 (도포량)
  float cool_to_c      = 150.0f;
};

struct Limits {
  float temp_max_c       = 430.0f;
  float tc_min_c         = -20.0f;
  float tc_max_c         = 600.0f;   // 이를 넘으면 단선(오픈) 판정
  float force_max_n      = 60.0f;
  float stage_body_max_c = 45.0f;
  float vacuum_min_kpa   = 40.0f;    // 흡착 판정 최소 진공도 (게이지압 절댓값)
  float heat_timeout_s   = 240.0f;
  float contact_timeout_s= 15.0f;
  float contact_n        = 0.5f;
  float watchdog_s       = 1.0f;
};

struct Inputs {           // 매 tick 갱신되는 센서/스위치 값
  float stage_temp_c = 25, tool_temp_c = 25, stage_body_c = 25;
  float force_n = 0;
  float vacuum_kpa = 0;
  bool estop = false, door_open = false;
  bool align_ok = false;   // 비전 정렬 완료 (호스트가 Δ < 1 µm, Δθ 판정 후 송신)
  bool host_alive = true;  // 호스트 하트비트 수신
};

struct Outputs {
  float stage_heater_w = 0, tool_heater_w = 0;  // 히터 출력 지령 (SSR 시분할 듀티로 변환)
  float z_vel_mm_s = 0;                         // Z 속도 지령 (+: 하강)
  bool vacuum_on = false, dispense_on = false, cool_air_on = false;
  bool buzzer = false;
};

class Pid {
 public:
  Pid(float kp, float ki, float kd, float umin, float umax, float tau_d = 0.5f)
      : kp_(kp), ki_(ki), kd_(kd), umin_(umin), umax_(umax), tau_(tau_d) {}
  void reset() { i_ = 0; d_ = 0; first_ = true; }
  // 측정값 미분 + 조건부 적분(anti-windup) + 피드포워드
  float update(float sp, float pv, float ff = 0.0f);
 private:
  float kp_, ki_, kd_, umin_, umax_, tau_;
  float i_ = 0, d_ = 0, prev_ = 0;
  bool first_ = true;
};

class Controller {
 public:
  Controller();
  void setRecipe(const Recipe& r) { recipe_ = r; }
  const Recipe& recipe() const { return recipe_; }
  void setLimits(const Limits& l) { lim_ = l; }

  bool start();              // IDLE에서만 허용
  void abort();              // 사용자 중단 -> 안전 정지 후 IDLE
  bool resetFault();         // 원인 해소된 경우에만 IDLE 복귀
  void tick(const Inputs& in, Outputs& out);

  State state() const { return st_; }
  uint16_t faults() const { return faults_; }
  float stateTime() const { return t_state_; }
  float forceSetpoint() const { return f_sp_; }
  float toolSetpoint() const { return tool_sp_; }
  static const char* stateName(State s);

 private:
  void enter(State s);
  uint16_t checkInterlocks(const Inputs& in) const;
  void safeOutputs(Outputs& out, const Inputs& in);

  Recipe recipe_;
  Limits lim_;
  State st_ = State::IDLE;
  uint16_t faults_ = F_NONE;
  float t_state_ = 0, t_no_host_ = 0;
  float f_sp_ = 0, tool_sp_ = 25, f_ramp_start_ = 0, tool_sp_prev_ = 25;
  bool picked_ = false;
  Pid stage_pid_, tool_pid_, force_pi_;
};

}  // namespace bonder
