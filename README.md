# 교육용 다이본더 v2 (Educational Die Bonder v2)

> UNIST 첨단 반도체 패키징 PBL 기말 과제: 중간고사 **수동 다이본더 프로토타입(v1)**의 한계를 넘어서도록
> 장비를 고도화하고(Improvement), 기술 보고서(Report)와 시뮬레이션 시연 영상(Demo)을 함께 정리했습니다.
> 작성: 20251016 구진모

**▶ 3D 조작 시뮬레이터 바로 실행 (설치 불필요): https://jinmo-koo.github.io/edu-die-bonder-v2/web/**  
**▶ 기능 시연 영상 (54초, 음성): [media/sim3d_demo/sim3d_demo_54s_voice.mp4](media/sim3d_demo/sim3d_demo_54s_voice.mp4)**

<p align="center"><img src="docs/figures/force_control.png" width="85%"></p>

## 1. 한눈에 보기: v1 → v2

| 구분 | v1 (중간 설계) | v2 (기말 고도화) | 근거 |
|---|---|---|---|
| 하부 가열 | SUS316 60×60×20, 100 W 1개, 단열판 직결 | SUS304 40×40×10, 150 W×2, ZrO₂ 스탠드오프 + 공랭 냉각판 | `sim/thermal.py` |
| 400 °C 도달 | 약 43분 (기준 손실) / **고손실 시 276 °C에서 멈춤** | **1.4분** (최대 출력), PID 램프 시 오버슈트 1.8 °C | 〃 |
| 정밀 스테이지 온도 | 90분 후 71 °C (정밀도 저하 위험) | 30분 후 26.8 °C | 〃 |
| 상부 툴 | 무가열 금속 팁 | 150 W 펄스 가열 툴(20 °C/s), 공랭 급냉 400→150 °C 36 s | 〃 |
| Z축 / 하중 | 수동 LV-143, 강성 직결, 작업자가 표시기를 보며 조작 | NEMA17 + 볼스크루(0.3125 µm/step) + 10 N/mm 스프링 + **10 ms 힘 PI 제어** | `sim/force.py` |
| 하중 오차 (30회 RMS) | **2.14 N**, 피크 66 N | **0.09 N**, 피크 50.3 N, ±1 N 유지율 100 % | 〃 |
| 비전 광학 | 25 mm 렌즈, 10.5 µm/px | 2× 텔레센트릭 + 동축조명, 1.73 µm/px | `sim/vision.py` |
| ±1 µm 정렬 달성률 (30회) | 77 % (최대 1.56 µm) | **100 %** (최대 0.57 µm, 3σ 0.71 µm) | 〃 |
| 3D FEA (블록 400 °C) | 한쪽 클램프: 중심 이동 122 µm | 3점 V홈: **0.9 µm**, 열응력 17 MPa (항복의 1/7) | `sim/fea3d.py` |
| 3D FEA (프레임) | - | 1차 고유진동수 59~112 Hz (환경 12 Hz의 4.9배 이상), 50 N 반력 변형 ≤ 10.5 µm | 〃 |
| 제어/전장 | 결선·제어 루프 미구현 | ESP32-S3 10 ms 고정주기, 상태머신 12단계, 인터락 10종 | `firmware/` |
| 에러 처리 | 없음 | SIL 고장 주입 **7/7 PASS** (단선·과부하·진공상실·E-stop·도어·히터고장) | `firmware/test/` |
| 풋프린트 | 400×400×500 mm 프레임 | 동일 프레임 + 측면 제어함 150 mm → 550×400 mm (≤600 mm) | CAD |

> **모든 성능 수치는 물리 모델 기반 시뮬레이션 결과입니다.** 실물 제작 후 실측 검증이 필요하며, 모델의 가정은 각 스크립트 상단과 보고서 7장에 명시했습니다.

## 2. 저장소 구조

