// edu_die_bonder.ino — 교육용 다이본더 v2 메인 펌웨어 (ESP32-S3 DevKit 기준)
//
// 제어 로직은 core/bonder_core.* (호스트에서 SIL 시험 완료). 이 파일은 하드웨어 I/O만 담당한다.
//   - 하부/상부 열전대 : K-type -> AD8495 (5 mV/°C) -> ADS1115 (860 SPS, I2C 0x48) CH0/CH1
//   - 스테이지 본체 온도: NTC 10k -> ADS1115 CH2
//   - 로드셀 UMM1     : NAU7802 (24bit, 320 SPS, I2C 0x2A)
//   - 진공 센서       : 아날로그 압력센서(0.5~4.5 V) -> ADS1115 CH3
//   - Z축             : NEMA17 + TMC2209 (STEP/DIR, 1/16), 리드 1 mm 볼스크류 -> 0.3125 µm/µstep
//   - 히터            : SSR 2채널 (하부 300 W, 상부 150 W), 1 s 주기 시분할 듀티
//   - 진공/디스펜서/공랭 : 솔레노이드 밸브 3채널 (MOSFET)
//   - 비상정지        : NC 접점, 하드웨어 경로로 SSR/모터 전원 직접 차단 + GPIO 입력으로 상태 감시
//   - 도어 스위치     : 아크릴 커버 마이크로스위치 (NC)
//   - 하드웨어 서모스탯: 450 °C 바이메탈 -> SSR 입력 직렬 (소프트웨어와 독립된 2중 보호)
//
// 시리얼 프로토콜 (115200 bps, 줄 단위 ASCII)
//   호스트 -> 장비 : "HB" (하트비트, 0.2 s), "START", "ABORT", "RESET", "ALIGN_OK",
//                    "SET force=50 dwell=16 tool=400 stage=150 disp=0.8"
//   장비 -> 호스트 : "T,<t>,<state>,<faults>,<stageT>,<toolT>,<bodyT>,<force>,<forceSp>,<vac>" (20 Hz)
#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_ADS1X15.h>
#include <Adafruit_NAU7802.h>
#include "bonder_core.h"   // Arduino IDE: firmware/core/bonder_core.* 를 이 스케치 폴더에 복사 후 빌드

using namespace bonder;

// ---------------- 핀 맵 ----------------
constexpr int PIN_STEP = 4, PIN_DIR = 5, PIN_EN = 6;
constexpr int PIN_SSR_STAGE = 7, PIN_SSR_TOOL = 15;
constexpr int PIN_VAC = 16, PIN_DISP = 17, PIN_AIR = 18, PIN_BUZZ = 8;
constexpr int PIN_ESTOP = 9, PIN_DOOR = 10;

constexpr float STEP_MM = 1.0f / (200 * 16);   // 0.3125 µm
constexpr float STAGE_P_MAX = 300.0f, TOOL_P_MAX = 150.0f;

Adafruit_ADS1115 ads;
Adafruit_NAU7802 nau;
Controller ctl;
Inputs in;
Outputs out;

hw_timer_t* stepTimer = nullptr;
volatile float zVel = 0;            // mm/s
volatile int32_t zSteps = 0;

// 스텝 펄스 생성: 20 kHz 타이머에서 위상 누산 (최대 6.25 mm/s)
void IRAM_ATTR onStepTimer() {
  static float acc = 0;
  acc += zVel / STEP_MM / 20000.0f;
  if (acc >= 1.0f || acc <= -1.0f) {
    const bool down = acc > 0;
    digitalWrite(PIN_DIR, down);
    digitalWrite(PIN_STEP, HIGH);
    zSteps += down ? 1 : -1;
    acc += down ? -1.0f : 1.0f;
    digitalWrite(PIN_STEP, LOW);
  }
}

float tcFromCounts(int16_t c) {        // AD8495: Vout = 1.25 V + 5 mV/°C (기준 보정 포함)
  const float v = ads.computeVolts(c);
  return (v - 1.25f) / 0.005f;
}
float ntcFromCounts(int16_t c) {
  const float v = ads.computeVolts(c), r = 10000.0f * v / (3.3f - v);
  return 1.0f / (logf(r / 10000.0f) / 3950.0f + 1.0f / 298.15f) - 273.15f;
}

float loadOffset = 0, loadGain = 1.0f / 16800.0f;   // 교정 하중추(10/20/50 N)로 2점 이상 교정 후 저장
float readForce() {
  static float last = 0;
  if (nau.available()) last = (nau.read() - loadOffset) * loadGain;
  return last;
}

