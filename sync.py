import datetime, hashlib, json, math, os, pathlib, sys, time
import urllib.request, urllib.parse, urllib.error
from zoneinfo import ZoneInfo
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

def projected(side):
    for key in ('totalProjectedPointsLive', 'totalProjectedPoints'):
        v=number(side.get(key))
        if v is not None: return v
    return None

def probability(a,b):
    # Candidate explicit fields only; do not infer probability from projected scores.
    for key in ('winProbability','winPercentage','winningProbability'):
        x,z=number(a.get(key)),number(b.get(key))
        if x is None or z is None or min(x,z)<0: continue
        if max(x,z)<=1 and abs(x+z-1)<0.011: return round(x*100,3),key
        if abs(x+z-100)<1.01 and max(x,z)<=100: return round(x,3),key
    return None,None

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
        complete=winner in ('HOME','AWAY','TIE') and number(a.get('totalPoints')) is not None and number(b.get('totalPoints')) is not None
        regular=(w<=cutoff) if isinstance(cutoff,int) and isinstance(w,int) else (True if stage=='NONE' else False if stage in ('WINNERS_BRACKET','LOSERS_BRACKET','WINNERS_CONSOLATION_LADDER','LOSERS_CONSOLATION_LADDER') else None)
        live=(y==year and not complete and current is not None and w==current)
        prob,source=probability(a,b) if live else (None,None)
        if live: print('Live matchup candidate fields:', sorted(k for k in set(a)|set(b)|set(g) if any(t in k.lower() for t in ('prob','percent','project','win'))))
        games.append(dict(probHome=prob,probField=source,projectedHome=projected(a) if live else None,projectedAway=projected(b) if live else None,liveHp=live_points(a,period_ids(w)) if live else None,liveAp=live_points(b,period_ids(w)) if live else None,week=w,home=a['teamId'],away=b['teamId'],hp=a.get('totalPoints') if complete else None,ap=b.get('totalPoints') if complete else None,winner=winner if complete else None,stage=stage,regular=regular))
    if y==year:
        print(f'Current period games: {sum(g["week"]==current for g in games)}; games with live scores: {sum(g["liveHp"] is not None and g["liveAp"] is not None for g in games)}')
    final=y<year or (status.get('isActive') is False and bool(status.get('finalScoringPeriod')) and (status.get('latestScoringPeriod') or 0)>=status['finalScoringPeriod'] and all(g['winner'] for g in games))
    return dict(currentMatchupPeriod=current,teams=teams,games=games,final=final,cutoff=cutoff,playoffTeams=settings.get('playoffTeamCount'))
def archive(seasons, now, old):
    for y,s in seasons.items():
        previous=old.get(y,{})
        for g in s['games']:
            key=f"{g['week']}:{g['home']}:{g['away']}"
            series=previous.get(key,[])
            if ((g['liveHp'] is not None and g['liveAp'] is not None) or
                (g['projectedHome'] is not None and g['projectedAway'] is not None) or
                g['probHome'] is not None):
                point=dict(t=now,h=g['liveHp'],a=g['liveAp'],p=g['probHome'],field=g['probField'],ph=g['projectedHome'],pa=g['projectedAway'])
                if not series or any(series[-1].get(k)!=point[k] for k in ('h','a','p','field','ph','pa')): series.append(point)
            elif series and g['winner']:
                point=dict(t=now,h=g['hp'],a=g['ap'],p=None,field=None,ph=None,pa=None,final=True)
                if not series[-1].get('final') or any(series[-1].get(k)!=point[k] for k in ('h','a')): series.append(point)
            if series: previous[key]=series
        if previous: old[y]=previous
    return old

UTC = datetime.timezone.utc
PACIFIC = ZoneInfo("America/Los_Angeles")
CORE_VIEWS = ['mTeam','mMatchup','mSettings','mStandings','mStatus','mScoreboard']

def get_data():
    if not P.exists():
        return {}
    d = json.loads(P.read_text())
    # Do not silently replace an invalid archive or discard its history.
    if not isinstance(d.get('seasons'), dict) or not d['seasons']:
        raise RuntimeError('Archive is missing seasons; refusing to overwrite it')
    if not isinstance(d.get('snapshots', {}), dict):
        raise RuntimeError('Invalid snapshot history; refusing to overwrite it')
    return d

