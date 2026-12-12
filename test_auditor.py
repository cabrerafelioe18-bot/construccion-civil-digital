import csv, json, tempfile
from pathlib import Path
import auditor_apu as a

url = 'https://youtu.be/YKBWhLkX2vc'
payload = json.loads(Path(__file__).with_name('ejemplo_replay.json').read_text(encoding='utf-8'))
calls = []
responses = iter([{'jobId':'demo-job'}, {'status':'queued'}, {'status':'active'}, {'status':'completed','result':payload}])
def fake(endpoint):
    calls.append(endpoint)
    return next(responses)

assert a.transcript(url, get=fake, pause=lambda _: None) == payload
assert len(calls) == 4 and all(x.endswith('/demo-job') for x in calls[1:])
with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / 'ejemplo.csv'
    assert a.export_csv(url, payload, path) == 2
    with path.open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    assert rows[0]['inicio_s'] == '232.0'
    assert rows[1]['fin_s'] == '309.0'
try:
    a.transcript(url, get=lambda _: {'jobId':'test'}, pause=lambda _: None, attempts=1)
except ValueError:
    pass
else:
    raise AssertionError('Se aceptó un estado inesperado')
print('OK: CSV, reproducción local y consulta de estado simulada')
