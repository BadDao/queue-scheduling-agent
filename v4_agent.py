"""V4: per-dispatch FIFO-anchored local rollout with uncertainty scenarios."""
import heapq,math,statistics,time
from collections import deque,Counter
from queue_lab import Visible,cvar,metrics,audit,quantile
from final_agent import simulate_final

class LocalPlanner:
    def __init__(self,method='v4',margin=.005):
        self.method=method;self.margin=margin
        self.memory=[deque(maxlen=128) for _ in range(3)]
        self.logs=[];self.tick=0;self.changes=0;self.bypass=0;self.head=None
        self.fallbacks=Counter()
    @staticmethod
    def bucket(estimate):return 0 if estimate<2 else (1 if estimate<8 else 2)
    def arrive(self,j):pass
    def complete(self,j,service,response):
        self.memory[self.bucket(j.estimate)].append(max(.1,min(10.,service/j.estimate)))
    def predictions(self,j):
        history=self.memory[self.bucket(j.estimate)];weight=len(history)/(len(history)+20.)
        qs=(.2,.5,.8) if self.method!='v4_no_uncertainty' else (.5,)*3
        prior=(.8,1.,1.3) if self.method!='v4_no_uncertainty' else (1.,)*3
        return [max(.1,j.estimate*((1-weight)*p+weight*(quantile(history,q) if history else p))) for p,q in zip(prior,qs)]
    def choose(self,pending,now,running,servers=4):
        ordered=sorted(pending,key=lambda j:(j.arrival,j.id));oldest=ordered[0]
        if self.head!=oldest.id:self.head=oldest.id;self.bypass=0
        selected=oldest.id;reason='no_gain';record=None
        if len(ordered)>1 and self.bypass<2:
            pool=ordered[:32];candidates=pool[:4]
            forecasts={j.id:self.predictions(j) for j in pool}
            run_forecasts=[(j,start,self.predictions(j)) for j,start in running]
            def rollout(identity,scenario):
                lanes=[0.]*(servers-len(running))
                responses=[]
                for j,start,pred in run_forecasts:
                    remaining=max(.1,pred[scenario]-(now-start));lanes.append(remaining)
                    responses.append(now+remaining-j.arrival)
                heapq.heapify(lanes);waits=[]
                plan=[next(j for j in pool if j.id==identity)]+[j for j in pool if j.id!=identity]
                for j in plan:
                    free=heapq.heappop(lanes);finish=free+forecasts[j.id][scenario]
                    waits.append(now+free-j.arrival);responses.append(now+finish-j.arrival)
                    heapq.heappush(lanes,finish)
                return (cvar(responses),statistics.mean(responses),max(waits))
            baseline=[rollout(oldest.id,k) for k in range(3)]
            best=0.;details=[]
            for candidate in candidates[1:]:
                estimates=[rollout(candidate.id,k) for k in range(3)]
                gains=[(b[0]-v[0])/max(.1,b[0]) for b,v in zip(baseline,estimates)]
                wait_ok=all(v[2]<=b[2]+.5 for b,v in zip(baseline,estimates))
                mean_ok=all(v[1]<=b[1]*1.01 for b,v in zip(baseline,estimates))
                feasible=wait_ok and mean_ok
                if self.method=='v4_no_wait_gate':feasible=mean_ok
                gain=min(gains)
                accepted=feasible and gain>self.margin and gain>best
                details.append(dict(request=candidate.id,scenario_gains=gains,wait_ok=wait_ok,mean_ok=mean_ok,accepted=accepted))
                if accepted:selected=candidate.id;best=gain;reason='robust_local_gain'
            record=dict(event='local_plan',dispatch=self.tick,time=now,queue=len(pending),horizon=len(pool),head=oldest.id,selected=selected,baseline=baseline,candidates=details,history_counts=[len(h) for h in self.memory],margin=self.margin)
        elif self.bypass>=2:reason='bypass_limit'
        else:reason='single_request'
        if selected!=oldest.id:self.bypass+=1;self.changes+=1
        else:self.fallbacks[reason]+=1
        if record is not None and (selected!=oldest.id or self.tick%32==0):self.logs.append(record)
        self.tick+=1
        return selected,'local' if selected!=oldest.id else 'fifo'

def simulate_v4(jobs,method='v4',servers=4,margin=.005):
    if not method.startswith('v4'):return simulate_final(jobs,method,servers)
    begun=time.perf_counter();agent=LocalPlanner(method,margin)
    public={j.id:Visible(j.id,j.arrival,j.tenant,j.estimate) for j in jobs};private={j.id:j for j in jobs}
    pending={};active=[];running={};rows=[];cursor=0;ticket=0
    while cursor<len(jobs) or pending or active:
        now=min(jobs[cursor].arrival if cursor<len(jobs) else math.inf,active[0][0] if active else math.inf)
        while active and active[0][0]<=now:
            finish,_,identity,start,tool=heapq.heappop(active);j=private[identity];del running[identity]
            response=finish-j.arrival;agent.complete(public[identity],finish-start,response)
            rows.append(dict(id=j.id,tenant=j.tenant,arrival=j.arrival,estimate=j.estimate,service=j.service,start=start,finish=finish,wait=start-j.arrival,response=response,tool=tool))
        while cursor<len(jobs) and jobs[cursor].arrival<=now:
            j=public[jobs[cursor].id];pending[j.id]=j;cursor+=1
        while pending and len(active)<servers:
            identity,tool=agent.choose(list(pending.values()),now,list(running.values()),servers)
            del pending[identity];j=private[identity];running[identity]=(public[identity],now)
            heapq.heappush(active,(now+j.service,ticket,identity,now,tool));ticket+=1
    rows.sort(key=lambda r:r['id'])
    result=dict(method=method,servers=servers,n=len(jobs),metrics=metrics(rows,jobs[-1].arrival,sum(j.service for j in jobs),servers),requests=rows,events=agent.logs,guard_overrides=0,switches=agent.changes,tools=dict(Counter(r['tool'] for r in rows)),seconds=time.perf_counter()-begun,local_changes=agent.changes,fallbacks=dict(agent.fallbacks))
    assert audit(result);return result
