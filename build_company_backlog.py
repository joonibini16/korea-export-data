"""Build validated backlog CSV from manually reviewed public filings.

No new-order totals, intangible-asset carrying amounts, or undisclosed values
are treated as order backlog. Add reviewed observations to the source manifest.
"""
import csv,json,math,pathlib,re,io,os
from decimal import Decimal
ROOT=pathlib.Path(__file__).resolve().parent
CONVERT={'KRW':('KRW_100m','억원',Decimal('0.00000001')),'KRW_thousand':('KRW_100m','억원',Decimal('0.00001')),'KRW_million':('KRW_100m','억원',Decimal('0.01')),'KRW_100m':('KRW_100m','억원',Decimal(1)),'USD_thousand':('M_USD','백만 USD',Decimal('0.001')),'M_USD':('M_USD','백만 USD',Decimal(1))}
def build():
 source=json.loads((ROOT/'company_backlog_sources.json').read_text())
 ids={c['id'] for c in json.loads((ROOT/'company_watchlist.json').read_text())['companies']}
 W={c['id']:c['name'] for c in json.loads((ROOT/'company_watchlist.json').read_text())['companies']}
 reviews=source['companies'];rid=[r['company_id'] for r in reviews];assert len(rid)==len(set(rid)) and set(rid)<=ids,'Coverage must include every company at most once'
 # 관리 목록에 새로 추가돼 아직 공시 검토를 하지 않은 업체는 '검토 대기'로 둔다(2026-12 관리업체 100→188개 확대 후 빌드 중단 수정).
 source['companies']=reviews+[dict(company_id=c,status='pending_review',label='검토 대기',reason='관리업체에 새로 추가돼 아직 정기보고서 수주잔고 검토 전입니다.',source='',reviewed_period='',name=W[c]) for c in sorted(ids-set(rid))]
 rows=[];seen=set();scopes={}
 for r in source['observations']:
  cid,p=r['company_id'],r['period'];assert cid in ids and re.fullmatch(r'\d{4}-Q[1-4]',p)
  key=(cid,p);assert key not in seen,'Duplicate '+str(key);seen.add(key)
  unit,label,factor=CONVERT[r['raw_unit']];v=Decimal(str(r['raw_value']));assert v.is_finite() and v>=0
  assert r['source'].startswith('https://') and r['scope']
  # 범위가 다른 구간은 scope 이름을 달리해 별도 시계열로 둔다(같은 scope 안에서는 단위가 같아야 함).
  scope=(cid,r['scope']);assert scope not in scopes or scopes[scope]==unit,'Incomparable series '+cid;scopes[scope]=unit
  rows.append(dict(company_id=cid,period=p,value=format(v*factor,'f'),unit=unit,unit_label=label,status=r['status'],source=r['source'],scope=r['scope'],notes=r.get('notes','')))
 # Validate preservation before either output is replaced.
 existing=ROOT/'company_backlog.csv'
 if existing.exists():
  old={(r['company_id'],r['period']) for r in csv.DictReader(existing.open())}
  assert old<=seen,'Historical records would be removed'
 buf=io.StringIO();w=csv.DictWriter(buf,fieldnames=['company_id','period','value','unit','unit_label','status','source','scope','notes']);w.writeheader();w.writerows(sorted(rows,key=lambda r:(r['company_id'],r['period'])))
 coverage={k:source[k] for k in ['reviewed_at','review_scope','companies']}
 coverage.update(start_period=source.get('start_period','2020-Q1'),end_period=source.get('end_period','2026-Q2'),history_issues=source.get('history_issues',[]))
 def qi(p):return int(p[:4])*4+int(p[-1])-1
 expected=[f'{i//4}-Q{i%4+1}' for i in range(qi(coverage['start_period']),qi(coverage['end_period'])+1)]
 for r in coverage['companies']:
  have={p for cid,p in seen if cid==r['company_id']}
  r['expected_quarters']=len(expected);r['complete_quarters']=sum(p in have for p in expected);r['missing_periods']=[p for p in expected if p not in have]

 for name,text in [('company_backlog.csv',buf.getvalue()),('company_backlog_coverage.json',json.dumps(coverage,ensure_ascii=False,indent=2)+'\n')]:
  path=ROOT/name;tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_text(text);os.replace(tmp,path)
 print(f'{len(ids)} companies reviewed; {len({c for c,_ in scopes})} with amounts; {len(rows)} observations')
if __name__=='__main__':build()