```
edu-die-bonder-v2/
├── sim/                 # 공학 해석 (Python)
│   ├── thermal.py       #  집중용량 열모델 + PID + 2D 유한차분 단면 해석 + 열팽창
│   ├── force.py         #  Z축/스프링/로드셀 하중 제어 (수동 vs 폐루프, 30회 몬테카를로)
│   ├── vision.py        #  피듀셜 NCC 검출 · 서브픽셀 · 아핀 캘리브레이션 · 폐루프 정렬
│   └── fea3d.py         #  3D FEA: 가열 블록 열-구조 연성(육면체 요소) + 4040 프레임 보 해석(진동·강성)
├── firmware/
│   ├── core/            #  하드웨어 독립 제어 코어 (C++): 상태머신 · PID · 인터락
│   ├── edu_die_bonder/  #  ESP32-S3 Arduino 스케치 (센서/액추에이터 I/O, 시리얼 프로토콜)
│   └── test/sim_host.cpp#  가상 장비에 코어를 연결한 SIL 시험 7종
├── media/               #  시연 영상 생성(make_video.py), 나레이션 원고/합성(add_narration.py)
│   └── sim3d_demo/      #  3D 시뮬레이터 실제 조작 녹화 54초 + 대본·시간표·자막
├── docs/
│   ├── TROUBLESHOOTING.md  # 트러블슈팅 로그 (문제 → 원인 → 해결 → 정량 효과)
│   ├── BOM.md              # v2 부품표
│   ├── issues/             # GitHub Issues 등록용 원문
│   ├── figures/            # 해석 결과 그림 (sim/: 3D 시뮬레이터 화면)
│   └── report/             # 기말 보고서 · 발표 PPT
├── web/
│   ├── src/simulator.html  # 3D 조작 시뮬레이터 소스
│   ├── vendor/three.min.js # three.js r128 (MIT)
│   └── index.html          # 빌드 결과: 파일 하나로 오프라인 실행
├── data/                # 해석 결과 JSON / SIL 로그 CSV
└── tools/
    ├── run_all.sh       # 전체 검증 파이프라인
    ├── build_web.py     # 시뮬레이터 빌드 (three.js 인라인)
    └── build_deck.js    # 발표 PPT 생성
```

## 3. 실행 방법

```bash
pip install numpy scipy matplotlib opencv-python-headless scikit-fem
./tools/run_all.sh                 # 열/하중/비전 해석 + 3D FEA + 펌웨어 빌드 + SIL 7종 시험
python media/make_video.py         # 시연 영상(자막) 생성 -> media/*.mp4
python media/add_narration.py      # (인터넷 연결 PC) 한국어 음성 나레이션 합성 후 영상에 삽입
```

Windows는 `tools/run_all.sh` 대신 각 `python sim/*.py`를 실행하고, 펌웨어 SIL은
`g++ -std=c++17 -Ifirmware/core firmware/core/bonder_core.cpp firmware/test/sim_host.cpp -o sim_host`로 빌드합니다.

### 3D 조작 시뮬레이터 (`web/index.html`)

온라인: https://jinmo-koo.github.io/edu-die-bonder-v2/web/ · 오프라인: 설치 없이 브라우저로 `web/index.html`을 열면 3D 디지털 트윈으로 장비를 직접 운전해 볼 수 있습니다(인터넷 불필요).
소스는 `web/src/simulator.html`이며 `python tools/build_web.py`로 three.js를 인라인해 `web/index.html`을 만듭니다. 펌웨어 `bonder_core`와 같은 상태머신·PID·인터락,
`sim_host`와 같은 플랜트 모델을 JavaScript로 옮겨 10 ms 주기로 실행합니다.

- START / ABORT / RESET / E-STOP, 도어·통신 끊김 스위치
- ALIGN 단계에서 카메라 화면을 보며 XYθ 조그로 직접 정렬하거나 자동 비전 정렬
- 레시피(기판·툴 온도, 하중, 유지 시간, 도포 시간)와 프리셋
- 고장 주입(열전대 단선, 이물 간섭, 진공 누설, 히터 고장) → 인터락 래치 확인
- 3D 장비 모델: 드래그 회전·휠 확대·시점 5종, 부품 클릭 시 MISUMI 실물 / 가정 / v2 신규 구분 표시
- 수동 조작 모드: X·Y·θ·Z 조그, 진공·예열·토출 개별 시험
- 안티와인드업 / 툴 피드포워드 / 컴플라이언스 스프링을 꺼서 v1 방식과 비교

