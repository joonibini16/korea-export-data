"""일자별 20주선 돌파·하향 이탈 종목 → ma20_breaks.json

- 그날 종가를 '이번 주 종가'로 놓고 20주 단순이동평균(완성된 앞선 19주 주봉 + 그날 종가)을 계산.
- 돌파 = 그날 종가가 20주선 위인데 직전 거래일 종가는 아래였던 종목(새로 올라선 날), 하향 이탈 = 반대.
- 주봉: weekly_ma.json(네이버 수정주가), 일별 종가·시총: foreign_buy_days/*.json.gz(KRX 원본).
  수정주가와 KRX 종가가 30% 넘게 어긋나는 종목(분할·병합 등)은 그 날짜 계산에서 뺌.
- 최근 DAYS거래일을 다시 계산해 기존 날짜와 합침(예전 날짜는 지우지 않음).
"""
import datetime as dt, gzip, json, os, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
DAYS = int(os.environ.get('DAYS') or 25)
W = json.loads((ROOT / 'weekly_ma.json').read_text())['rows']
OUT = ROOT / 'ma20_breaks.json'


def monday(s):
    d = dt.date(int(s[:4]), int(s[4:6]), int(s[6:8]))
    return d - dt.timedelta(days=d.weekday())


def day(ds):
    J = json.loads(gzip.decompress((ROOT / 'foreign_buy_days' / f'{ds}.json.gz').read_bytes()))
    return {r[0]: (r[1], m, r[5], r[4]) for m, rows in J.items() for r in rows if r[5]}


def state(code, ds, close):
    w = W.get(code)
    if not w: return None
    c = w[1]; last = monday(w[0]); wk = monday(ds.replace('-', ''))
    j = len(c) - 1 - (last - wk).days // 7  # 그날이 속한 주의 위치
    if j < 19 or j > len(c) - 1: return None
    if not 0.7 < close / c[j] < 1.43: return None  # 분할 등 — 수정주가와 크게 어긋남
    s = c[j - 19:j] + [close]; ma = sum(s) / 20
    return close >= ma, (close / ma - 1) * 100


def main():
    files = sorted(p.name[:10] for p in (ROOT / 'foreign_buy_days').glob('20*.json.gz'))
    old = json.loads(OUT.read_text()) if OUT.exists() else {'days': {}}
    D = files[-(DAYS + 1):]
    prev = day(D[0])
    for ds in D[1:]:
        cur = day(ds); up = []; dn = []
        for code, (nm, mk, close, cap) in cur.items():
            if code not in prev: continue
            a = state(code, ds, close); b = state(code, ds, prev[code][2]) if monday(D[D.index(ds) - 1].replace('-', '')) == monday(ds.replace('-', '')) else None
            if b is None:  # 직전 거래일이 지난주면 그 주 기준으로
                b = state(code, D[D.index(ds) - 1], prev[code][2])
            if not a or not b or a[0] == b[0]: continue
            chg = round((close / prev[code][2] - 1) * 100, 2)
            (up if a[0] else dn).append([code, nm, 'P' if mk == 'KOSPI' else 'Q', round(a[1], 2), chg, round(cap / 1e8) if cap else None])
        for L in (up, dn): L.sort(key=lambda x: -(x[5] or 0))
        old['days'][ds] = {'up': up, 'dn': dn}
        prev = cur
    old['updated_at'] = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).isoformat(timespec='seconds')
    old['columns'] = ['code', 'name', 'mkt', 'gap_pct', 'day_chg_pct', 'cap_eok']
    old['days'] = dict(sorted(old['days'].items()))
    OUT.write_text(json.dumps(old, ensure_ascii=False, separators=(',', ':')))
    print({k: (len(v['up']), len(v['dn'])) for k, v in list(old['days'].items())[-8:]})


if __name__ == '__main__':
    main()
