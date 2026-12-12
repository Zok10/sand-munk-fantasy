import os,json,datetime,urllib.request,urllib.parse,pathlib,hashlib
P=pathlib.Path('site/data.json')
def identity(owner): return hashlib.sha256(('2066960628:'+str(owner)).encode()).hexdigest()[:16]
def normalize(d,y,year):
    settings=d.get('settings',{}).get('scheduleSettings',{}); cutoff=settings.get('matchupPeriodCount'); status=d.get('status',{})
    teams=[]
    for t in d['teams']:
        owners=t.get('owners') or []; r=t.get('record',{}).get('overall',{})
        teams.append(dict(id=t['id'],manager=identity(owners[0] if owners else f'{y}-{t["id"]}'),name=t.get('name') or ' '.join([t.get('location',''),t.get('nickname','')]).strip() or str(t['id']),rank=t.get('rankCalculatedFinal'),seed=t.get('playoffSeed'),wins=r.get('wins'),losses=r.get('losses'),ties=r.get('ties',0),points=r.get('pointsFor'),ownerKnown=bool(owners),multipleOwners=len(owners)>1))
    games=[]
    current=status.get("currentMatchupPeriod")
    if not isinstance(current,int):
        current=None
    for g in d['schedule']:
        a,b=g.get('home'),g.get('away'); w=g.get('matchupPeriodId'); winner=g.get('winner'); stage=g.get('playoffTierType')
        if not a or not b: continue
        complete=winner in ('HOME','AWAY','TIE') and a.get('totalPoints') is not None and b.get('totalPoints') is not None
        regular=(w<=cutoff) if isinstance(cutoff,int) and isinstance(w,int) else (True if stage=='NONE' else False if stage in ('WINNERS_BRACKET','LOSERS_BRACKET','WINNERS_CONSOLATION_LADDER','LOSERS_CONSOLATION_LADDER') else None)
        live=(y==year and not complete and current is not None and w==current)
        games.append(dict(liveHp=a.get("totalPoints") if live else None,liveAp=b.get("totalPoints") if live else None,week=w,home=a['teamId'],away=b['teamId'],hp=a.get('totalPoints') if complete else None,ap=b.get('totalPoints') if complete else None,winner=winner if complete else None,stage=stage,regular=regular))
    final=y<year or (status.get('isActive') is False and bool(status.get('finalScoringPeriod')) and (status.get('latestScoringPeriod') or 0)>=status['finalScoringPeriod'] and all(g['winner'] for g in games))
    return dict(currentMatchupPeriod=current,teams=teams,games=games,final=final,cutoff=cutoff,playoffTeams=settings.get('playoffTeamCount'))
def main():
    year=datetime.date.today().year-(datetime.date.today().month<3); seasons={}
    for y in range(2023,year+1):
        url=f'https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/seasons/{y}/segments/0/leagues/2066960628?'+urllib.parse.urlencode([('view',v) for v in ['mTeam','mMatchup','mSettings','mStandings','mStatus']])
        req=urllib.request.Request(url,headers={'Cookie':f'SWID={os.environ["ESPN_SWID"]}; espn_s2={os.environ["ESPN_S2"]}','User-Agent':'Mozilla/5.0','Accept':'application/json'})
        with urllib.request.urlopen(req,timeout=40) as r: d=json.load(r)
        if not d.get('teams') or not d.get('schedule'): raise RuntimeError(f'Incomplete season {y}')
        seasons[str(y)]=normalize(d,y,year)
    tmp=P.with_suffix('.tmp'); tmp.write_text(json.dumps(dict(updated=datetime.datetime.now(datetime.timezone.utc).isoformat(),seasons=seasons),indent=2)); tmp.replace(P)
if __name__=='__main__': main()