def age_minutes(timestamp, now):
    try:
        return max(0, (now - datetime.datetime.fromisoformat(timestamp)).total_seconds()/60)
    except (TypeError, ValueError):
        return float('inf')

def offseason(now,data):
    local = now.astimezone(PACIFIC)
    current = data.get('seasons', {})
    last = current[max(current)] if current else {}
    return 2 <= local.month <= 7 or (local.month == 1 and last.get('final'))

def interval_minutes(now,data):
    local=now.astimezone(PACIFIC)
    if offseason(now,data):
        return 60 * 60
    if not 8 <= local.hour < 24:
        return 60
    if local.weekday() in (0,3,4,5,6):
        return 5
    return 15

def gate(now=None):
    now = now or datetime.datetime.now(UTC)
    data = get_data()
    wait = interval_minutes(now, data)
    bootstrap = pathlib.Path(os.environ.get('RUNNER_TEMP','/tmp')) / 'sand-munk-bootstrap'
    forced = os.environ.get('FORCE','false').lower() == 'true' or bootstrap.exists()
    age = age_minutes(data.get('updated'), now)
    local=now.astimezone(PACIFIC)
    eligible=not offseason(now,data) or (local.weekday() in (2,5) and local.hour>=8)
    due = forced or (eligible and age >= wait - 0.5)
    print(f'Cadence: {wait} min; archive age: {age:.1f} min; publish: {due}')
    with open(os.environ['GITHUB_OUTPUT'], 'a') as f:
        f.write(f'publish={str(due).lower()}\n')

def fetch(y, views):
    if not os.environ.get('ESPN_SWID') or not os.environ.get('ESPN_S2'):
        raise RuntimeError('ESPN credentials are missing from GitHub Actions secrets')
    url = f'https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/seasons/{y}/segments/0/leagues/2066960628?' + urllib.parse.urlencode([('view',v) for v in views])
    req = urllib.request.Request(url, headers={'Cookie':f'SWID={os.environ["ESPN_SWID"]}; espn_s2={os.environ["ESPN_S2"]}', 'User-Agent':'Mozilla/5.0', 'Accept':'application/json'})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                d = json.load(r)
            if not isinstance(d,dict):
                raise RuntimeError(f'Unexpected ESPN response for {y}')
            return d
        except urllib.error.HTTPError as e:
            if e.code not in (408,429,500,502,503,504) or attempt==2:
                raise
            print(f'ESPN {y}: HTTP {e.code}; retrying')
        except (urllib.error.URLError,TimeoutError,json.JSONDecodeError):
            if attempt==2:
                raise
            print(f'ESPN {y}: temporary connection or response error; retrying')
        time.sleep(3 * 2**attempt)

def valid_core(d):
    return bool(d.get('teams')) and bool(d.get('schedule'))

def player_index(d):
    result = {}
    for t in d.get('teams',[]):
        for e in (t.get('roster') or {}).get('entries',[]):
            p = (e.get('playerPoolEntry') or {}).get('player') or {}
            pid = p.get('id') or e.get('playerId')
            if pid is not None:
                result[str(pid)] = dict(id=pid, name=p.get('fullName') or None,
                    position=number(p.get('defaultPositionId')), proTeam=number(p.get('proTeamId')))
    return result

def player_data(d):
    # Keep only public-facing football data; never export raw member or cookie fields.
    players = player_index(d)
    draft = []
    for p in (d.get('draftDetail') or {}).get('picks',[]):
        pid,t,overall = p.get('playerId'),p.get('teamId'),p.get('overallPickNumber')
        if pid is None or pid == -1 or t is None or number(overall) is None:
            continue
        draft.append(dict(playerId=pid, teamId=t, overall=overall,
            round=number(p.get('roundId')), roundPick=number(p.get('roundPickNumber')),
            keeper=p.get('keeper') is True))
    rosters = {}
    for t in d.get('teams',[]):
        entries=(t.get('roster') or {}).get('entries')
        if isinstance(entries,list):
            ids = []
            for e in entries:
                player=(e.get('playerPoolEntry') or {}).get('player') or {}
                pid=player.get('id') or e.get('playerId')
                if pid is not None:
                    ids.append(dict(playerId=pid,slot=number(e.get('lineupSlotId'))))
            rosters[str(t['id'])]=ids
    return dict(draft=sorted(draft,key=lambda p:p['overall']),rosters=rosters,players=players)

