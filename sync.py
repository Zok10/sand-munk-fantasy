import os,json,datetime,urllib.request,urllib.parse,pathlib,hashlib,math
P=pathlib.Path('site/data.json')
def identity(owner): return hashlib.sha256(('2066960628:'+str(owner)).encode()).hexdigest()[:16]
def number(v):
    return v if isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) else None

def live_points(side,periods):
    v=number(side.get('totalPointsLive'))
    if v is not None: return v
    by=side.get('pointsByScoringPeriod') or {}
    vals=[number(by.get(str(p))) for p in periods] if isinstance(by,dict) else []
    vals=[v for v in vals if v is not None]
    if vals: return sum(vals)
    return number(side.get('totalPoints'))

def normalize(d,y,year):
    settings=d.get('settings',{}).get('scheduleSettings',{}); cutoff=settings.get('matchupPeriodCount'); status=d.get('status',{})
    teams=[]
    for t in d['teams']:
        owners=t.get('owners') or []; r=t.get('record',{}).get('overall',{})
        teams.append(dict(id=t['id'],manager=identity(owners[0] if owners else f'{y}-{t["id"]}'),name=t.get('name') or ' '.join([t.get('location',''),t.get('nickname','')]).strip() or str(t['id']),rank=t.get('rankCalculatedFinal'),seed=t.get('playoffSeed'),wins=r.get('wins'),losses=r.get('losses'),ties=r.get('ties',0),points=r.get('pointsFor'),ownerKnown=bool(owners),multipleOwners=len(owners)>1))
    games=[]
    current=status.get("currentMatchupPeriod")
    scoring=status.get('currentScoringPeriod') or d.get('scoringPeriodId') or status.get('latestScoringPeriod')
    periods=settings.get('matchupPeriods') or {}
    def period_ids(w):
        return periods.get(str(w),[w]) if isinstance(periods,dict) else [w]
    scheduled=sorted({g['matchupPeriodId'] for g in d['schedule'] if isinstance(g.get('matchupPeriodId'),int) and g.get('home') and g.get('away')})
    pending=sorted({g['matchupPeriodId'] for g in d['schedule'] if g.get('matchupPeriodId') in scheduled and g.get('home') and g.get('away') and g.get('winner') not in ('HOME','AWAY','TIE')})
    if current not in scheduled:
        current=next((w for w in scheduled if scoring in period_ids(w)),None)
    if current is None:
        current=pending[0] if pending else (scheduled[-1] if scheduled else None)
    if y==year: print(f'ESPN scoring period={scoring}, selected matchup period={current}, pending periods={pending}')
    for g in d['schedule']:
        a,b=g.get('home'),g.get('away'); w=g.get('matchupPeriodId'); winner=g.get('winner'); stage=g.get('playoffTierType')
        if not a or not b: continue
        complete=winner in ('HOME','AWAY','TIE') and a.get('totalPoints') is not None and b.get('totalPoints') is not None
        regular=(w<=cutoff) if isinstance(cutoff,int) and isinstance(w,int) else (True if stage=='NONE' else False if stage in ('WINNERS_BRACKET','LOSERS_BRACKET','WINNERS_CONSOLATION_LADDER','LOSERS_CONSOLATION_LADDER') else None)
        live=(y==year and not complete and current is not None and w==current)
        games.append(dict(liveHp=live_points(a,period_ids(w)) if live else None,liveAp=live_points(b,period_ids(w)) if live else None,week=w,home=a['teamId'],away=b['teamId'],hp=a.get('totalPoints') if complete else None,ap=b.get('totalPoints') if complete else None,winner=winner if complete else None,stage=stage,regular=regular))
    if y==year:
        print(f'Current period games: {sum(g["week"]==current for g in games)}; games with live scores: {sum(g["liveHp"] is not None and g["liveAp"] is not None for g in games)}')
    final=y<year or (status.get('isActive') is False and bool(status.get('finalScoringPeriod')) and (status.get('latestScoringPeriod') or 0)>=status['finalScoringPeriod'] and all(g['winner'] for g in games))
    return dict(currentMatchupPeriod=current,teams=teams,games=games,final=final,cutoff=cutoff,playoffTeams=settings.get('playoffTeamCount'))
def main():
    year=datetime.date.today().year-(datetime.date.today().month<3); seasons={}
    for y in range(2023,year+1):
        url=f'https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/seasons/{y}/segments/0/leagues/2066960628?'+urllib.parse.urlencode([('view',v) for v in ['mTeam','mMatchup','mSettings','mStandings','mStatus','mScoreboard']])
        req=urllib.request.Request(url,headers={'Cookie':f'SWID={os.environ["ESPN_SWID"]}; espn_s2={os.environ["ESPN_S2"]}','User-Agent':'Mozilla/5.0','Accept':'application/json'})
        with urllib.request.urlopen(req,timeout=40) as r: d=json.load(r)
        if not d.get('teams') or not d.get('schedule'): raise RuntimeError(f'Incomplete season {y}')
        seasons[str(y)]=normalize(d,y,year)
    tmp=P.with_suffix('.tmp'); tmp.write_text(json.dumps(dict(updated=datetime.datetime.now(datetime.timezone.utc).isoformat(),seasons=seasons),indent=2)); tmp.replace(P)
if __name__=='__main__': main()
