from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

from fastapi.testclient import TestClient
import pytest

from pickloop import packing


RUNS = Path(__file__).resolve().parents[1] / 'runs/order-pick'


def test_same_order_conflict_does_not_replace_pending_pick(tmp_path):
    queue = tmp_path/'cell.db'
    path = RUNS/'duplicate/result.json'
    packing.enqueue(queue, 'order-1', path)
    assert packing.enqueue(queue, 'order-1', path)['state'] == 'PENDING'
    with pytest.raises(packing.OrderConflict):
        packing.enqueue(queue, 'order-1', RUNS/'mixed/result.json')
    with closing(sqlite3.connect(queue)) as db:
        rows = list(db.execute('SELECT payload FROM handoffs'))
    assert len(rows) == 1 and json.loads(rows[0][0])['volume_ml'] == 1000


@pytest.mark.parametrize('field,value', [('verified', False), ('delivered_volume_ml', 500),
                                         ('count_in_bin', 2), ('attached_at_finish', True)])
def test_inconsistent_evidence_keeps_order_at_cell(tmp_path, field, value):
    result = json.loads((RUNS/'duplicate/result.json').read_text())
    result['evaluation'][field] = value
    source = tmp_path/'result.json'
    source.write_text(json.dumps(result))
    queue = tmp_path/'cell.db'
    assert packing.enqueue(queue, 'order-1', source)['state'] == 'HELD'
    assert not queue.exists()


def test_parallel_posts_create_one_receipt(tmp_path):
    station = tmp_path/'station.db'
    payload = dict(order_id='order-1', sku='juice', quantity=1, volume_ml=1000, result_sha256='a'*64)
    with TestClient(packing.packing_station(station)) as client, ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(lambda _: client.post('/receipts', json=payload).status_code, range(12)))
        assert client.post('/receipts', json={**payload, 'volume_ml': 500}).status_code == 409
        assert client.get('/receipts/order-1').json() == payload
        assert client.get('/receipts/other').status_code == 404
    assert sorted(codes) == [200]*11 + [201]
    with closing(sqlite3.connect(station)) as db:
        assert db.execute('SELECT count(*) FROM receipts').fetchone() == (1,)


@pytest.mark.parametrize('response', [(200, b'{}'), (503, b''), (201, b'not JSON')])
def test_incomplete_ack_can_be_retried(tmp_path, monkeypatch, response):
    queue = tmp_path/'cell.db'
    packing.enqueue(queue, 'order-1', RUNS/'duplicate/result.json')
    monkeypatch.setattr(packing, 'send_receipt', lambda *_: response)
    assert packing.flush(queue, 'http://localhost')[0]['state'] == 'PENDING'
    monkeypatch.setattr(packing, 'send_receipt', lambda url, payload: (200, payload.encode()))
    assert packing.flush(queue, 'http://localhost')[0]['state'] == 'ACKED'


def test_loopback_replay_matches_published_trace():
    root = RUNS.parents[1]
    subprocess.run([sys.executable, 'scripts/verify_packing.py', '--check', 'web/data/packing-handoff.json'],
                   cwd=root, check=True, timeout=90)