def draft_player_names(y, ids):
    # ESPN's undocumented season player directory is optional. Keep only names for our draft.
    url=f'https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/seasons/{y}/players?scoringPeriodId=0&view=players_wl'
    req=urllib.request.Request(url,headers={'Accept':'application/json','User-Agent':'Mozilla/5.0','X-Fantasy-Filter':'{"filterActive":null}'})
    try:
        with urllib.request.urlopen(req,timeout=20) as r:
            records=json.load(r)
        if not isinstance(records,list): return {}
        return {str(p['id']):dict(id=p['id'],name=p['fullName'],position=number(p.get('defaultPositionId')),proTeam=number(p.get('proTeamId'))) for p in records if isinstance(p,dict) and str(p.get('id')) in ids and p.get('fullName')}
    except (urllib.error.URLError,TimeoutError,ValueError,KeyError,TypeError):
        print(f'Optional NFL player directory unavailable for {y}; retaining IDs')
        return {}

# Commissioner-confirmed 2026 in-person snake draft order.
# Team IDs are scoped to the 2026 season, so team renames do not change draft slots.
DRAFT_ORDER_2026 = (7, 1, 2, 8, 6, 11, 4, 3, 10, 9)
DRAFT_ROUNDS_2026 = 16

def correct_draft_2026(picks):
    """Return corrected copies, or None if the received draft is incomplete/ambiguous."""
    if not isinstance(picks,list) or len(picks) != len(DRAFT_ORDER_2026)*DRAFT_ROUNDS_2026:
        return None
    seen=set()
    players=set()
    corrected=[]
    for p in picks:
        if not isinstance(p,dict):
            return None
        team,r,player=p.get('teamId'),p.get('round'),p.get('playerId')
        if team not in DRAFT_ORDER_2026 or not isinstance(r,int) or isinstance(r,bool) or not 1<=r<=DRAFT_ROUNDS_2026 or player is None or player == -1:
            return None
        if (r,team) in seen or player in players:
            return None
        seen.add((r,team))
        players.add(player)
        slot=DRAFT_ORDER_2026.index(team)+1
        round_pick=slot if r%2 else len(DRAFT_ORDER_2026)+1-slot
        overall=(r-1)*len(DRAFT_ORDER_2026)+round_pick
        corrected.append({**p,'espnOverall':p.get('espnOverall',p.get('overall')),
            'espnRoundPick':p.get('espnRoundPick',p.get('roundPick')),
            'overall':overall,'roundPick':round_pick})
    return sorted(corrected,key=lambda p:p['overall'])

def apply_draft_order_overrides(seasons):
    season=seasons.get('2026')
    if not season or not season.get('playerData'):
        return
    data=season['playerData']
    result=correct_draft_2026(data.get('draft'))
    if result is None:
        data.pop('draftOrderCorrection',None)
        print('2026 draft order correction waiting for a complete draft; ESPN source retained')
        return
    data['draft']=result
    data['draftOrderCorrection']={'season':2026,'type':'snake','rounds':DRAFT_ROUNDS_2026,
        'teamIds':list(DRAFT_ORDER_2026),'source':'Commissioner-confirmed offline draft order',
        'originalPickNumbersPreserved':True}
    print('2026 draft order corrected: 160 picks, player and team assignments unchanged')