// SSR 시분할 (1 s 창) — 제로크로스 SSR 사용, 10 ms 해상도
void driveSSR(int pin, float watts, float pmax, uint32_t nowMs) {
  const float duty = constrain(watts / pmax, 0.0f, 1.0f);
  digitalWrite(pin, (nowMs % 1000) < (uint32_t)(duty * 1000.0f) ? HIGH : LOW);
}

uint32_t lastHb = 0;
String line;

void handleCommand(const String& c) {
  if (c == "HB") lastHb = millis();
  else if (c == "START") ctl.start();
  else if (c == "ABORT") ctl.abort();
  else if (c == "RESET") ctl.resetFault();
  else if (c == "ALIGN_OK") in.align_ok = true;
  else if (c.startsWith("SET")) {
    Recipe r = ctl.recipe();
    auto get = [&](const char* key, float& dst) {
      int i = c.indexOf(key);
      if (i >= 0) dst = c.substring(i + strlen(key)).toFloat();
    };
    get("force=", r.force_n); get("dwell=", r.dwell_s); get("tool=", r.tool_temp_c);
    get("stage=", r.stage_temp_c); get("disp=", r.dispense_s);
    r.force_n = constrain(r.force_n, 1.0f, 55.0f);           // 레시피 입력 범위 제한 (교육용 안전)
    r.tool_temp_c = constrain(r.tool_temp_c, 25.0f, 410.0f);
    ctl.setRecipe(r);
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_STEP, OUTPUT); pinMode(PIN_DIR, OUTPUT); pinMode(PIN_EN, OUTPUT);
  for (int p : {PIN_SSR_STAGE, PIN_SSR_TOOL, PIN_VAC, PIN_DISP, PIN_AIR, PIN_BUZZ}) { pinMode(p, OUTPUT); digitalWrite(p, LOW); }
  pinMode(PIN_ESTOP, INPUT_PULLUP); pinMode(PIN_DOOR, INPUT_PULLUP);
  Wire.begin(); Wire.setClock(400000);
  ads.setGain(GAIN_ONE); ads.setDataRate(RATE_ADS1115_860SPS); ads.begin(0x48);
  nau.begin(); nau.setLDO(NAU7802_3V0); nau.setGain(NAU7802_GAIN_128); nau.setRate(NAU7802_RATE_320SPS);
  stepTimer = timerBegin(1000000);
  timerAttachInterrupt(stepTimer, &onStepTimer);
  timerAlarm(stepTimer, 50, true, 0);   // 20 kHz
  digitalWrite(PIN_EN, LOW);
  lastHb = millis();
}

void loop() {
  static uint32_t next = millis();
  static uint32_t tlm = 0;
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\n') { line.trim(); handleCommand(line); line = ""; } else line += ch;
  }
  const uint32_t now = millis();
  if ((int32_t)(now - next) < 0) return;
  next += 10;   // 10 ms 고정 주기

  // ---- 입력 ----
  in.stage_temp_c = tcFromCounts(ads.readADC_SingleEnded(0));
  in.tool_temp_c  = tcFromCounts(ads.readADC_SingleEnded(1));
  in.stage_body_c = ntcFromCounts(ads.readADC_SingleEnded(2));
  in.vacuum_kpa   = (ads.computeVolts(ads.readADC_SingleEnded(3)) - 0.5f) / 4.0f * 101.3f;
  in.force_n      = readForce();
  in.estop        = digitalRead(PIN_ESTOP) == HIGH;   // NC 접점 개방 = 비상정지
  in.door_open    = digitalRead(PIN_DOOR) == HIGH;
  in.host_alive   = (now - lastHb) < 300;

  // ---- 제어 ----
  ctl.tick(in, out);
  in.align_ok = false;   // 1회성 플래그

  // ---- 출력 ----
  zVel = out.z_vel_mm_s;
  driveSSR(PIN_SSR_STAGE, out.stage_heater_w, STAGE_P_MAX, now);
  driveSSR(PIN_SSR_TOOL, out.tool_heater_w, TOOL_P_MAX, now);
  digitalWrite(PIN_VAC, out.vacuum_on);
  digitalWrite(PIN_DISP, out.dispense_on);
  digitalWrite(PIN_AIR, out.cool_air_on);
  digitalWrite(PIN_BUZZ, out.buzzer);

  if (now - tlm >= 50) {
    tlm = now;
    Serial.printf("T,%lu,%s,%u,%.1f,%.1f,%.1f,%.2f,%.2f,%.1f\n", (unsigned long)now, Controller::stateName(ctl.state()), ctl.faults(),
                  in.stage_temp_c, in.tool_temp_c, in.stage_body_c, in.force_n, ctl.forceSetpoint(), in.vacuum_kpa);
  }
}
