'use strict';

const stages = {
  queued: ['배치 확인', '카메라와 모의 작업대의 최종 상태에서 주문한 1 L 한 개를 확인했습니다. 피킹 측이 원본 기록의 SHA-256과 주문 ID를 저장했습니다.'],
  offline: ['수신기 중단', '포장 수신기가 꺼진 동안 전송을 시도했습니다. 로컬 대기열에 주문이 남아 있습니다.'],
  reply_lost: ['응답 유실', '포장 측은 주문을 저장하고 201을 보냈습니다. 시험용 중계기가 응답을 끊어 피킹 측에는 접수 여부가 전달되지 않았습니다.'],
  restarted: ['재시작·재전송', '포장 수신기와 송신 프로그램을 다시 시작했습니다. 수신기는 기존 접수 내용을 돌려줬고 피킹 측은 전송을 마쳤습니다.'],
  conflict: ['다른 품목 재전송', '두 번째 송신기가 같은 주문 ID로 혼합주스를 보냈습니다. 포장 측이 409로 거절해 원래 오렌지주스 접수가 유지됐습니다.']
};
const conditions = {
  'fresh-24': '1 L 두 개 중 한 개 주문 · 새 실행', 'held-24': '1 L 재고에 500 mL 주문 · 새 실행',
  duplicate: '1 L 두 개 중 한 개 주문', orange: '기본 배치 · 오렌지', 'orange-swapped': '위치 교환 · 오렌지',
  mixed: '위치 교환 · 혼합주스', 'mixed-standard': '기본 배치 · 혼합주스',
  unreadable: '포장 표기 가림', absent: '주문 품목 없음', 'wrong-volume': '요청 용량과 재고 불일치',
  'unspecified-volume': '두 용량 중 주문 규격 미지정', 'unreadable-volume': '용량 표기 가림'
};
const reasons = {
  ORDER_NOT_FOUND: '주문 품목 확인 보류', ORDER_LABEL_UNCONFIRMED: '포장 표기 확인 보류',
  ORDER_VOLUME_MISMATCH: '용량 불일치', ORDER_VOLUME_AMBIGUOUS: '주문 용량 선택 필요',
  ORDER_VOLUME_UNCONFIRMED: '용량 판독 보류'
};

function showEvidence(report) {
  const buttons = document.getElementById('stages');
  function select(row) {
    for (const button of buttons.children) button.setAttribute('aria-pressed', String(button.dataset.stage === row.stage));
    document.getElementById('stage-description').textContent = stages[row.stage][1];
    document.getElementById('queue').textContent = row.stage === 'conflict' ? '기존 주문 확인 완료' :
      (row.queue === 'ACKED' ? '확인 완료' : '전송 대기');
    document.getElementById('count').textContent = row.receipts + '건';
    document.getElementById('http').textContent = row.http ?? (row.stage === 'queued' ? '전송 전' : '응답 없음');
  }
  for (const row of report.trace) {
    const button = document.createElement('button');
    button.type = 'button';
    button.dataset.stage = row.stage;
    button.textContent = stages[row.stage][0];
    button.addEventListener('click', () => select(row));
    buttons.append(button);
  }
  select(report.trace.find(row => row.stage === 'reply_lost'));
  const pair = report.lost_reply_comparison;
  document.getElementById('comparison').textContent = '동일 주문으로 같은 응답 유실을 재현했습니다. 요청마다 저장한 수신기는 ' +
    pair.append_only_receipts + '건을 접수했고, 주문 ID와 내용을 대조한 수신기는 ' + pair.unique_order_receipts + '건을 유지했습니다.';
  const {orders, received, held} = report.summary;
  document.getElementById('summary').textContent = '주문 ' + orders + '건 중 배치가 확인된 ' + received +
    '건을 포장 측이 접수했습니다. 피킹 단계에서 보류된 ' + held + '건은 전송 전에 멈췄습니다.';
  const table = document.getElementById('orders');
  const receipts = new Map(report.receipts.map(entry => [entry.order_id, entry]));
  const cases = [...report.cases].sort((a,b) => Number(b.case.endsWith('-24')) - Number(a.case.endsWith('-24')));
  for (const item of cases) {
    const tr = table.insertRow();
    const receipt = receipts.get(item.order_id);
    tr.insertCell().textContent = conditions[item.case];
    tr.insertCell().textContent = receipt ? receipt.quantity + '개 접수' : '보류';
    tr.insertCell().textContent = receipt ? '카메라·배치 일치' : reasons[item.reason] || item.reason;
    const link = document.createElement('a');
    link.href = 'https://github.com/sokldjs554/pickloop/blob/main/' + report.inputs.find(input => input.case === item.case).path;
    link.textContent = 'result.json';
    link.setAttribute('aria-label', conditions[item.case] + ' 피킹 원본');
    tr.insertCell().append(link);
  }
}

fetch('data/packing-handoff.json').then(response => {
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}).then(showEvidence).catch(() => {
  document.getElementById('stage-description').textContent = '통신 기록을 읽을 수 없습니다. 원본 JSON 링크를 확인해 주세요.';
});