def enrich(y,s,now,current):
    previous = s.get('playerData') or {}
    wait = 6*60 if current else 7*24*60
    if age_minutes(previous.get('attemptedAt'),now) < wait:
        return
    s['playerData']={**previous,'attemptedAt':now.isoformat()}
    try:
        d = fetch(y,['mDraftDetail','mRoster','mTeam'])
        extra=player_data(d)
        if not extra['draft'] and not extra['rosters']:
            print(f'Optional player views unavailable for {y}; retained previous records')
            return
        # Preserve historical names and draft picks if the API omits an optional view.
        merged={**s['playerData']}
        if extra['draft']:
            # A temporary partial API response must not erase the verified 2026 draft.
            if y==2026 and correct_draft_2026(previous.get('draft')) is not None and correct_draft_2026(extra['draft']) is None:
                print('2026 partial draft response ignored; retained complete previous draft')
            else:
                merged['draft']=extra['draft']
        if extra['rosters']:
            merged['rosters']={**previous.get('rosters',{}),**extra['rosters']}
            merged['rostersObservedAt']=now.isoformat()
            observed={k:list(v) for k,v in previous.get('observedPlayers',{}).items()}
            for team,entries in extra['rosters'].items():
                observed[team]=sorted(set(observed.get(team,[])) | {e['playerId'] for e in entries}, key=str)
            merged['observedPlayers']=observed
        merged['players']={**previous.get('players',{})}
        for pid,details in extra['players'].items():
            merged['players'][pid]={**merged['players'].get(pid,{}),**{k:v for k,v in details.items() if v is not None}}
        # Drafted players who were later dropped may no longer appear in current rosters.
        missing={str(p['playerId']) for p in merged.get('draft',[]) if not merged['players'].get(str(p['playerId']),{}).get('name')}
        if missing and age_minutes(previous.get('nameLookupAt'),now)>=7*24*60:
            merged['players'].update(draft_player_names(y,missing))
            merged['nameLookupAt']=now.isoformat()
        merged['checked']=now.isoformat()
        s['playerData']=merged
        print(f'Player data {y}: {len(merged.get("draft",[]))} draft picks, {len(merged.get("rosters",{}))} roster observations')
    except (urllib.error.URLError,TimeoutError,ValueError,RuntimeError,TypeError,KeyError) as e:
        # Exploratory/optional data must not stop scoreboard publication.
        print(f'Optional player data unavailable for {y}: {type(e).__name__}; previous records kept')

def main(now=None):
    now=now or datetime.datetime.now(UTC)
    local=now.astimezone(PACIFIC)
    old=get_data()
    seasons=old.get('seasons',{})
    target=local.year-(local.month<3)
    existing=max(map(int,seasons),default=2022)
    latest=max(target,existing)
    # Refresh the most recent existing season first, then probe the upcoming season.
    # Completed older seasons remain in the archive without making repeated requests.
    for y in range(2023,latest+1):
        previous=seasons.get(str(y))
        if previous and previous.get('final') and y < existing:
            continue
        try:
            d=fetch(y,CORE_VIEWS)
        except urllib.error.HTTPError as e:
            if y>existing and y==latest and e.code==404 and seasons and local.month<9:
                print(f'Upcoming season {y} not yet available; keeping the existing archive')
                break
            raise
        if not valid_core(d):
            if y>existing and y==latest and seasons and local.month<9:
                print(f'Upcoming season {y} does not have a complete schedule yet')
                break
            raise RuntimeError(f'Incomplete season {y}; archive not changed')
        s=normalize(d,y,y if y>=existing else existing)
        if previous:
            if previous.get('playerData'): s['playerData']=previous['playerData']
            # Protect against a temporary incomplete ESPN response.
            if len(s['teams'])<len(previous['teams']) or len(s['games'])<len(previous['games']):
                raise RuntimeError(f'ESPN returned fewer teams/matchups for {y}; archive not changed')
            previous_games={(g['week'],g['home'],g['away']):g for g in previous['games']}
            new_games={(g['week'],g['home'],g['away']):g for g in s['games']}
            if any(g.get('winner') and (k not in new_games or not new_games[k].get('winner')) for k,g in previous_games.items()):
                raise RuntimeError(f'ESPN omitted finalized matchups for {y}; archive not changed')
        seasons[str(y)]=s
    if not seasons:
        raise RuntimeError('No league data available')
    # Backfill optional views one older season per sync; active season refreshes every 6h.
    current=max(seasons)
    enrich(int(current),seasons[current],now,True)
    older=[y for y in sorted(seasons) if y!=current and age_minutes((seasons[y].get('playerData') or {}).get('attemptedAt'),now)>=7*24*60]
    if older:
        enrich(int(older[0]),seasons[older[0]],now,False)
    apply_draft_order_overrides(seasons)
    snapshots=archive(seasons,now.isoformat(),old.get('snapshots',{}))
    result={**old,'updated':now.isoformat(),'seasons':seasons,'snapshots':snapshots,'schemaVersion':247}
    tmp=P.with_suffix('.tmp')
    tmp.write_text(json.dumps(result,separators=(',',':'),allow_nan=False))
    tmp.replace(P)
    print(f'Archive saved: {len(seasons)} seasons; {sum(len(v) for v in snapshots.values())} recorded matchup timelines')

if __name__=='__main__':
    if '--gate' in sys.argv:
        gate()
    else:
        main()
