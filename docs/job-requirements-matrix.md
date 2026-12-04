# 채용 요구사항 대응표

2026년 11월 29일에 [원티드 395998](https://www.wanted.co.kr/wd/395998)의 공개 페이지와 페이지 데이터에서 활성 상태 및 우대사항 4개를 재확인했다. 원문의 주요업무 5개 묶음을 14개, 자격요건 3개 묶음을 4개로 나눴다. 우대 4개와 [회사 소개의 공통 조건](https://www.wanted.co.kr/company/54714) 3개까지 아래에서 총 25개 행으로 대조했다. [출처와 항목 정의](research/company-and-role.md) · [기존 프로젝트 감사](research/existing-projects.md)

지원에서 보여줄 핵심은 시뮬레이션 피킹·복구, 실제 사진 평가, ROS 2 DDS 및 소프트웨어 PLC 통신이다. 실물 로봇 모델 배포, 실물 센서·그리퍼·도킹·충전과 PLC 시운전은 별도 경험이 필요하다. 사용자의 직접 실습 근거는 PADS와 개발 seed 200의 복구 규칙이고, 이번 KiCad 자료와 지도·경로 시험은 Codex가 만들고 검증했다.

지원자가 직접 수정·실행한 개발 seed 200은 [PR #1](https://github.com/sokldjs554/pickloop/pull/1)과 [전후 기록](experiments/retry-height/)으로 확인할 수 있다. 아래 실물 사진 분석·시뮬레이션·소프트웨어 연동 시험은 Codex가 실행했다. [분야별 결과와 원본](https://pickloop-robot-ops.ykh13571.chatgpt.site/evidence.html)

복구 정책의 동결 평가 576회는 PR #1 이전 소스로 실행했다. 각 조건에서 같은 예산의 단순 재시도·재관측·재계획을 비교할 수 있다. 더 이른 120회는 정책별 시도 예산이 달랐다. [4정책 실험 명세](ablation-protocol.md)

### 최근 실행에서 확인할 수 있는 기능

| 주요업무 | 실행 증거 |
|---|---|
| 피킹에서 포장 운영으로 인계 | 새 MuJoCo 실행 2건과 기존 주문 10건에서 확인된 5건만 포장 접수. 수신 저장 직후 응답이 끊긴 같은 단품 주문을 재전송해 단순 저장 2건과 주문 대조 1건을 확인했다. [데모](https://pickloop-robot-ops.ykh13571.chatgpt.site/packing.html) · [두 프로세스와 비교 실험](packing-handoff.md) |
| 포장 상품과 규격 식별 | 동일한 새 실물 사진에서 맛·용량을 읽은 상품명 후보와 바코드로 확정한 주문 규격을 각각 채점했다. [사진별 원문과 출처](experiments/fresh-size-eval/) · [기존 오수락 재검사](experiments/size-review/) |
| 바코드가 보이지 않는 등록품 사진 | 실제 브라우저 업로드와 Python에서 포장의 특징점 위치·과일 그림·경쟁 규격을 대조한다. 등록된 이름을 붙인 비율과 다른 SKU로 잘못 부른 횟수, 바코드로 확정한 주문 건수를 따로 기록했다. [공개 판독기](https://pickloop-robot-ops.ykh13571.chatgpt.site/recognition#read-package) · [측정 사진과 실행 원문](experiments/registered-recall/) |
| 주문 수량에 맞는 상품 피킹 | MuJoCo에서 같은 1 L 상품 두 개의 접근 경로를 검사하고 한 개를 골라 옮겼다. 도착 상품과 출발 위치에 남은 상품을 별도로 확인한다. [주문 피킹 실행](https://pickloop-robot-ops.ykh13571.chatgpt.site/orders#order-pick) · [배치 판정 원본](../runs/order-pick/duplicate/result.json) |
| 설비 통신 장애 처리 | 밸브 해제 응답을 유실한 C++ 제어기가 재접속해 처리 ID와 밸브 출력을 확인했다. 소프트웨어 PLC로 재현한 시험이다. [전송·재조회·종료 기록](https://pickloop-robot-ops.ykh13571.chatgpt.site/evidence#plc) |

국내 공개 구현과도 기능 단위로 대조했다. `robot_auto_factory`는 정렬된 빨강·파랑 상자 위치에서 각 주문 수량만큼 선택한다. PickLoop에서는 동일한 1 L 제품 두 개를 배치해 어느 쪽을 집었는지와 다른 한 개가 제자리에 있는지를 확인했다. [비교 소스 · 주문 수량 선택](https://github.com/Hyuna-319/robot_auto_factory/blob/d4f7250e4336f509d63e837cdfa8c2614be08523/auto_factory_ws/src/user_gui/user_gui/control.py#L88-L113)

`rokey10_b1_1st_project`는 치수가 겹치는 분류 후보를 구별할 때 그리퍼로 측정한 물성을 활용한다. PickLoop에서 겹치는 단서는 포장의 맛 표기다. 용량 판독과 주문 코드 일치 여부를 각각 기록해 어디까지 식별했는지 확인할 수 있다. [비교 소스 · 치수와 물성 판정](https://github.com/CHOI-510/rokey10_b1_1st_project/blob/de67e45717b2768c0691141a959afbde0c5c5400/box_judge/box_judge/judge_algorithm.py)

### 국내 팀의 작업 흐름과 비교

| 프로젝트 | 공개한 구현과 검증 | PickLoop와 비교할 지점 |
|---|---|---|
| [COUPING](https://github.com/kernel-robot-9th/kernel-robot-repo-1/blob/main/README.md) | Pinky Pro의 Nav2·마커 도킹, RealSense와 두산 E0509의 상품 피킹, 두 OMX 팔의 포장을 연결했다. 팀은 두 상품 주문을 4회 연속 완주했다고 보고했다. | 실물 도킹부터 포장까지의 연속 수행은 PickLoop의 공백이다. PickLoop는 같은 시뮬레이션 조건에서 재시도·재관측·재계획 결과를 재현할 수 있다. |
| [SUDO](https://github.com/ChehyunH/SUDO_unmanned-store/blob/semi-final/README.md) | 두산 E0509와 RealSense로 주문품을 찾고 초음파로 하강 거리를 조절하며 토크와 영상으로 파지를 확인했다. 팀은 조명·배치에 따른 편차와 락커 부분 연동을 기록했다. | PickLoop는 흡착 압력·재시도·밸브 종료 상태를 시점별로 확인할 수 있다. 실물 접촉과 하중으로 파지를 검증하는 단계가 남는다. |

별도 비교 사례인 [EveningStudy](https://github.com/EveningStudy/pick-place-robot/blob/main/docs/validation-2026-10-13/README.md)는 Gazebo·MoveIt 2에서 빨간 큐브 배치 후 카메라 3프레임을 확인했다. 한 작업대의 20회 중 18회 완주를 보고했고 부착과 해제 위치를 시뮬레이터가 보조한다. 이 과제와 PickLoop의 실패 주입 실험은 작업·판정 기준이 다르다.

| 공고 요구사항 | 기존 근거 | 새 프로젝트 구현 | 검증 방법·원본 | 남은 한계 |
|---|---|---|---|---|
| D01 상품·박스 검출/분할 | ReachBench HSV 성분 분할. [감사 §1](research/existing-projects.md#1-reachbench--가장-가까운-출발점과-중복-범위) | RGB-D 상품 후보 분할과 파란 배치 상자의 테두리·바닥 깊이 추정. [검출 코드](../src/pickloop/bin_perception.py) | [상자 위치·회전·크기 32조건, 배치 8건, 보류 4건](../runs/bin-perception/metrics.json) · [영상과 재현 절차](bin-perception.md) | 고정 카메라와 파란 직사각형 상자의 시뮬레이션. 실물 골판지·혼잡 적층·범용 검출 모델 미검증 |
| D02 임베딩 품목 판별 | PCB 검사 CNN, NPULoop 변환 비교. [기존 감사](research/existing-projects.md) | 실물 매장 사진에 DINOv2 임베딩·등록 사진 유사도로 81개 세부 품목 식별. 합성 셀 CNN과 기존 주스 2종 인쇄 면 검증도 제공 | [81품목·외부 미등록 평가와 재현](grocery-catalogue.md) · [사진별 판정](experiments/grocery-catalogue/predictions.csv) · [두 주스 비교](carton-recognition.md) · [새 외부 사진의 정확한 품목 판정과 미등록 오수락](new-photo-recognition.md) · [이전 혼합주스 오류 분석](juice-gate.md) | 유사 포장과 대표 사진이 약점. 최신 브라우저 재시험에서 사과 옆면 1/2, 오렌지 옆면 8/8, 혼합주스 옆면 5/5. 새 매장의 전체 옆면 평가 사진은 사과 0건, 혼합주스 0건. 미등록 상품의 다른 구도 개발 사진 9장 중 4장에서 미등록 근거를 확인했고 5장은 보류했다. 추가 사진 3장 중 1장은 기존 경로로 구별했다. [구도별 기록](experiments/side-unknown-challenge/alternate-views/) · 실물 집품 영상 미평가. [옆면 재시험과 사진별 결과](experiments/side-print-evidence/) |
| D03 RGB-D 포인트클라우드 | ReachBench depth, DriveSplat 역투영 | 깊이 역투영과 상자 입구의 중심·높이·회전 추정. [역투영](../src/pickloop/geometry.py) · [상자 관측](../src/pickloop/bin_perception.py) | [깊이 잡음과 결측을 주입한 32개 장면](bin-perception.md) · [RGB·깊이·보정 원본](../runs/bin-perception/example/) | 실제 RGB-D 센서 반사·동기화·내부 보정 미검증 |
| D04 협동로봇 팔 피킹·배치 | ReachBench는 이미 Panda 접촉 집기·운반·배치를 구현; 이번에 처음 추가한 기능으로 소개하지 않음 | 4축 SCARA와 흡착을 시뮬레이션하고 관측한 배치 목표를 제어기에 전달. [제어기](../src/pickloop/engine.py) | [8건의 검출 기반 배치, 영상 및 독립 물리 판정](bin-perception.md) · [두 상품 주문부터 배치까지](order-pick.md) · [작업 원본](../runs/bin-perception/) | 고정 셀의 시뮬레이션. 실물 협동로봇 드라이버·하중·정밀도·안전 미검증 |
| D05 핸드아이 보정 | ReachBench는 simulator camera pose를 제공하며 보정 추정 증거 없음 | 고정 카메라 PnP 및 이동 손목 카메라 AX=XB 보정. 한 회전축만 주어진 자세를 기각. [코드](../src/pickloop/hand_eye.py) | [공개 USDA 로봇·카메라 88쌍과 좌표계](hand-eye.md) · [66쌍으로 추정 후 22쌍에서 재투영 RMS 5.156 px](../runs/hand-eye/usda-report.json) | 공개 실측 자료의 오프라인 추정. 자체 셀의 장착 오차·실물 피킹 정밀도 미측정 |
| D06 IK·궤적 계획 | ReachBench DLS IK; 경로 전구간 제약은 제한적 | SCARA 해석 IK·궤적 제약과 별도 6축 관절 공간 RRT-Connect 우회 탐색 | [SCARA 운반 높이 20쌍](current-height.md) · [6축 양성 3시드·음성 대조 및 재현](arm6-planning.md) · [경유점·액추에이터 토크 원본](../runs/arm6-planning/result.json) | 한 6축 장면의 이산 충돌 검사. 정지 자세의 모의 토크 포화만 확인. 경로 전체 동역학·실물 토크와 MoveIt/OMPL 통합 미검증 |
| D07 흡착 그리퍼 | 기존 ReachBench는 손가락 접촉; PCB 버스 코드는 흡착 검증 아님 | [`Cell._vacuum_physics`](../src/pickloop/simulation.py) 압력/접근/정렬 조건부 결합·해제·낙하; [`Controller.seal/lift`](../src/pickloop/engine.py) 압력과 부착 상태 확인 | [`test_physics.py`](../tests/test_physics.py), suction_once/permanent/drop 통합 기록, 장치 TCP feedback | 조건부 weld는 흡착의 유체·누설·재질·컵 변형 단순화. 실제 압력 센서·밸브·파지력 미측정 |
| D08 모바일 SLAM·측위 | RTLS 예측/DriveSplat 깊이는 SLAM 아님 | 바퀴·36빔 라이다 오프라인 SLAM과 별도로 빈 지도에서 경계 접근점을 골라 주행·정지·지도 갱신을 반복 | [오프라인 3경로의 측위 오차](lidar-slam.md) · [빈 지도에서 두 구간 온라인 탐색·자유 셀 2,550개 순증](slam-exploration.md) · [재구성 지도 폐루프 주행](slam-drive.md) | 온라인 탐색은 단일 모의 실내에서 시드 31, 두 구간 한도. 전체 공간의 탐색 완결성, 다중 환경과 실제 라이다·주행은 미검증 |
| D09 경로 계획·주행 | 기존 지정 repo에 모바일 폐루프 제어 증거 없음 | 라이다로 재구성한 지도에서 A* 우회 경로를 계획하고 새 엔코더·라이다 관측으로 차동 구동 폐루프 주행 | [6.373 m 경로 계획](slam-navigation.md) · [정상 도착·신규 장애물 제동·점유 및 미관측 목표 거절](../runs/slam-drive/summary.json) · [정상 피킹 임무와 구역 이탈](../runs/mobile/normal-seed-0-final/result.json) | 단일 모의 실내. 슬립 동역학, 3D 지형, Nav2 및 실물 주행 미검증 |
| D10 렉 정밀 도킹·자동 충전 | 기존 증거 없음 | 두 AMR의 도킹 자세, 정지·접점·파일럿 전압·전류 확인, 릴레이 제어와 충전량 적산. [코드](../src/pickloop/dock_charging.py) | [두 대 정상 충전과 네 전기 고장·대기 대조군](dock-charging.md) · [전압·전류·구역 점유 원본](../runs/dock-charging/) | 운동학·회로 모의 시험. 실제 접촉, BMS, 온도, 충전기 규격 미검증 |
| D11 BT 작업·실패 복구 | ReachBench 제한 재관측; SceneProof 상태·사건 추적 | [`Action`, `Recovery`, `Controller`](../src/pickloop/engine.py): 실제 py_trees sequence+복구 decorator; baseline 1회, naive/reobserve/recovery 최대 3회; 캐시/새 목표·재시도 높이 분리, 취소/timeout/uncertain hold | [`test_engine.py`](../tests/test_engine.py), 동일 condition_id 짝 `events.jsonl`, [`실험 실행기`](../src/pickloop/experiment.py)·[명세](ablation-protocol.md), [종료 출력 정책](hold-policy.md), [오류별 운반 높이 변경·seed 200](https://github.com/sokldjs554/pickloop/pull/1) | 동일 sim60초/wall90초 상한의 특정 정책 비교. 최초 목표 없는 naive도 재관측. 재시도는 지정 실패군·경유점에 한정. 미분류 고장은 보류. 실물 안전 상태는 별도 검증 대상. [ROS 2 운반 중 취소에서 흡착 유지](ros2-integration.md#물체를-운반할-때-dds로-취소) |
| D12 다수 로봇 관제 | RTLS 다중 궤적은 fleet 제어 증거 아님 | 두 AMR 도킹 인계와 별도로 단일 호스트에서 24·48개 로봇 프로세스가 TCP로 공유 구역을 요청. 점유자 연결 단절 뒤 구역이 비었다는 신호를 확인하고 인계 | [두 대의 도킹](dock-charging.md) · [두 부하 조건과 재생 검사](fleet-contention.md) · [48개 프로세스의 384개 작업 원문](../runs/fleet-contention/48-robots/) | 중앙 관제기 한 개, 구역 한 곳, 점유 해제 신호는 모의 입력. 다중 호스트·관제기 장애 전환·창고 실차 처리량 미검증 |
| D13 서버·웹·로그·텔레메트리 | SceneProof 사건+WAL, inference-rail deadline 원칙 | [`server.py`](../src/pickloop/server.py), [`journal.py`](../src/pickloop/journal.py), [`web/app.js`](../web/app.js): job ID·원시 이벤트·동시각 camera/scene·압력·BT·시도별 실패 이력, 4정책 짝 비교/조건별 원문/evidence, replay/live 구분 | [`test_server.py`](../tests/test_server.py), [`ui-contract.mjs`](../tests/ui-contract.mjs), 저장 run 프레임과 JSONL; 최종 브라우저 증거 별도 | 공개 replay는 저장된 실행이며 새 물리 계산 아님. local API만 새 작업 실행. 실물 연결 표시 false, production 인증/고가용성 미구현 |
| D14 PLC·주변 설비 | PCB SPI/I2C 코드·EdgeSight 레지스터 모델 | 기존 C++ Modbus TCP 클라이언트와 독립 pyModbusTCP 서버·Awlsim S7 CPU의 명령·상태·중복 처리 연동. [PLC 프로그램](../plc/pickloop.awl) | [기존 시험](../runs/plc-interop/) · [추가 13단계·18연결의 원문](../runs/plc-interop-retest/) · [응답 유실 재현](plc-interop.md) | 루프백 TCP·소프트웨어 S7 출력 이미지. 상용 PLC 출력 단자와 부하 전압·전류, 정전 후 보존은 [실물 장비 시험](hardware-acceptance.md) 필요 |
| Q01 직접 완성 경험 | 기존 구현·기록은 확인됐으나 저자/AI 사용 범위 분리 필요. PCB는 사용자 직접 회로·배치·배선 진술 | 지원자가 복구 정책 한 곳을 수정하고 개발 seed 200 다섯 작업의 변경 전후를 직접 실행 | [본인 PR #1](https://github.com/sokldjs554/pickloop/pull/1) · [변경 전후 원문](experiments/retry-height/) · [직접 수행한 PCB 작업](pcb-experience.md) | 코어 구축·추가 검증은 Codex 수행. 프로젝트 전체를 본인이 설계·학습·배포한 경험은 확인되지 않았으며 실물 로봇 배포도 미확인 |
| Q02 공학 수학 | ReachBench IK, NPULoop quantization, DriveSplat projection | 회전/SE(3)·PnP·역투영·해석 IK·quintic·prototype 거리·EKF | [`geometry.py`](../src/pickloop/geometry.py), [`mobile.py`](../src/pickloop/mobile.py), 관련 수치 시험 | 개인 수학 역량은 식·단위·실측 원문을 직접 설명해야 판단할 수 있다. [정량 실습과 확인 방법](interview-guide.md#6-공학-수학을-실행-기록으로-설명하기) |
| Q03 실행·빠른 학습 | 사용자 PCB 재배치·동료 피드백; SceneProof 직접 수정 범위 기록 | 경로 차단과 흡착 실패에 서로 다른 높이가 필요하다는 가설을 세우고 한 조건만 변경 | [실험 기록과 코드 차이](https://github.com/sokldjs554/pickloop/pull/1/files) · [기여 구분](contributions.md) | 본인 실행은 개발 seed 200 다섯 조건. 추가 45쌍의 일반화 점검은 Codex가 실행 |
| Q04 AI 도구 활용 | 기존 README의 Codex/Claude 기여 구분 | 지원자의 가설·수정·실행과 AI 보조 구현·검증 범위 공개 | [기여 기록](contributions.md) · [독립 재현](experiments/retry-height/independent-validation.md) | AI가 새로 수행한 시험은 지원자 개인의 단독 구현·현장 경험과 별도 기록 |
| P01 학습 모델 실물 배포 | 기존 검사/NPU repo에는 추정치·소프트웨어 경로와 실물 측정 차이가 있음 | CNN이 실제 simulator RGB crop 추론에 연결; 장치 어댑터·실물 시험 계획 | [`vision-model.md`](vision-model.md), [`hardware-acceptance.md`](hardware-acceptance.md) | **미충족: 실물 로봇 배포 경험 증명 없음.** simulation·TorchScript export를 실물 배포라고 부르지 않음 |
| P02 ROS2·MuJoCo·Isaac Sim | ReachBench MuJoCo 독립 시험 근거 | 주 simulator MuJoCo; [`ros2/`](../ros2/): Jazzy custom action/HTTP bridge, actual frame topic publication | [`ros2-integration.md`](ros2-integration.md), `ros2/tests/test_core.py`; 실제 Docker/DDS 정상 action·cancel·동일 job 재전송·camera/joint/clock 수신 [`원본 요약`](../ros2/evidence/integration-summary.json) | [Jazzy DDS 운반 중 취소 5건](ros2-integration.md#물체를-운반할-때-dds로-취소). 사용자 T4 노트북에서 낙하 물리 180스텝 통과, 종료 중 segmentation fault. Isaac Sim 피킹은 미검증. ros2_control/MoveIt/Nav2 실물 통합 미검증. [실행 환경](hardware-acceptance.md) |
| P03 하드웨어 설계 도구 | 사용자 PADS 회로·배치·배선 경험 | KiCad에서 압력 입력 회로와 2층 PCB 설계, ERC·DRC 위반 0건 | [본인 PADS 경험](pcb-experience.md) · [KiCad 실습 원본](../hardware/kicad-pressure-bench/) | KiCad는 Codex가 만든 실습 설계. 실제 장비 회로·보드 제작 및 개인 숙련 미확인 |
| P04 PCB/KiCAD 숙련 | 사용자 도구는 PADS·ATmega128; 검증 success 종류 미확인 | KiCad에서 회로와 연결 규칙을 검사할 수 있는 압력 입력 설계 실습 | [원본·실습 절차](../hardware/kicad-pressure-bench/) | 사용자가 직접 사용한 도구는 PADS. KiCad 개인 숙련·실물 측정·양산 경험은 미확인 |
| C01 오너십·소통 | PCB 문제를 부품 재배치와 숙련 동료 조언으로 개선한 사용자 진술 | 오류·결정·잔여 한계·기여 경계를 문서화 | 변경 사항 직접 설명/재현, [인터뷰 가이드](interview-guide.md) | AI 생성 문서만으로 팀 소통 경험을 증명하지 않음 |
| C02 포트폴리오/GitHub/영상 | 8개 공개 저장소의 코드·원본 결과 감사 | 소스·학습/평가 원본·운영 화면·실제 실행 영상·재현 절차 | [공개 데모](https://pickloop-robot-ops.ykh13571.chatgpt.site/) · [피킹 작업 영상](https://pickloop-robot-ops.ykh13571.chatgpt.site/#work-scene) · [저장소](https://github.com/sokldjs554/pickloop) | 학습과 배포 증거는 공개돼 있다. 해당 수행 주체는 Codex이며 사용자의 직접 근거는 [기여 기록](contributions.md)에 있다 |
| C03 영등포구 출근 | 사용자 답변 없음 | 기술 구현 대상 아님 | 지원자가 사실 확인 후 지원서 기재 | **미확인.** 자동으로 가능하다고 쓰지 않음 |

실물 로봇에 모델 배포, 실제 충전기·PLC 시운전과 자체 장비의 정밀도 측정은 남아 있다. PCB 경험은 지원자가 확인한 PADS·ATmega128 범위로 기록했다.
