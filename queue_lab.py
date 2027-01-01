"""Non-preemptive multiserver queue and causal, delayed-feedback research agents.
Search/simulation require only Python's standard library. Time units are abstract.
"""
from dataclasses import dataclass
from collections import deque, Counter
import heapq
import math
import random
import statistics
import time

TOOLS = ('fifo', 'short', 'hrrn', 'fair')
METHODS = TOOLS + ('v1', 'window', 'v2')


@dataclass(frozen=True)
class Request:
    id: int
    arrival: float
    tenant: int
    estimate: float
    service: float  # private to the simulator; never passed to scheduler


@dataclass(frozen=True)
class Visible:
    id: int
    arrival: float
    tenant: int
    estimate: float


def workload(scenario, seed, n=4000, servers=4, load=.88):
    if scenario not in ('stationary', 'burst', 'drift', 'noisy'):
        raise ValueError(scenario)
    rng = random.Random(seed)
    raw, gaps = [], []
    for i in range(n):
        phase = i/n
        tenant = rng.choices(range(3), weights=[.65, .25, .1] if phase < .5 or scenario != 'drift'
                             else [.1, .25, .65])[0]
        size = rng.choices([1., 4., 12.], weights=[.75, .2, .05])[0]
        if scenario == 'drift' and phase >= .5:
            size *= [1., 2., 3.][tenant]
        service = size*rng.lognormvariate(-.5*.25**2, .25)
        if rng.random() < .02:
            service += min(50., 6*rng.paretovariate(1.8))
        # Arrival-block-correlated disruption, not a hardware GC model.
        if scenario == 'burst' and (i//200) % 5 == 2:
            service *= 1.8
        error = .9 if scenario == 'noisy' else .2
        estimate = max(.1, size*rng.lognormvariate(-.5*error**2, error))
        gap = rng.expovariate(1.)
        if scenario == 'burst':
            gap *= .2 if (i//200) % 5 == 2 else 1.2
        gaps.append(gap)
        raw.append((tenant, estimate, service))
    # Offline workload calibration sets the realised offered load exactly.
    # This information is NOT observable by the scheduling agent.
    scale = sum(s for _, _, s in raw)/(servers*load*sum(gaps))
    now, jobs = 0., []
    for i, (gap, (tenant, estimate, service)) in enumerate(zip(gaps, raw)):
        now += gap*scale
        jobs.append(Request(i, now, tenant, estimate, service))
    return jobs


def quantile(values, q):
    xs = sorted(values)
    if not xs:
        return 0.
    pos = (len(xs)-1)*q
    i = int(pos)
    return xs[i]+(xs[min(i+1, len(xs)-1)]-xs[i])*(pos-i)


def cvar(values, alpha=.95):
    """Exact empirical upper-tail CVaR via fractional weight at the boundary."""
    if not values or not 0 <= alpha < 1:
        raise ValueError('nonempty sample and 0<=alpha<1 required')
    xs = sorted(values, reverse=True)
    mass = len(xs)*(1-alpha)
    full = int(mass)
    fraction = mass-full
    return (sum(xs[:full]) + (fraction*xs[full] if full < len(xs) else 0))/mass


class Scheduler:
    def __init__(self, method, window=512, aging=30., exploration=.6, block=32):
        if method not in METHODS:
            raise ValueError(method)
        self.method, self.window, self.aging = method, window, aging
        self.exploration, self.block = exploration, block
        self.memory = deque()
        self.total_n, self.total_r = [0]*4, [0.]*4
        self.arrived, self.served = [0.]*3, [0.]*3
        self.selected, self.tick, self.completed = 0, 0, 0
        self.switches, self.overrides = 0, 0
        self.logs = []

    def arrive(self, visible):
        self.arrived[visible.tenant] += visible.estimate

    def feedback(self, tool, response):
        if tool == 'guard':
            return
        # Bounded tail-sensitive surrogate, not an unbiased CVaR estimator.
        r = 1-min(1., (response/40.)**2)
        j = TOOLS.index(tool)
        self.total_n[j] += 1
        self.total_r[j] += r
        self.completed += 1
        self.memory.append((j, r))
        while len(self.memory) > self.window:
            self.memory.popleft()

    def choose(self, pending, now):
        scores, ns = None, None
        if self.method in TOOLS:
            tool = self.method
        else:
            if self.tick % self.block == 0:
                if self.method in ('window', 'v2'):
                    ns, rs = [0]*4, [0.]*4
                    for j, r in self.memory:
                        ns[j] += 1
                        rs[j] += r
                else:
                    ns, rs = self.total_n[:], self.total_r[:]
                # Unobserved tools explored round-robin while feedback is pending.
                unobserved = [i for i, v in enumerate(ns) if not v]
                scores = [rs[i]/ns[i]+self.exploration*math.sqrt(math.log(2+sum(ns))/ns[i])
                          if ns[i] else None for i in range(4)]
                arm = unobserved[(self.tick//self.block) % len(unobserved)] if unobserved else max(range(4), key=lambda i: scores[i])
                self.switches += arm != self.selected
                self.selected = arm
                self.logs.append({'event': 'plan', 'dispatch': self.tick, 'time': now,
                                  'queue': len(pending), 'completed_feedback': self.completed,
                                  'tool': TOOLS[arm], 'counts': ns, 'indices': scores,
                                  'memory_mode': 'all' if self.method == 'v1' else 'window'})
            tool = TOOLS[self.selected]
        oldest = min(pending, key=lambda j: (j.arrival, j.id))
        if self.method == 'v2' and now-oldest.arrival > self.aging:
            job, tool = oldest, 'guard'
            self.overrides += 1
            if self.overrides <= 20 or self.overrides % 100 == 0:
                self.logs.append({'event': 'age_guard', 'dispatch': self.tick, 'time': now,
                                  'oldest_wait': now-oldest.arrival, 'request': job.id})
        elif tool == 'fifo':
            job = oldest
        elif tool == 'short':
            job = min(pending, key=lambda j: (j.estimate, j.arrival, j.id))
        elif tool == 'hrrn':
            job = max(pending, key=lambda j: (1+(now-j.arrival)/j.estimate, -j.id))
        else:
            job = min(pending, key=lambda j: (self.served[j.tenant]/max(.1, self.arrived[j.tenant]), j.arrival, j.id))
        self.served[job.tenant] += job.estimate
        self.tick += 1
        return job.id, tool


def metrics(rows, arrival_end, busy_time, servers):
    response = [r['response'] for r in rows]
    wait = [r['wait'] for r in rows]
    per_tenant = [statistics.mean(r['response']/max(r['estimate'], 1.) for r in rows if r['tenant'] == t)
                  for t in sorted({r['tenant'] for r in rows})]
    end = max(r['finish'] for r in rows)
    return {'mean': statistics.mean(response), 'p95': quantile(response, .95),
            'p99': quantile(response, .99), 'cvar95': cvar(response),
            'max_wait': max(wait), 'late_fraction': sum(t > 40 for t in response)/len(response),
            'tenant_slowdown_ratio': max(per_tenant)/min(per_tenant),
            'tenant_mean_slowdown': per_tenant,
            'throughput': len(rows)/end, 'utilization': busy_time/(servers*end),
            'offered_load': busy_time/(servers*arrival_end) if arrival_end > 0 else None}


def simulate(jobs, method, servers=4, window=512, aging=30.):
    if not jobs or servers < 1 or any(j.service <= 0 or j.estimate <= 0 for j in jobs):
        raise ValueError('positive nonempty instance required')
    if sorted(j.id for j in jobs) != list(range(len(jobs))) or list(jobs) != sorted(jobs, key=lambda j: (j.arrival, j.id)):
        raise ValueError('jobs must have consecutive IDs and sorted arrivals')
    started = time.perf_counter()
    scheduler = Scheduler(method, window, aging)
    public = {j.id: Visible(j.id, j.arrival, j.tenant, j.estimate) for j in jobs}
    private = {j.id: j for j in jobs}
    pending, active, rows = {}, [], []
    next_job, now, ticket = 0, 0., 0
    while next_job < len(jobs) or pending or active:
        next_arrival = jobs[next_job].arrival if next_job < len(jobs) else math.inf
        next_finish = active[0][0] if active else math.inf
        now = min(next_arrival, next_finish)
        # Process all completions first, then arrivals at this timestamp.
        while active and active[0][0] <= now:
            finish, _, request_id, start, tool = heapq.heappop(active)
            j = private[request_id]
            row = {'id': j.id, 'tenant': j.tenant, 'arrival': j.arrival, 'estimate': j.estimate,
                   'service': j.service, 'start': start, 'finish': finish,
                   'wait': start-j.arrival, 'response': finish-j.arrival, 'tool': tool}
            rows.append(row)
            scheduler.feedback(tool, row['response'])
        while next_job < len(jobs) and jobs[next_job].arrival <= now:
            j = public[jobs[next_job].id]
            pending[j.id] = j
            scheduler.arrive(j)
            next_job += 1
        while pending and len(active) < servers:
            request_id, tool = scheduler.choose(list(pending.values()), now)
            del pending[request_id]
            j = private[request_id]
            heapq.heappush(active, (now+j.service, ticket, request_id, now, tool))
            ticket += 1
    rows.sort(key=lambda r: r['id'])
    return {'method': method, 'servers': servers, 'n': len(jobs),
            'metrics': metrics(rows, jobs[-1].arrival, sum(j.service for j in jobs), servers),
            'seconds': time.perf_counter()-started, 'window': window, 'aging': aging,
            'switches': scheduler.switches, 'guard_overrides': scheduler.overrides,
            'tools': dict(Counter(r['tool'] for r in rows)), 'events': scheduler.logs, 'requests': rows}


def audit(result):
    rows = result['requests']
    assert len(rows) == result['n'] and len({r['id'] for r in rows}) == result['n']
    events = []
    for r in rows:
        assert r['start'] >= r['arrival'] and r['service'] > 0
        assert math.isclose(r['finish']-r['start'], r['service'], rel_tol=1e-9)
        assert math.isclose(r['response'], r['wait']+r['service'], rel_tol=1e-9)
        events.extend([(r['start'], 1), (r['finish'], -1)])
    concurrent = 0
    for _, delta in sorted(events):
        concurrent += delta
        assert 0 <= concurrent <= result['servers']
    assert concurrent == 0
    return True
