import argparse, csv, json, os, time
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen
from urllib.error import HTTPError

BASE = 'https://api.supadata.ai/v1/transcript'
KEYWORDS = ('rendimiento', 'cuadrilla', 'pérdida', 'precio unitario', 'merma', 'mano de obra')


def get_json(url):
    key = os.environ['SUPADATA_API_KEY']
    try:
        with urlopen(Request(url, headers={'x-api-key': key}), timeout=30) as response:
            return json.load(response)
    except HTTPError as exc:
        raise RuntimeError(f'HTTP {exc.code}: revisar cuota y permisos; sin reintento automático') from None


def transcript(url, get=get_json, pause=time.sleep, attempts=60, mode='native'):
    data = get(BASE + '?' + urlencode(dict(url=url, lang='es', text='false', mode=mode)))
    if data.get('error'):
        raise RuntimeError(str(data['error']))
    if data.get('jobId'):
        job = BASE + '/' + quote(data['jobId'], safe='')
        for _ in range(attempts):
            pause(3)
            data = get(job)
            status = data.get('status')
            if status == 'completed':
                return data.get('result') or data
            if status == 'failed' or data.get('error'):
                raise RuntimeError('Trabajo fallido: ' + str(data.get('error', 'sin detalle')))
            if status not in ('queued', 'active'):
                raise ValueError('Estado desconocido: ' + str(status))
        raise TimeoutError('Consulta el mismo trabajo: ' + job)
    return data


def export_csv(url, data, path):
    parts = data.get('content', data.get('transcript'))
    if not isinstance(parts, list) or not parts:
        raise ValueError('Se requieren segmentos con marcas temporales')
    rows = []
    for s in parts:
        start, duration = s['offset'], s['duration']
        if start < 0 or duration < 0:
            raise ValueError('Tiempo negativo')
        terms = [k for k in KEYWORDS if k in s['text'].casefold()]
        if terms:
            rows.append((url, start / 1000, (start + duration) / 1000,
                         ', '.join(terms), 'pendiente de revisión humana'))
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.writer(f)
        writer.writerow(['fuente', 'inicio_s', 'fin_s', 'tema', 'estado'])
        writer.writerows(rows)
    return len(rows)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--url', required=True)
    p.add_argument('--replay', help='JSON local; no consulta la API')
    p.add_argument('--csv', default='candidatos.csv')
    p.add_argument('--mode', choices=['native', 'auto'], default='native')
    a = p.parse_args()
    if a.replay:
        with open(a.replay, encoding='utf-8') as f:
            data = json.load(f)
    else:
        data = transcript(a.url, mode=a.mode)
    print(f'{export_csv(a.url, data, a.csv)} candidatos; no validados')
