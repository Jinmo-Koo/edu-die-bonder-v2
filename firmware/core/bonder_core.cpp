// bonder_core.cpp — 상태머신 / PID / 인터락 구현
#include "bonder_core.h"

namespace bonder {

static inline float clampf(float v, float lo, float hi) { return v < lo ? lo : (v > hi ? hi : v); }
static inline float absf(float v) { return v < 0 ? -v : v; }

float Pid::update(float sp, float pv, float ff) {
  const float e = sp - pv;
  if (first_) { prev_ = pv; first_ = false; }
  const float draw = -(pv - prev_) / kDt;
  d_ += (draw - d_) * kDt / (tau_ + kDt);
  prev_ = pv;
  const float u_unsat = ff + kp_ * e + i_ + kd_ * d_;
  const float u = clampf(u_unsat, umin_, umax_);
  // 포화 상태에서 포화를 더 깊게 만드는 방향의 적분은 중단
  const bool saturating = (u != u_unsat) && ((u_unsat > u && e > 0) || (u_unsat < u && e < 0));
  if (!saturating) i_ += ki_ * e * kDt;
  return u;
}

Controller::Controller()
    : stage_pid_(12.0f, 0.05f, 20.0f, 0.0f, 300.0f),
      tool_pid_(6.0f, 0.5f, 0.3f, 0.0f, 150.0f),
      force_pi_(0.8f, 2.0f, 0.0f, -8.0f, 8.0f) {}

const char* Controller::stateName(State s) {
  switch (s) {
    case State::IDLE: return "IDLE";       case State::PREHEAT: return "PREHEAT";
    case State::DISPENSE: return "DISPENSE"; case State::ALIGN: return "ALIGN";
    case State::PICKUP: return "PICKUP";   case State::APPROACH: return "APPROACH";
    case State::PRESS: return "PRESS";     case State::DWELL: return "DWELL";
    case State::RELEASE: return "RELEASE"; case State::COOL: return "COOL";
    case State::DONE: return "DONE";       case State::FAULT: return "FAULT";
  }
  return "?";
}

void Controller::enter(State s) {
  st_ = s;
  t_state_ = 0;
  if (s == State::PRESS) { f_ramp_start_ = 0; force_pi_.reset(); }
}

bool Controller::start() {
  if (st_ != State::IDLE && st_ != State::DONE) return false;
  faults_ = F_NONE;
  picked_ = false;
  stage_pid_.reset(); tool_pid_.reset(); force_pi_.reset();
  tool_sp_ = tool_sp_prev_ = recipe_.stage_temp_c;
  enter(State::PREHEAT);
  return true;
}

void Controller::abort() {
  if (st_ != State::FAULT) enter(State::COOL);   // 히터 OFF + 후퇴 후 냉각
}

uint16_t Controller::checkInterlocks(const Inputs& in) const {
  uint16_t f = F_NONE;
  if (in.estop) f |= F_ESTOP;
  if (in.door_open && st_ != State::IDLE && st_ != State::DONE) f |= F_DOOR_OPEN;
  auto bad_tc = [&](float t) { return t < lim_.tc_min_c || t > lim_.tc_max_c || t != t; };  // NaN 포함
  if (bad_tc(in.stage_temp_c) || bad_tc(in.tool_temp_c)) f |= F_TC_OPEN;
  else if (in.stage_temp_c > lim_.temp_max_c || in.tool_temp_c > lim_.temp_max_c) f |= F_OVER_TEMP;
  if (in.force_n > lim_.force_max_n) f |= F_OVERLOAD;
  if (in.stage_body_c > lim_.stage_body_max_c) f |= F_STAGE_HOT;
  if (picked_ && st_ == State::APPROACH && in.vacuum_kpa < lim_.vacuum_min_kpa) f |= F_VACUUM_LOST;  // 다이 낙하
  if (t_no_host_ > lim_.watchdog_s && st_ != State::IDLE && st_ != State::DONE) f |= F_WATCHDOG;
  return f;
}

bool Controller::resetFault() {
  if (st_ != State::FAULT) return false;
  if (faults_ & (F_ESTOP | F_DOOR_OPEN | F_TC_OPEN | F_STAGE_HOT)) return false;  // 원인 잔존 확인은 tick에서 갱신
  faults_ = F_NONE;
  enter(State::IDLE);
  return true;
}

void Controller::safeOutputs(Outputs& out, const Inputs& in) {
  out.stage_heater_w = 0;
  out.tool_heater_w = 0;
  out.dispense_on = false;
  out.cool_air_on = true;
  // 하중이 걸려 있으면 천천히 후퇴, 아니면 정지 (E-stop 시에는 모터 전원 차단 = 0)
  out.z_vel_mm_s = (in.force_n > 0.2f && !in.estop) ? -1.0f : 0.0f;
  out.vacuum_on = false;
  out.buzzer = true;
}

void Controller::tick(const Inputs& in, Outputs& out) {
  t_state_ += kDt;
  t_no_host_ = in.host_alive ? 0.0f : t_no_host_ + kDt;
  out = Outputs{};

  // ---- 1. 인터락 (최우선) ----
  const uint16_t f = checkInterlocks(in);
  if (st_ == State::FAULT) {
    // 해소되지 않은 원인만 남기고 갱신 (래치 유지: OVERLOAD/VACUUM/TIMEOUT 등은 reset 필요)
    const uint16_t live_mask = F_ESTOP | F_DOOR_OPEN | F_TC_OPEN | F_STAGE_HOT;
    faults_ = (faults_ & ~live_mask) | (f & live_mask);
    safeOutputs(out, in);
    return;
  }
  if (f != F_NONE && st_ != State::IDLE) {
    faults_ |= f;
    enter(State::FAULT);
    safeOutputs(out, in);
    return;
  }

  // ---- 2. 온도 제어 (IDLE/DONE 제외 상시) ----
  const bool heating = st_ != State::IDLE && st_ != State::DONE && st_ != State::COOL;
  if (heating) {
    out.stage_heater_w = stage_pid_.update(recipe_.stage_temp_c, in.stage_temp_c, 0.078f * (recipe_.stage_temp_c - 25.0f));
    // 툴: 열용량(5.9 J/K) x 램프속도 + 정상 손실 피드포워드 -> 램프 추종 지연/오버슈트 제거
    const float ramp_cps = (tool_sp_ - tool_sp_prev_) / kDt;
    tool_sp_prev_ = tool_sp_;
    out.tool_heater_w = tool_pid_.update(tool_sp_, in.tool_temp_c, 5.9f * ramp_cps + 0.075f * (tool_sp_ - 25.0f));
  }

  // ---- 3. 시퀀스 ----
  float z_ff = 0, f_meas = in.force_n;
  switch (st_) {
    case State::IDLE:
    case State::DONE:
      break;
    case State::PREHEAT:   // 기판/툴 150 °C 예열
      tool_sp_ = recipe_.stage_temp_c;
      if (absf(in.stage_temp_c - recipe_.stage_temp_c) < 2.0f && absf(in.tool_temp_c - tool_sp_) < 2.0f && t_state_ > 1.0f)
        enter(State::DISPENSE);
      else if (t_state_ > lim_.heat_timeout_s) { faults_ |= F_HEAT_TIMEOUT; enter(State::FAULT); }
      break;
    case State::DISPENSE:
      out.dispense_on = t_state_ < recipe_.dispense_s;
      if (t_state_ >= recipe_.dispense_s + 0.5f) enter(State::ALIGN);
      break;
    case State::ALIGN:     // 호스트 비전 루프가 XYθ 보정 완료를 알려줄 때까지 대기
      if (in.align_ok) enter(State::PICKUP);
      break;
    case State::PICKUP:
      out.vacuum_on = true;
      if (in.vacuum_kpa >= lim_.vacuum_min_kpa && t_state_ > 0.3f) { picked_ = true; enter(State::APPROACH); }
      else if (t_state_ > 3.0f) { faults_ |= F_VACUUM_LOST; enter(State::FAULT); }
      break;
    case State::APPROACH:
      out.vacuum_on = true;
      out.z_vel_mm_s = 0.2f;   // 저속 탐색 (고속 접근 구간은 위치제어로 생략)
      if (f_meas > lim_.contact_n) enter(State::PRESS);
      else if (t_state_ > lim_.contact_timeout_s) { faults_ |= F_CONTACT_TIMEOUT; enter(State::FAULT); }
      break;
    case State::PRESS:
    case State::DWELL: {
      out.vacuum_on = false;   // 접촉 후 진공 해제 (다이 위치 고정은 하중으로)
      const float k_eff = 9.52f; // N/mm (스프링 10 N/mm + 구조 200 N/mm 직렬)
      if (st_ == State::PRESS) {
        f_sp_ = recipe_.force_n * clampf(t_state_ / recipe_.force_ramp_s, 0.0f, 1.0f);
        z_ff = (t_state_ < recipe_.force_ramp_s) ? (recipe_.force_n / recipe_.force_ramp_s) / k_eff : 0.0f;
        if (t_state_ >= recipe_.force_ramp_s + 0.3f) { enter(State::DWELL); }
      } else {
        f_sp_ = recipe_.force_n;
        // dwell 중 툴 펄스 가열: 150 -> 400 °C 램프 후 유지
        tool_sp_ = clampf(recipe_.stage_temp_c + recipe_.tool_ramp_cps * t_state_, 0.0f, recipe_.tool_temp_c);
        if (t_state_ >= recipe_.dwell_s) enter(State::RELEASE);
      }
      out.z_vel_mm_s = force_pi_.update(f_sp_, f_meas, z_ff);
      break;
    }
    case State::RELEASE:
      f_sp_ = recipe_.force_n * clampf(1.0f - t_state_ / 1.0f, 0.0f, 1.0f);
      out.z_vel_mm_s = force_pi_.update(f_sp_, f_meas, t_state_ < 1.0f ? -(recipe_.force_n / 1.0f) / 9.52f : -1.0f);
      tool_sp_ = recipe_.cool_to_c;
      if (t_state_ > 1.0f && f_meas < 0.2f) enter(State::COOL);
      break;
    case State::COOL:
      out.cool_air_on = true;
      out.z_vel_mm_s = t_state_ < 2.0f ? -2.0f : 0.0f;   // 2 mm 후퇴
      if (in.tool_temp_c <= recipe_.cool_to_c && t_state_ > 2.0f) enter(State::DONE);
      break;
    case State::FAULT:
      break;
  }
}

}  // namespace bonder
