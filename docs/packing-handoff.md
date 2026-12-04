# 피킹한 상품을 포장 대기열에 인계하기

1 L 오렌지주스 두 개가 놓인 모의 작업대에서 한 개를 주문했다. 로봇은 한 개를 옮겼고, 포장 수신기는 그 주문을 저장했다. 그 순간 네트워크 응답을 끊었다. 송신기에서 보이는 상태는 ‘전송 대기’, 수신기에서 확인한 상태는 ‘이미 접수’였다. 재시작한 송신기가 똑같은 기록을 다시 보냈을 때 처음 접수된 한 개를 유지하는 것이 이 시험의 완료 조건이다. [단계별 데모](https://pickloop-robot-ops.ykh13571.chatgpt.site/packing.html) · [실행 기록](../web/data/packing-handoff.json)

## 같은 장애를 두 수신기에 주입한 결과

| 포장 수신기의 처리 규칙 | 첫 요청 저장 직후 | 송수신기 재시작 후 재전송 | 최종 접수 |
|---|---|---|---|
| 수신할 때마다 한 행 추가 | 201 응답 유실 | 새 행 저장, 201 | 2건 |
| 주문 ID를 고정하고 기존 접수와 상품·수량·용량·원본 해시 대조 | 201 응답 유실 | 동일 접수 반환, 200 | 1건 |

두 측정은 같은 주문 ID와 같은 피킹 결과 파일을 사용했다. 시험 중계기가 수신기의 커밋과 HTTP 201을 확인하고 송신기 연결을 닫는다. 같은 주문 ID로 다른 품목의 유효한 피킹 결과를 전송한 별도 시험에서는 HTTP 409가 반환됐고 기존 접수가 유지됐다. [시험 코드](../scripts/verify_packing.py)

## 어느 주문을 인계하는가

- **새 MuJoCo 실행 2건**. seed 24에서 같은 작업대와 같은 1 L 재고를 사용했다. 1 L 주문은 선택한 상품을 상자에 놓고 흡착을 해제한 뒤, 영상과 독립 물리 판정으로 수량 한 개를 확인했다. 500 mL 주문은 규격 불일치로 접근 전에 보류했다. [1 L 영상과 원본](../runs/packing-picks/fresh-24/) · [500 mL 관측과 원본](../runs/packing-picks/held-24/)
- **기존 주문 실행 10건**. 과거에 저장된 피킹 원본을 그대로 새 전송기로 보냈다. 카메라와 물리 판정이 일치한 4건을 접수했고, 상품·규격 등을 확인할 수 없어 보류한 6건은 전송 대상에서 제외했다. 총 12건은 이 검증에 사용한 사례 수다. [기존 주문 목록](../runs/order-pick/index.json)
- **소프트웨어 경계**. 피킹과 배치 판정에는 MuJoCo를 사용한다. 포장 수신기와 송신기는 별도 프로세스이고, TCP/HTTP 통신과 양쪽 SQLite 저장은 실제로 실행한다. 한 수신기·단품 주문·한 번의 응답 유실을 전제로 접수 수량을 측정했다. 박스 성형·봉함, 실물 이송, 상용 WMS 및 현장 처리량은 별도 검증 대상이다.

## 재현

저장소의 설치 환경에서 다음 한 줄을 실행하면 임시 DB와 수신기로 장애를 다시 주입하고 공개된 JSON과 결과를 대조한다. Linux의 루프백 소켓과 자식 프로세스를 사용한다.

```bash
python scripts/verify_packing.py --check web/data/packing-handoff.json
```

직접 새 주문을 계산하려면 프로젝트의 상품 인식 의존성과 가중치를 준비하고 아래 명령을 실행한다. 새 출력 디렉터리를 사용한다. 첫 번째 터미널에서 수신기를 켠다.

```bash
mkdir -p work
python -m pickloop.packing station --db work/station.sqlite --port 8090
```

두 번째 터미널에서 실행한다.

```bash
MUJOCO_GL=egl python -m pickloop.order_pick --case duplicate --volume-ml 1000 --seed 24 \
  --out work/order-24 --order-id order-24 --packing-db work/cell.sqlite
python -m pickloop.packing flush --db work/cell.sqlite --station http://127.0.0.1:8090
curl http://127.0.0.1:8090/receipts/order-24
```

결과 파일을 쓴 뒤 대기열에 저장하기 전에 프로세스가 중단되면, 보존된 파일과 원래 주문 ID로 등록을 이어간다. 이후에는 같은 수신기와 저장소를 유지한 채 `flush`로 대기 중인 전송을 재시도한다. 확인 응답이 없거나 잘못된 응답이 오면 대기 상태를 유지한다. ID 충돌은 해당 주문의 전송을 멈추고, 운영자가 수신기의 기존 주문 내역과 원본을 대조할 수 있다.

```bash
python -m pickloop.packing enqueue --db work/cell.sqlite --order-id order-24 work/order-24/result.json
```

## 공개 프로젝트와 비교한 설계 판단

| 공개 사례 | 해당 자료가 보여주는 것 | PickLoop에서 확인할 지점 |
|---|---|---|
| [ADDinEDU 물류 로봇](https://github.com/addinedu-roscamp-5th/roscamp-repo-2) | 쇼핑몰 주문, FMS, 로봇 관제를 연결한 시스템 구성 | 주문이 두 시스템에 다르게 보이는 순간을 양쪽 저장 기록으로 확인 |
| [robot_auto_factory](https://github.com/Hyuna-319/robot_auto_factory) | TurtleBot3와 OpenManipulator-X, 컨베이어 실물 통합 | 모의 작업대에서 동일 재고의 주문 용량을 바꿔 인계 허용·보류를 재현 |
| [ROKEY 분류 프로젝트](https://github.com/CHOI-510/rokey10_b1_1st_project) | 두산 로봇과 상자 판정·분류 작업의 인터페이스 | 포장 접수 이후 중복 요청과 내용 충돌의 응답 규약을 검증 |
| [e-Yantra 물류 코봇](https://github.com/virkhanna20/eyrc-24-25-logistic-cobot) | Gazebo에서 이동·조작을 Nav2와 MoveIt 2로 연결 | 피킹을 마친 뒤 다른 프로세스에 넘겨도 주문 수량이 보존되는지 검사 |
| [NIST ARIAC](https://pages.nist.gov/ARIAC_docs/en/main/pages/challenges.html) | 흡착기·컨베이어 등 특정 지점의 고장을 주입하는 평가 | 수신 커밋 직후의 응답 유실 시점을 고정해 두 수신기를 동일 조건에서 비교 |
| [Team Delft](https://repository.tudelft.nl/file/File_05000302-3a2c-44e1-8060-e9576533b135) | 실물 대회에서 상품과 접근 조건에 따라 흡착·파지 방식을 선택 | PickLoop의 물리 범위는 모의 셀이다. 그 위에서 결정 근거와 전송 경계를 반복해서 검증 |

파이브레인에이아이는 Py PICKR가 상품을 가져오고 Py PACKR가 포장하는 흐름, 연결이 끊겼을 때의 로컬 주문 대기열, 연결 복구 후 상태 반영을 제품 설명에 명시한다. 위 시험은 그 인계 지점에서 생기는 문제를 프로젝트 자체 규약으로 구현한 것이다. [회사 제품과 운영 화면](https://www.pybrain.ai/) · [공고별 전체 근거](job-requirements-matrix.md)
