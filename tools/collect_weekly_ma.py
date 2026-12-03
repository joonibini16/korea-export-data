"""전 종목 주봉 종가(수정주가) → weekly_ma.json — 주가 등락률 표의 20주 이동평균선 차트·돌파/이탈 판정용

출처: 네이버 증권 차트 주봉(fchart.stock.naver.com, timeframe=week, 수정주가).
종목 목록은 주가 등락률 자료(since_base_today.json) 전체(코스피·코스닥).
종목별 최근 46주 종가를 저장하고, 화면에서 이번 주 종가를 현재가로 바꿔 20주선을 계산합니다(장중에도 판정이 따라 움직임).
하루 1회 장 마감 후. 동시 4건, 요청 간 0.15초.
"""
import json, re, sys, time, urllib.request, pathlib, datetime as dt
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parent.parent
KST = dt.timezone(dt.timedelta(hours=9))
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36', 'Referer': 'https://m.stock.naver.com/'}
N = 46


def codes():
    J = json.loads((ROOT / 'since_base_today.json').read_text())
    out = []
    for m in J['markets'].values():
        ci = m['columns'].index('code')
        out += [r[ci] for r in m['rows']]
    return sorted(set(out))


def one(c):
    url = f'https://fchart.stock.naver.com/sise.nhn?symbol={c}&timeframe=week&count={N}&requestType=0'
    for a in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25) as r:
                t = r.read().decode('euc-kr', 'replace')
            break
        except Exception as e:
            if a == 2: return c, None
            time.sleep(1.5 * (a + 1))
    time.sleep(0.15)
    w = []
    for d in re.findall(r'<item data="([^"]+)"', t):
        p = d.split('|')
        try: w.append((p[0], float(p[4])))
        except Exception: pass
    return c, w


def main():
    C = codes(); rows = {}; fails = 0
    with ThreadPoolExecutor(4) as pool:
        for c, w in pool.map(one, C):
            if not w: fails += 1; continue
            rows[c] = [w[-1][0], [int(v) if v == int(v) else v for _, v in w]]
    st = dict(updated_at=dt.datetime.now(KST).isoformat(timespec='seconds'), codes=len(C), ok=len(rows), failures=fails)
    print(st)
    if len(rows) < len(C) * 0.5:
        print('too few results; kept previous'); sys.exit(1)
    (ROOT / 'weekly_ma.json').write_text(json.dumps(st | dict(rows=rows), ensure_ascii=False, separators=(',', ':')))


if __name__ == '__main__':
    main()
