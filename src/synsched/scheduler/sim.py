"""Deterministic event-driven scheduling simulator."""
from dataclasses import dataclass,field
import heapq

@dataclass
class Proc:
    pid:str; arrival:int; priority:int; bursts:list; state:str='NEW'; idx:int=0; rem:int=0
    first:int|None=None; completion:int|None=None; ready_since:int|None=None; waiting:int=0; response:int|None=None
    def __post_init__(self): self.bursts=[int(x) for x in self.bursts if int(x)>0]; self.rem=self.bursts[0] if self.bursts else 0

class Simulator:
 def run(self,processes,algorithm='FCFS',quantum=3,context_switch=0):
    ps=[Proc(str(p['pid']),int(p.get('arrival',0)),int(p.get('priority',0)),p['bursts']) for p in processes]
    if not ps: raise ValueError('At least one process is required')
    if any(p.arrival<0 or any(int(x)<0 for x in source['bursts']) for p,source in zip(ps,processes)):  raise ValueError('Times must be non-negative')
    alg=algorithm.upper(); valid={'FCFS','SJF','SRTF','ROUND_ROBIN','RR','PRIORITY','ADAPTIVE'}
    if alg not in valid: raise ValueError('Unknown scheduling algorithm')
    if alg in ('RR','ROUND_ROBIN') and quantum<=0: raise ValueError('Quantum must be positive')
    t=0; busy=0; switches=0; timeline=[]; ready=[]; current=None; slice_left=quantum; last_pid=None
    def record(start,end,pid,kind='cpu'):
      if end>start: timeline.append({'start':start,'end':end,'pid':pid,'kind':kind})
    while any(p.completion is None for p in ps):
      # Process all arrivals and I/O completions at this time.
      for p in ps:
       if p.state=='NEW' and p.arrival<=t:
        p.state='READY'; p.ready_since=t; ready.append(p)
       elif p.state=='WAITING' and getattr(p,'io_done',10**18)<=t:
        p.state='READY'; p.ready_since=t; ready.append(p)
      if current and alg=='SRTF' and any(x.rem<current.rem for x in ready):
       current.state='READY'; current.ready_since=t; ready.append(current); current=None
      if current is None and ready:
       if alg in ('SJF','SRTF'): chosen=min(ready,key=lambda p:(p.rem,p.arrival,p.pid))
       elif alg=='PRIORITY': chosen=min(ready,key=lambda p:(p.priority,p.arrival,p.pid))
       elif alg=='ADAPTIVE': chosen=min(ready,key=lambda p:(p.priority if p.bursts and p.bursts[0]>20 else p.rem,p.arrival,p.pid))
       else: chosen=min(ready,key=lambda p:(p.arrival,p.pid))
       ready.remove(chosen); chosen.waiting+=t-chosen.ready_since; chosen.ready_since=None; chosen.state='RUNNING'; current=chosen
       if chosen.first is None: chosen.first=t; chosen.response=t-chosen.arrival
       if last_pid is not None and last_pid!=chosen.pid:
        switches+=1
        if context_switch:
         record(t,t+context_switch,None,'context'); t+=context_switch
       slice_left=quantum
      if current is None:
       future=[p.arrival for p in ps if p.state=='NEW']+[p.io_done for p in ps if p.state=='WAITING']
       if not future: break
       nt=min(x for x in future if x>t); record(t,nt,None,'idle'); t=nt; continue
      next_external=[p.arrival for p in ps if p.state=='NEW' and p.arrival>t]+[p.io_done for p in ps if p.state=='WAITING' and p.io_done>t]
      step=min(current.rem, slice_left if alg in ('RR','ROUND_ROBIN') else current.rem, min(next_external)-t if next_external else current.rem)
      if step<=0: step=1
      record(t,t+step,current.pid); t+=step; busy+=step; current.rem-=step
      if alg in ('RR','ROUND_ROBIN'): slice_left-=step
      if current.rem==0:
       last_pid=current.pid; current.idx+=1
       if current.idx>=len(current.bursts): current.state='TERMINATED'; current.completion=t
       else:
        current.io_done=t+current.bursts[current.idx]; current.state='WAITING'; current.idx+=1
        if current.idx<len(current.bursts): current.rem=current.bursts[current.idx]
        else: current.completion=t; current.state='TERMINATED'
       current=None
      elif alg in ('RR','ROUND_ROBIN') and slice_left==0:
       current.state='READY'; current.ready_since=t; ready.append(current); last_pid=current.pid; current=None
    duration=t; rows=[]
    for p in ps:
      turn=(p.completion-p.arrival) if p.completion is not None else 0
      rows.append({'pid':p.pid,'state':p.state,'arrival':p.arrival,'priority':p.priority,'first_start':p.first,'completion':p.completion,'waiting_time':p.waiting,'turnaround_time':turn,'response_time':p.response or 0})
    n=len(rows)
    return {'algorithm':alg,'processes':rows,'timeline':timeline,'metrics':{'average_waiting_time':sum(x['waiting_time'] for x in rows)/n,'average_turnaround_time':sum(x['turnaround_time'] for x in rows)/n,'average_response_time':sum(x['response_time'] for x in rows)/n,'throughput':n/duration if duration else 0,'cpu_utilization':100*busy/duration if duration else 0,'duration':duration,'cpu_busy_time':busy,'context_switch_count':switches}}
