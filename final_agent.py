"""V3: causal service calibration, visible-queue rollouts and adaptive aging."""
import heapq, math, statistics, time
from collections import Counter
from queue_lab import Visible, Scheduler, cvar, metrics, audit

class Planner:
    def __init__(self,method,servers):
        self.method=method;self.servers=servers;self.ratio=[1.]*3
        self.arrived=[0.]*3;self.served=[0.]*3;self.logs=[];self.tick=0
        self.selected='fifo';self.overrides=0;self.switches=0;self.errors=[]
    def arrive(self,j):self.arrived[j.tenant]+=j.estimate
    def predict(self,j):return max(.1,j.estimate*(self.ratio[j.tenant] if self.method!='v3_no_calibration' else 1.))
    def complete(self,j,service,response):
        self.errors.append(abs(self.predict(j)-service))
        observed=max(.25,min(4.,service/j.estimate))
        self.ratio[j.tenant]=.9*self.ratio[j.tenant]+.1*observed
    def pick(self,pending,now,tool,served=None):
        if tool=='fifo':return min(pending,key=lambda j:(j.arrival,j.id))
        if tool=='short':return min(pending,key=lambda j:(self.predict(j),j.arrival,j.id))
        if tool=='hrrn':return max(pending,key=lambda j:(1+(now-j.arrival)/self.predict(j),-j.id))
        served=self.served if served is None else served
        return min(pending,key=lambda j:(served[j.tenant]/max(.1,self.arrived[j.tenant]),j.arrival,j.id))
    def choose(self,pending,now,running):
        oldest=min(pending,key=lambda j:(j.arrival,j.id))
        if self.tick%16==0:
            # A bounded visible horizon. No future arrivals or private finish times.
            pool={j.id:j for j in sorted(pending,key=lambda j:(j.arrival,j.id))[:24]}
            pool.update({j.id:j for j in sorted(pending,key=lambda j:(self.predict(j),j.id))[:8]})
            scores={}
            for tool in ('fifo','short','hrrn','fair'):
                todo=list(pool.values());lanes=[0.]*(self.servers-len(running))
                lanes += [max(.1,self.predict(j)-(now-start)) for j,start in running]
                heapq.heapify(lanes);responses=[];served=self.served[:]
                while todo:
                    free=heapq.heappop(lanes);j=self.pick(todo,now+free,tool,served)
                    finish=free+self.predict(j);responses.append(now+finish-j.arrival)
                    heapq.heappush(lanes,finish);todo.remove(j);served[j.tenant]+=j.estimate
                scores[tool]=cvar(responses)+.15*statistics.mean(responses)
            selected=min(scores,key=scores.get);self.switches+=selected!=self.selected;self.selected=selected
            self.logs.append({'event':'rollout','dispatch':self.tick,'time':now,'queue':len(pending),'horizon':len(pool),'scores':scores,'selected':selected,'calibration':self.ratio[:]})
        threshold=max(30.,4*statistics.median(self.predict(j) for j in pending))
        if self.method!='v3_no_guard' and now-oldest.arrival>threshold:
            j=oldest;tool='guard';self.overrides+=1
        else:tool=self.selected;j=self.pick(pending,now,tool)
        self.tick+=1;self.served[j.tenant]+=j.estimate
        return j.id,tool

def simulate_final(jobs,method,servers=4):
    begun=time.perf_counter();new=method.startswith('v3')
    agent=Planner(method,servers) if new else Scheduler(method)
    public={j.id:Visible(j.id,j.arrival,j.tenant,j.estimate) for j in jobs}
    private={j.id:j for j in jobs};pending={};active=[];running={};rows=[];cursor=0;ticket=0
    while cursor<len(jobs) or pending or active:
        now=min(jobs[cursor].arrival if cursor<len(jobs) else math.inf,active[0][0] if active else math.inf)
        while active and active[0][0]<=now:
            finish,_,identity,start,tool=heapq.heappop(active);j=private[identity];del running[identity]
            response=finish-j.arrival
            rows.append(dict(id=j.id,tenant=j.tenant,arrival=j.arrival,estimate=j.estimate,service=j.service,start=start,finish=finish,wait=start-j.arrival,response=response,tool=tool))
            if new:agent.complete(public[identity],finish-start,response)
            else:agent.feedback(tool,response)
        while cursor<len(jobs) and jobs[cursor].arrival<=now:
            j=public[jobs[cursor].id];pending[j.id]=j;agent.arrive(j);cursor+=1
        while pending and len(active)<servers:
            args=(list(pending.values()),now)
            identity,tool=agent.choose(*args,list(running.values())) if new else agent.choose(*args)
            del pending[identity];j=private[identity]
            running[identity]=(public[identity],now)
            heapq.heappush(active,(now+j.service,ticket,identity,now,tool));ticket+=1
    rows.sort(key=lambda r:r['id'])
    result=dict(method=method,servers=servers,n=len(jobs),metrics=metrics(rows,jobs[-1].arrival,sum(j.service for j in jobs),servers),requests=rows,events=agent.logs,guard_overrides=agent.overrides,switches=agent.switches,tools=dict(Counter(r['tool'] for r in rows)),seconds=time.perf_counter()-begun)
    if new:result['calibration_mae']=statistics.mean(agent.errors)
    assert audit(result)
    return result
