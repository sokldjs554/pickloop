"""Exercise two persistent ledgers and real loopback HTTP using the indexed MuJoCo order results."""
import argparse
from contextlib import closing, contextmanager
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread

from pickloop.packing import PickReceipt, enqueue, packing_station, send_receipt


ROOT = Path(__file__).resolve().parents[1]
PICKS = ROOT / 'runs/order-pick'


def run_receiver(path, fd, control):
    import uvicorn
    from fastapi import FastAPI

    if control:
        app = FastAPI()

        @app.post('/receipts', status_code=201)
        def append_receipt(receipt: PickReceipt):
            with closing(sqlite3.connect(path)) as db, db:
                db.execute('CREATE TABLE IF NOT EXISTS receipts (order_id TEXT, payload TEXT)')
                db.execute('INSERT INTO receipts VALUES (?, ?)', (receipt.order_id, receipt.model_dump_json()))
            return receipt
    else:
        app = packing_station(path)
    with socket.socket(fileno=fd) as sock:
        uvicorn.Server(uvicorn.Config(app, log_level='error')).run(sockets=[sock])


@contextmanager
def station(directory, control=False):
    # Hand the reserved socket to uvicorn so another process cannot take the port.
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        listener.listen()
        port = listener.getsockname()[1]
        args = [sys.executable, str(Path(__file__).resolve()), '_receiver', str(directory/'station.db'),
                str(listener.fileno()), str(int(control))]
        process = subprocess.Popen(args, pass_fds=(listener.fileno(),))
        try:
            yield f'http://127.0.0.1:{port}'
        finally:
            process.terminate()
            process.wait(timeout=10)


@contextmanager
def drop_reply(upstream):
    """Forward the POST then close the client connection after the upstream commit."""
    class Relay(BaseHTTPRequestHandler):
        def do_POST(self):
            payload = self.rfile.read(int(self.headers['Content-Length'])).decode()
            self.server.upstream_http, _ = send_receipt(upstream, payload)
            self.close_connection = True

        def log_message(self, *args):
            pass

    with HTTPServer(('127.0.0.1', 0), Relay) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f'http://127.0.0.1:{server.server_port}', server
        finally:
            server.shutdown()
            thread.join()


def flush_cli(queue, url):
    cmd = [sys.executable, '-m', 'pickloop.packing', 'flush', '--db', str(queue), '--station', url]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
    if proc.returncode not in (0, 1) or not proc.stdout:
        raise RuntimeError(proc.stderr)
    return json.loads(proc.stdout)


