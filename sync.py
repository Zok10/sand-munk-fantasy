import os,json,datetime,urllib.request,urllib.parse,pathlib,hashlib
P=pathlib.Path('site/data.json'); old=json.loads(P.read_text()) if P.exists() else {'seasons':{}}
seasons=old['seasons']; year=datetime.date.today().year
if datetime.date.today().month<3: year-=1
for y in range(2023,year+1):
    url=f'https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/seasons/{y}/segments/0/leagues/2066960628?'+urllib.parse.urlencode([('view',v) for v in ['mTeam','mMatchup','mSettings','mStandings','mStatus']])
    req=urllib.request.Request(url,headers={'Cookie':f'SWID={os.environ["ESPN_SWID"]}; espn_s2={os.environ["ESPN_S2"]}','User-Agent':'Mozilla/5.0','Accept':'application/json'})
    with urllib.request.urlopen(req,timeout=40) as r: d=json.load(r)
    if not d.get('teams') or not d.get('schedule'): raise RuntimeError(f'Incomplete season {y}')
    def key(t):
        owners=t.get('owners') or [f'{y}-{t["id"]}']; return hashlib.sha256(('2066960628:'+str(owners[0])).encode()).hexdigest()[:16]
    teams=[dict(id=t['id'],manager=key(t),name=t.get('name') or (' '.join([t.get('location',''),t.get('nickname','')]).strip()) or str(t['id']),rank=t.get('rankCalculatedFinal'),wins=t.get('record',{}).get('overall',{}).get('wins'),losses=t.get('record',{}).get('overall',{}).get('losses'),points=t.get('record',{}).get('overall',{}).get('pointsFor')) for t in d['teams']]
    games=[]
    for g in d['schedule']:
        a,b=g.get('home'),g.get('away')
        if not a or not b or g.get('winner') not in ('HOME','AWAY','TIE'): continue
        if a.get('totalPoints') is None or b.get('totalPoints') is None: continue
        games.append(dict(week=g.get('matchupPeriodId'),home=a['teamId'],away=b['teamId'],hp=a['totalPoints'],ap=b['totalPoints'],winner=g['winner'],stage=g.get('playoffTierType','UNKNOWN')))
    status=d.get('status',{}); final=status.get('isActive') is False and y<year
    seasons[str(y)]=dict(teams=teams,games=games,final=final)
P.write_text(json.dumps(dict(updated=datetime.datetime.now(datetime.timezone.utc).isoformat(),seasons=seasons),indent=2))
