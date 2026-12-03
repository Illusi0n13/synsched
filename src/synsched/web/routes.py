from flask import Blueprint,request,jsonify,render_template,Response
from ..compiler.core import Compiler
from ..scheduler.sim import Simulator
from ..integration.workload import from_metadata
import json,csv,io
bp=Blueprint('app',__name__); compiler=Compiler(); sim=Simulator(); history=[]
@bp.get('/')
def index(): return render_template('index.html')
@bp.get('/api/health')
def health(): return jsonify({'status':'ok','name':'SynSched'})
@bp.get('/api/examples')
def examples(): return jsonify({'examples':{'Mixed workload':'program Mixed { let x = 4; compute(8); read_input(); compute(3); write_output(x); print(x); }','Loop':'program Loop { let total = 0; repeat 8 times { total = total + 5; compute(10); } print(total); }','Input pipeline':'program Pipeline { let data = read_input(); compute(5); write_output(data); }'}})
@bp.post('/api/compile')
def compile_api():
 data=request.get_json(silent=True) or {}; result=compiler.compile(str(data.get('source',''))); return jsonify(result), (200 if result['ok'] else 422)
@bp.post('/api/simulate')
def simulate():
 data=request.get_json(silent=True) or {}; mode=data.get('mode','manual')
 try:
  if mode=='compiler':
   items=data.get('programs',[]); ps=[]
   for i,x in enumerate(items):
    c=compiler.compile(x.get('source',''))
    if not c['ok']: return jsonify({'error':'Compilation failed','diagnostics':c['diagnostics']}),422
    ps.append(from_metadata(c['metadata'],x.get('arrival',0),x.get('priority',0),x.get('pid') or f"P{i+1}"))
  else: ps=data.get('processes',[])
  result=sim.run(ps,data.get('algorithm','FCFS'),int(data.get('quantum',3)),int(data.get('context_switch',0)))
  result['input_processes']=ps; result['mode']=mode; history.append(result); return jsonify(result)
 except (ValueError,KeyError,TypeError) as e: return jsonify({'error':str(e)}),400
@bp.post('/api/compare')
def compare():
 d=request.get_json(silent=True) or {}; results={}
 for a in d.get('algorithms',['FCFS','SJF','SRTF','RR','PRIORITY','ADAPTIVE']):
  try: results[a]=sim.run(d.get('processes',[]),a,int(d.get('quantum',3)),int(d.get('context_switch',0)))
  except ValueError as e: return jsonify({'error':str(e)}),400
 history.extend(results.values()); return jsonify({'results':results})
@bp.get('/api/history')
def get_history(): return jsonify({'runs':history[-25:]})
@bp.post('/api/export')
def export():
 d=request.get_json(silent=True) or {}; fmt=d.get('format','json'); result=d.get('result',{})
 if fmt=='csv':
  out=io.StringIO(); rows=result.get('processes',[])
  w=csv.DictWriter(out,fieldnames=list(rows[0]) if rows else ['pid']); w.writeheader(); w.writerows(rows)
  return Response(out.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=synsched.csv'})
 return Response(json.dumps(result,indent=2),mimetype='application/json',headers={'Content-Disposition':'attachment; filename=synsched.json'})