def replay(directory):
    queue = directory/'queue.db'
    packing_db = directory/'station.db'
    index = json.loads((PICKS/'index.json').read_text())['runs']
    paths = {run['id']: PICKS/run['result'] for run in index}
    for name, status in [('fresh-24', 'COMPLETED'), ('held-24', 'HELD')]:
        index.append(dict(id=name, status=status))
        paths[name] = ROOT/'runs/packing-picks'/name/'result.json'
    inputs = []
    for run in index:
        path = paths[run['id']]
        inputs.append(dict(case=run['id'], sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                           path=path.relative_to(ROOT).as_posix()))
    case = 'fresh-24'
    order_id = 'pick-' + case
    rows = []

    def log(stage, response=None, upstream=None):
        with closing(sqlite3.connect(queue)) as db:
            state, = db.execute('SELECT state FROM handoffs WHERE order_id=?', (order_id,)).fetchone()
        count = 0
        if packing_db.exists():
            with closing(sqlite3.connect(packing_db)) as db:
                count, = db.execute('SELECT count(*) FROM receipts WHERE order_id=?', (order_id,)).fetchone()
        rows.append(dict(stage=stage, queue=state, receipts=count, http=response, upstream_http=upstream))

    enqueue(queue, order_id, paths[case])
    log('queued')
    with socket.socket() as offline:
        offline.bind(('127.0.0.1', 0))  # bound, intentionally not listening
        failed, = flush_cli(queue, f'http://127.0.0.1:{offline.getsockname()[1]}')
    log('offline', failed['http'])
    with station(directory) as url, drop_reply(url) as (relay_url, relay):
        lost, = flush_cli(queue, relay_url)
        log('reply_lost', lost['http'], relay.upstream_http)
    with station(directory) as url:
        replayed, = flush_cli(queue, url)
        log('restarted', replayed['http'])
        cases = []
        for item in inputs:
            result = enqueue(queue, 'pick-'+item['case'], ROOT/item['path'])
            cases.append(dict(case=item['case'], **result))
        sent = flush_cli(queue, url)
        idle = flush_cli(queue, url)
        with closing(sqlite3.connect(queue)) as db:
            final_states = dict(db.execute('SELECT order_id, state FROM handoffs'))
        for item in cases:
            if item.get('order_id'):
                item['state'] = final_states[item['order_id']]
        # A second sender presents the same ID with a different, independently verified item.
        second = directory/'other-queue.db'
        enqueue(second, order_id, PICKS/'mixed'/'result.json')
        conflict, = flush_cli(second, url)
        log('conflict', conflict['http'])
    with closing(sqlite3.connect(packing_db)) as db:
        receipts = [json.loads(payload) for (payload,) in db.execute('SELECT payload FROM receipts ORDER BY order_id')]
    expected = [('PENDING',0,None,None), ('PENDING',0,None,None), ('PENDING',1,None,201),
                ('ACKED',1,200,None), ('ACKED',1,409,None)]
    assert [(r['queue'], r['receipts'], r['http'], r['upstream_http']) for r in rows] == expected
    assert conflict['state'] == 'CONFLICT' and not idle
    expected_ids = {'pick-'+r['id'] for r in index if r['status']=='COMPLETED'}
    assert {r['order_id'] for r in receipts} == expected_ids
    assert all(r['state']=='ACKED' and r['http']==201 for r in sent)
    assert len(sent) == len(expected_ids)-1
    assert next(r for r in receipts if r['order_id']==order_id)['result_sha256'] == next(
        item['sha256'] for item in inputs if item['case']==case)
    control_dir = directory/'control'
    control_dir.mkdir()
    control_queue = control_dir/'queue.db'
    enqueue(control_queue, order_id, paths[case])
    with station(control_dir, control=True) as url, drop_reply(url) as (relay_url, relay):
        initial, = flush_cli(control_queue, relay_url)
        assert initial['state'] == 'PENDING' and relay.upstream_http == 201
    with station(control_dir, control=True) as url:
        repeated, = flush_cli(control_queue, url)
        assert repeated['state'] == 'ACKED'
    with closing(sqlite3.connect(control_dir/'station.db')) as db:
        control_units, = db.execute('SELECT count(*) FROM receipts WHERE order_id=?', (order_id,)).fetchone()
    assert control_units == 2
    comparison = dict(order_id=order_id, result_sha256=next(r['result_sha256'] for r in receipts if r['order_id']==order_id),
                      append_only_receipts=control_units, unique_order_receipts=rows[3]['receipts'])
    return dict(inputs=inputs, trace=rows, cases=cases, receipts=receipts, conflicting_sender=conflict,
                lost_reply_comparison=comparison,
                summary=dict(orders=len(index), received=len(receipts), held=len(index)-len(receipts),
                             units=sum(r['quantity'] for r in receipts)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--out', type=Path)
    group.add_argument('--check', type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        report = replay(Path(directory))
    if args.check and report != json.loads(args.check.read_text()):
        raise SystemExit('Recorded handoff evidence differs from the new execution')
    if args.out:
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps(report['summary']))


if __name__ == '__main__':
    if sys.argv[1:2] == ['_receiver']:
        run_receiver(Path(sys.argv[2]), int(sys.argv[3]), bool(int(sys.argv[4])))
    else:
        main()
