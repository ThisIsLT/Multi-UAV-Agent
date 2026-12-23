"""Team-specific, data-driven skill interfaces for the bounded virtual world."""
from pathlib import Path
import numpy as np, json, math
from functools import lru_cache
from world import rot,unit,limit,direction,yaw_of,norm
from search_route import assigned,sector
@lru_cache(2)
def role(team):
    name=('search','avoid')[team]+'_team.json'
    return json.loads(Path(__file__).with_name(name).read_text('utf-8-sig'))
def desc(team):
    r=role(team)
    return r['role']+'. '+r['objective']+'\nSkills, tools, triggers and completion criteria\n'+'\n'.join(
        f'{k} uses {v[1]}, {v[0]}. Then {v[2]}' for k,v in r['skills'].items())
def protocol(a):
    team=a.team
    r=role(team)
    near=min((m['d'] for m in a.memory.values() if m['age']<1.6),default=None)
    menu=list(r['skills'])
    if team and near is not None:
        menu=['evade','escape_edge','break_contact'] if near<10 else ['watch','conceal','evade','escape_edge']
    if not team and near is not None and near<=5.:
        menu=['follow','handoff','reacquire']
    context=('Nearest fresh track at %.1f m'%near if near is not None else 'No fresh location')
    return '\n'+context+'. Suggested skills '+','.join(menu)+'. Choose one matching skill and tool based on current evidence. '+ ' '.join(k+' '+v for k,v in r['arguments'].items())+' Return one JSON object in English, for example '+json.dumps(r['schema'])+'. Radio is required and must be "query" or "report".' 
def parse(team,text,allowed):
    try:
        r=json.loads(text);s=role(team)['skills'][r['skill']]
        if s[1]!=r['tool'] or r['turn'] not in (-1,0,1) or r['radio'] not in ('query','report'):return
        if not isinstance(r['focus'],str):return
        group=[k.strip() for k in r['focus'].split(',')] if r['focus'] else []
        if (not team and len(group)>1) or any(k not in allowed for k in group) or len(set(group))!=len(group):return
        return dict(skill=r['skill'],tool=r['tool'],focus=group[0] if group else '',priority=group,
            turn=int(r['turn']),radio=r['radio'],reason=str(r['reason'])[:70])
    except (KeyError,ValueError,TypeError,AttributeError):return
def shade(a,x,y):
    # Public city height map only. Unknown viewing positions are never filled by the simulator.
    return any(a.terrain.floor(x+(y-x)*f)>(x+(y-x)*f)[1] for f in (.13,.25,.38,.5,.62,.75,.87))
def screened(a,turn):
    dests=[]
    for ang in range(0,360,20):
        x=a.p+direction(ang)*36
        x[1]=min(67,max(35,x[1]-5,a.terrain.floor(x)+9))
        if (x<a.lo+8).any() or (x>a.hi-8).any() or a.terrain.floor(x)>x[1]-6:continue
        screen=sum(shade(a,x,x+direction(d)*46) for d in range(0,360,45))
        spread=min([norm(x-p) for j,p,s in a.team_positions()]+[60])
        dests.append((screen*5+min(35,spread)*.35+4*np.cos(np.radians(ang-a.pose['yaw']-turn*75)),x))
    return max(dests,key=lambda x:x[0])[1] if dests else (a.hi+a.lo)/2
def invoke(a):
    r=a.plan;tool=r['tool'];turn=r['turn'];k=r['focus'] or (a.active[0] if a.active else '')
    m=a.memory.get(k)
    entry=dict(key=k if m else '',available=bool(m),observed=len(a.active),text='No valid tracks')
    if m:entry.update(source=m['source'],frame=m['frame'],seq=m['seq'],age=m['age'],distance=round(m['d'],2),text='Found in local memory')
    if tool in ('query_track','query_threat'):
        a.signal='query';entry.update(peers=len(list(a.team_positions())),text='Requested latest visual locations from peers. Awaiting replies.')
    if tool=='scan_sector' or tool=='screen_route' or not m:
        dest=(screened if a.team else sector)(a,turn)
        entry.update(waypoint=dest.round(2).tolist(),text=entry['text']+', '+('assess cover and exit options' if a.team else 'calculate gaps in patrol coverage'))
    if m:
        if tool=='share_load':entry.update(slot=assigned(a),text='Assign viewpoints using delivered positions')
        if tool=='lead_point':
            h=round(min(5,max(0,(m['d']-3.8)/a.cap)),2)
            entry.update(horizon=h,predicted=(m['x']+h*m['v']).round(2).tolist(),text='Predict using filtered local velocity. Update with new observations.')
        if tool=='set_offset':entry.update(radius=3.8,offset=(unit(a.p-m['x'])*3.8).round(3).tolist(),text='Hold relative viewpoint clear of reported peers')
        if tool=='verify_view':entry.update(fov=34 if m['d']>34 else 68,text='Check source frame, direction and range. Select the front field of view by distance.')
        if a.team and tool not in ('screen_route','query_threat'):
            plan=a.flee(m,turn)
            entry.update(velocity=plan.round(3).tolist(),text=role(1)['skills'][r['skill']][2])
    return dict(i=a.i,t=a.t,rid=a.rid,skill=r['skill'],tool=tool,args={k:r[k] for k in ('focus','priority','turn','radio')},result=entry,reason=r['reason'])
