"""Transfer a verified single-item pick to one packing station over HTTP."""
import argparse
from contextlib import closing
import hashlib
import http.client
import json
from pathlib import Path
import sqlite3
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field


class PickReceipt(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    order_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,100}$")
    sku: str = Field(min_length=1, max_length=160)
    quantity: int = Field(ge=1, le=1)
    volume_ml: int | None = Field(gt=0)
    result_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


def database(path, schema):
    db = sqlite3.connect(path, timeout=5)
    db.execute(schema)
    return db


QUEUE = """CREATE TABLE IF NOT EXISTS handoffs (
    order_id TEXT PRIMARY KEY, payload TEXT NOT NULL, state TEXT NOT NULL)"""
RECEIPTS = """CREATE TABLE IF NOT EXISTS receipts (
    order_id TEXT PRIMARY KEY, payload TEXT NOT NULL)"""


class OrderConflict(ValueError):
    pass


def enqueue(db_path, order_id, result_path):
    raw = Path(result_path).read_bytes()
    result = json.loads(raw)
    if result['status'] == 'HELD':
        return {'state': 'HELD', 'reason': result['reason']}
    evaluation = result['evaluation']
    selected = result['selected'] or {}
    volume = selected.get('volume_ml')
    verified = (
        result['status'] == 'COMPLETED' and result['placement_camera']['verified'] is True
        and evaluation['verified'] is True and evaluation['attached_at_finish'] is False
        and result['quantity'] == evaluation['count_in_bin'] == 1
        and evaluation['wrong_placements'] == 0
        and selected.get('prediction') == result['order_sku'] == evaluation['delivered_sku']
        and volume == evaluation.get('delivered_volume_ml')
        and result.get('order_volume_ml') in (None, volume)
    )
    if not verified:
        return {'state': 'HELD', 'reason': 'PLACEMENT_EVIDENCE_MISMATCH'}
    receipt = PickReceipt(order_id=order_id, sku=result['order_sku'], quantity=result['quantity'],
                          volume_ml=volume, result_sha256=hashlib.sha256(raw).hexdigest())
    payload = receipt.model_dump_json()
    with closing(database(db_path, QUEUE)) as db, db:
        db.execute("INSERT OR IGNORE INTO handoffs VALUES (?, ?, 'PENDING')", (order_id, payload))
        existing, state = db.execute('SELECT payload, state FROM handoffs WHERE order_id=?', (order_id,)).fetchone()
        if existing != payload:
            raise OrderConflict(order_id)
    return {'state': state, 'order_id': order_id}


def packing_station(path):
    app = FastAPI(title="PickLoop packing station simulator")

    @app.post('/receipts')
    def receive(receipt: PickReceipt):
        payload = receipt.model_dump_json()
        with closing(database(path, RECEIPTS)) as db, db:
            inserted = db.execute("INSERT OR IGNORE INTO receipts VALUES (?, ?)", (receipt.order_id, payload))
            created = inserted.rowcount == 1
            stored, = db.execute('SELECT payload FROM receipts WHERE order_id=?', (receipt.order_id,)).fetchone()
            if stored != payload:
                raise HTTPException(409, 'ORDER_ID_CONFLICT')
        return JSONResponse(status_code=201 if created else 200, content=receipt.model_dump())

    @app.get('/receipts/{order_id}')
    def lookup(order_id: str):
        with closing(database(path, RECEIPTS)) as db:
            row = db.execute('SELECT payload FROM receipts WHERE order_id=?', (order_id,)).fetchone()
        if row is None:
            raise HTTPException(404, 'UNKNOWN_ORDER')
        return json.loads(row[0])

    return app


def send_receipt(station_url, payload):
    dest = urlsplit(station_url)
    if dest.scheme not in ('http', 'https') or not dest.hostname or dest.query or dest.fragment:
        raise ValueError('Expected an HTTP(S) station base URL')
    connect = http.client.HTTPSConnection if dest.scheme == 'https' else http.client.HTTPConnection
    with closing(connect(dest.hostname, dest.port, timeout=3)) as connection:
        connection.request('POST', dest.path.rstrip('/') + '/receipts', body=payload.encode(),
                           headers={'Content-Type': 'application/json'})
        response = connection.getresponse()
        return response.status, response.read(16384)


def flush(db_path, station_url):
    """Retry pending orders. Receiver uniqueness covers overlapping flushes and lost responses."""
    outcomes = []
    with closing(database(db_path, QUEUE)) as db:
        rows = db.execute("SELECT order_id, payload FROM handoffs WHERE state='PENDING' ORDER BY rowid").fetchall()
        for order_id, payload in rows:
            state, status = 'PENDING', None
            try:
                status, reply = send_receipt(station_url, payload)
                if status == 409:
                    state = 'CONFLICT'
                elif status in (200, 201) and PickReceipt.model_validate_json(reply) == PickReceipt.model_validate_json(payload):
                    state = 'ACKED'
            except (OSError, http.client.HTTPException, ValueError):
                pass  # The receiver may already have committed. Retain the immutable payload.
            with db:
                db.execute("UPDATE handoffs SET state=? WHERE order_id=? AND state='PENDING'", (state, order_id))
                current, = db.execute("SELECT state FROM handoffs WHERE order_id=?", (order_id,)).fetchone()
            outcomes.append(dict(order_id=order_id, http=status, state=current))
    return outcomes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    station = commands.add_parser('station', help='start a local simulated packing station')
    station.add_argument('--db', required=True)
    station.add_argument('--port', type=int, default=8090)
    queue = commands.add_parser('enqueue')
    queue.add_argument('--db', required=True)
    queue.add_argument('--order-id', required=True)
    queue.add_argument('result', type=Path)
    send = commands.add_parser('flush')
    send.add_argument('--db', required=True)
    send.add_argument('--station', default='http://127.0.0.1:8090')
    args = parser.parse_args()
    if args.command == 'station':
        import uvicorn
        uvicorn.run(packing_station(args.db), host='127.0.0.1', port=args.port)
    elif args.command == 'enqueue':
        print(json.dumps(enqueue(args.db, args.order_id, args.result)))
    else:
        outcomes = flush(args.db, args.station)
        print(json.dumps(outcomes))
        if any(row['state'] != 'ACKED' for row in outcomes):
            raise SystemExit(1)


if __name__ == '__main__':
    main()
