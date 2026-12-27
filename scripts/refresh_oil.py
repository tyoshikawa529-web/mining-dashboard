"""Daily EIA WTI/Brent observations via FRED. Keep the last good series on outages."""
import csv, io, json, time, datetime as dt, math, urllib.request, pathlib, concurrent.futures
root=pathlib.Path(__file__).resolve().parents[1]
output=root/'market_observations.json'
feeds={'WTI':('DCOILWTICO','Cushing, Oklahoma'),'Brent':('DCOILBRENTEU','Europe')}
def read(kind):
    ticker,region=feeds[kind]
    url='https://fred.stlouisfed.org/graph/fredgraph.csv?id='+ticker
    with urllib.request.urlopen(url,timeout=18) as f:
        rows=csv.reader(io.StringIO(f.read(2500000).decode('utf-8-sig')))
    if next(rows) not in (['observation_date',ticker],['DATE',ticker]):raise ValueError('unexpected provider schema')
    prices={}
    today=dt.datetime.now(dt.timezone.utc).date()
    for row in rows:
        if not row or len(row)!=2 or row[1] in ('','.'):continue
        day=dt.date.fromisoformat(row[0])
        if day>today:raise ValueError('future observation')
        if day<today-dt.timedelta(days=100):continue
        v=float(row[1])
        if day in prices or not math.isfinite(v):raise ValueError('duplicate or invalid observation')
        prices[day]=v
    if len(prices)<10 or (today-max(prices)).days>14:raise ValueError('stale or incomplete series')
    return [{'commodity':kind,'indicator':'EIA · '+region+' spot price via FRED','date':str(day),'value':prices[day],'unit':'USD/bbl','source':'https://fred.stlouisfed.org/series/'+ticker} for day in sorted(prices)]
def main():
    data=json.loads(output.read_text()) if output.exists() else {}
    def update(kind):
        for i in range(3):
            try:
                rows=read(kind)
                if data.get(kind) and rows[-1]['date']<data[kind][-1]['date']:raise ValueError('date regression')
                merged={x['date']:x for x in data.get(kind,[])+rows}
                data[kind]=[merged[x] for x in sorted(merged)[-95:]]
                print(kind,rows[-1]['date'],rows[-1]['value'])
                return
            except Exception as e:
                if i<2:time.sleep(2**i)
                else:print('::warning::'+kind+' update deferred, using previous observations: '+str(e))
    with concurrent.futures.ThreadPoolExecutor(2) as pool:list(pool.map(update,feeds))
    if not all(data.get(k) for k in feeds):raise ValueError('No confirmed observations on file')
    output.write_text(json.dumps(data,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
if __name__=='__main__':main()
