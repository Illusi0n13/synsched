import sys
sys.path.insert(0,'src')
from synsched.compiler.core import Compiler,Lexer,CompileError
from synsched.scheduler.sim import Simulator
from synsched.integration.workload import from_metadata
from synsched.web import create_app

def test_compile_and_metadata_changes():
 c=Compiler(); a=c.compile('program A { compute(2); }'); b=c.compile('program A { compute(5); }')
 assert a['ok'] and b['metadata']['cpu_work_units']>a['metadata']['cpu_work_units']
def test_input_pipeline():
 c=Compiler().compile('program A { let x = read_input(); compute(2); write_output(x); }')
 assert c['ok']; p=from_metadata(c['metadata']); assert len(p['bursts'])==4

def test_semantic_and_lex_errors():
 assert not Compiler().compile('program A { x = 1; }')['ok']
 try: Lexer('@').scan(); assert False
 except CompileError: pass

def test_fcfs_metrics():
 r=Simulator().run([{'pid':'A','arrival':0,'bursts':[4]},{'pid':'B','arrival':1,'bursts':[2]}],'FCFS')
 assert r['processes'][1]['waiting_time']==3 and r['metrics']['duration']==6

def test_rr_and_io():
 r=Simulator().run([{'pid':'A','arrival':0,'bursts':[2,3,2]},{'pid':'B','arrival':0,'bursts':[4]}],'RR',2)
 assert r['processes'][0]['completion'] is not None and r['metrics']['cpu_busy_time']==8

def test_flask_api():
 c=create_app().test_client(); assert c.get('/api/health').json['status']=='ok'
 assert c.post('/api/compile',json={'source':'program X { compute(1); }'}).json['ok']
 r=c.post('/api/simulate',json={'mode':'compiler','programs':[{'source':'program X { compute(1); }'}]}); assert r.status_code==200