**기능 시연 영상 (54초)**: `media/sim3d_demo/`
- `sim3d_demo_54s_자막.mp4`: 실제 시뮬레이터 조작 녹화 + 자막 (시점 조작 → 부품 정보 → 자동 공정 → 비전 정렬 → 가압·가열 → 고장 주입·인터락 → 수동 조작)
- `sim3d_demo_54s_voice.mp4`: 같은 영상 + 직접 녹음한 음성 나레이션 / `sim3d_demo_54s.mp4`: 무음 원본 / `sim3d_demo_script.md`: 구간별 화면 동작·나레이션 시간표 / `sim3d_demo_54s.srt`: 자막

### 발표 자료

`node tools/build_deck.js` (pptxgenjs) → `docs/report/교육용다이본더_v2_기말발표_20251016_구진모.pptx`.
중간 과제의 MISUMI 실물 부품 CAD 조립과, CAD가 없는 부품을 조건 만족 형상으로 가정한 방법을 3~4쪽에, 3D 시뮬레이터 화면 구성·기능을 16~17쪽에 정리했습니다.

## 4. 본딩 시퀀스 (펌웨어 상태머신)

```
IDLE → PREHEAT(150 °C) → DISPENSE → ALIGN(비전 Δ<1 µm) → PICKUP(진공) → APPROACH(0.2 mm/s, 0.5 N 접촉검출)
     → PRESS(1 s 램프 → 50 N) → DWELL(50 N 유지 + 툴 150→400 °C 펄스 가열) → RELEASE → COOL(공랭, 2 mm 후퇴) → DONE
어느 단계에서든 인터락 발생 → FAULT (히터 0 W, 진공/디스펜서 OFF, 하중 있으면 Z 후퇴, 부저) → 원인 해소 후 RESET
```

## 5. 트러블슈팅 요약

자세한 내용은 [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)에 정리했습니다.

| # | 문제 | 해결 | 효과 |
|---|---|---|---|
| [TS-01](https://github.com/Jinmo-Koo/edu-die-bonder-v2/issues/1) | 100 W 히터로 400 °C 미도달 | 열용량 78 % 축소, 300 W, 하향 열손실 차단 | 43분 → 1.4분 |
| [TS-02](https://github.com/Jinmo-Koo/edu-die-bonder-v2/issues/2) | 하부 정밀 스테이지 과열 | ZrO₂ 4점 지지 + 공랭 냉각판 | 71 °C → 27 °C |
| [TS-03](https://github.com/Jinmo-Koo/edu-die-bonder-v2/issues/3) | 히터 포화 시 적분 와인드업 | 조건부 적분 + 램프 + 피드포워드 | 오버슈트 198 °C → 1.8 °C |
| [TS-04](https://github.com/Jinmo-Koo/edu-die-bonder-v2/issues/4) | 열팽창으로 정렬 위치 드리프트 | 대칭(키네마틱) 고정 + 공정온도 정렬 | 편측 고정 시 180 µm → 대칭 고정 시 이론상 0 |
| [TS-05](https://github.com/Jinmo-Koo/edu-die-bonder-v2/issues/5) | 강성 직결 Z에서 진동/열팽창이 하중으로 증폭 | 10 N/mm 컴플라이언스 + 폐루프 PI | RMS 2.14 → 0.09 N |
| [TS-06](https://github.com/Jinmo-Koo/edu-die-bonder-v2/issues/6) | 25 mm 렌즈 분해능 부족 | 2× 텔레센트릭 + 서브픽셀 NCC | ±1 µm 77 % → 100 % |
| [TS-07](https://github.com/Jinmo-Koo/edu-die-bonder-v2/issues/7) | 비전 측정 0.5 px 계통 오차 | 아핀 절편(티칭 원점) 기준 측정 | 바이어스 5.2 → 0.2 µm |
| [TS-08](https://github.com/Jinmo-Koo/edu-die-bonder-v2/issues/8) | 센서 샘플링이 10 ms 루프보다 느림 | AD8495+ADS1115(860 SPS), NAU7802(320 SPS) | 10 ms 루프 성립 |
| [TS-09](https://github.com/Jinmo-Koo/edu-die-bonder-v2/issues/9) | 이상 상황 대응 없음 | 인터락 10종 + FAULT 래치 + 하드웨어 2중 차단 | SIL 7/7 PASS |

## 6. 라이선스
교육 목적 공개 (MIT). 부품 모델명은 중간 설계에서 사용한 MISUMI 카탈로그 기준이며, v2 신규 부품은 사양만 명시했습니다(`docs/BOM.md`).
