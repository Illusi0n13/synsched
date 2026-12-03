"""SynLang lexer, recursive-descent parser, semantic checker and cost analyzer."""
from dataclasses import dataclass, asdict
import json, hashlib

@dataclass
class Token:
    kind:str; value:str; line:int; col:int

class CompileError(Exception):
    def __init__(self,msg,line=1,col=1): self.message=msg; self.line=line; self.col=col; super().__init__(msg)

KEY={'program','let','repeat','times','if','else','true','false','and','or','not','print'}
class Lexer:
    def __init__(self,s): self.s=s; self.i=0; self.line=1; self.col=1
    def scan(self):
        out=[]
        while self.i<len(self.s):
            c=self.s[self.i]
            if c.isspace(): self.advance(c); continue
            if self.s.startswith('//',self.i):
                while self.i<len(self.s) and self.s[self.i]!='\n': self.advance(self.s[self.i])
                continue
            l,k=self.line,self.col
            if c.isalpha() or c=='_':
                st=self.i
                while self.i<len(self.s) and (self.s[self.i].isalnum() or self.s[self.i]=='_'): self.advance(self.s[self.i])
                v=self.s[st:self.i]; out.append(Token(v if v in KEY else 'ID',v,l,k)); continue
            if c.isdigit():
                st=self.i; dot=False
                while self.i<len(self.s) and (self.s[self.i].isdigit() or (self.s[self.i]=='.' and not dot)):
                    if self.s[self.i]=='.': dot=True
                    self.advance(self.s[self.i])
                v=self.s[st:self.i]
                if v.endswith('.'): raise CompileError('Malformed numeric literal',l,k)
                out.append(Token('NUMBER',v,l,k)); continue
            op=next((x for x in ('==','!=','<=','>=') if self.s.startswith(x,self.i)),None)
            if op: self.advance(op[0]); self.advance(op[1]); out.append(Token(op,op,l,k)); continue
            if c in '+-*/%<>=!(){};,': self.advance(c); out.append(Token(c,c,l,k)); continue
            raise CompileError(f'Invalid character {c!r}',l,k)
        out.append(Token('EOF','',self.line,self.col)); return out
    def advance(self,c):
        self.i+=1
        if c=='\n': self.line+=1; self.col=1
        else: self.col+=1

@dataclass
class Node:
    kind:str; value:object=None; children:list=None; line:int=1; col:int=1
    def __post_init__(self): self.children=self.children or []
    def obj(self): return {'kind':self.kind,'value':self.value,'children':[c.obj() for c in self.children],'line':self.line,'column':self.col}

class Parser:
    def __init__(self,t): self.t=t; self.i=0
    @property
    def cur(self): return self.t[self.i]
    def take(self,k=None):
        x=self.cur
        if k and x.kind!=k: raise CompileError(f'Expected {k}, got {x.value or x.kind}',x.line,x.col)
        self.i+=1; return x
    def parse(self):
        self.take('program'); name=self.take('ID').value; self.take('{'); body=self.block('}')
        self.take('EOF'); return Node('program',name,body)
    def block(self,end):
        a=[]
        while self.cur.kind!=end:
            if self.cur.kind=='EOF': raise CompileError(f'Expected {end}',self.cur.line,self.cur.col)
            a.append(self.stmt())
        self.take(end); return a
    def stmt(self):
        t=self.cur
        if t.kind=='let':
            self.take(); n=self.take('ID'); self.take('='); e=self.expr(); self.take(';'); return Node('let',n.value,[e],t.line,t.col)
        if t.kind=='ID' and self.t[self.i+1].kind=='=':
            n=self.take(); self.take('='); e=self.expr(); self.take(';'); return Node('assign',n.value,[e],t.line,t.col)
        if t.kind=='repeat':
            self.take(); n=self.take('NUMBER'); count=float(n.value)
            if not count.is_integer() or count<0 or count>100000: raise CompileError('repeat bound must be an integer from 0 to 100000',n.line,n.col)
            self.take('times'); self.take('{'); return Node('repeat',int(count),self.block('}'),t.line,t.col)
        if t.kind=='if':
            self.take(); self.take('('); e=self.expr(); self.take(')'); self.take('{'); yes=self.block('}')
            no=[]
            if self.cur.kind=='else': self.take(); self.take('{'); no=self.block('}')
            return Node('if',None,[e,Node('block',children=yes),Node('block',children=no)],t.line,t.col)
        if t.kind=='print':
            self.take(); self.take('('); e=self.expr(); self.take(')'); self.take(';'); return Node('print',None,[e],t.line,t.col)
        if t.kind=='ID' and t.value in ('compute','read_input','write_output'):
            name=self.take().value; self.take('('); args=[]
            if self.cur.kind!=')':
                args.append(self.expr())
                while self.cur.kind==',': self.take(); args.append(self.expr())
            self.take(')'); self.take(';'); return Node('call',name,args,t.line,t.col)
        raise CompileError(f'Unexpected token {t.value or t.kind}',t.line,t.col)
    def expr(self,minp=0):
        t=self.take()
        if t.kind=='NUMBER': left=Node('number',float(t.value) if '.' in t.value else int(t.value),line=t.line,col=t.col)
        elif t.kind in ('true','false'): left=Node('bool',t.kind=='true',line=t.line,col=t.col)
        elif t.kind=='ID':
            if self.i<len(self.t) and self.cur.kind=='(':
                self.take('('); args=[]
                if self.cur.kind!=')': args.append(self.expr())
                self.take(')'); left=Node('call',t.value,args,t.line,t.col)
            else: left=Node('var',t.value,line=t.line,col=t.col)
        elif t.kind in ('-','!','not'):
            left=Node('unary',t.value,[self.expr(7)],t.line,t.col)
        elif t.kind=='(': left=self.expr(); self.take(')')
        else: raise CompileError('Expected expression',t.line,t.col)
        prec={'or':1,'and':2,'==':3,'!=':3,'<':4,'>':4,'<=':4,'>=':4,'+':5,'-':5,'*':6,'/':6,'%':6}
        while self.cur.kind in prec and prec[self.cur.kind]>=minp:
            op=self.take(); right=self.expr(prec[op.kind]+1); left=Node('binary',op.kind,[left,right],op.line,op.col)
        return left

class Compiler:
    COST={'statement':1,'compute_per_unit':10,'io':5,'branch':1}
    def compile(self,source):
        try:
            tokens=Lexer(source).scan(); ast=Parser(tokens).parse(); symbols={}; self.check_block(ast.children,symbols)
            ir=[]; stats={'cpu':0,'io':0,'computes':0,'reads':0,'writes':0,'branches':0}
            self.lower(ast.children,ir,stats)
            bursts=[]; cpu=0
            for item in ir:
                if item['op']=='cpu': cpu+=item['units']
                elif item['op']=='io':
                    if cpu: bursts.append(cpu); cpu=0
                    bursts.append({'io':item['units'],'kind':item['kind']})
            if cpu or not bursts: bursts.append(cpu)
            cpu_seq=[]; io_seq=[]
            for b in bursts:
                if isinstance(b,dict): io_seq.append(b['io'])
                else: cpu_seq.append(b)
            metadata={'schema_version':'1.0','program_id':hashlib.sha256((ast.value+source).encode()).hexdigest()[:12], 'program_name':ast.value,'cost_model_version':'syn-cost-1','cpu_work_units':sum(cpu_seq),'estimated_cpu_bursts':cpu_seq,'estimated_io_bursts':io_seq,'burst_sequence':bursts,'operation_counts':stats,'workload_classification':('io-bound' if sum(io_seq)>sum(cpu_seq) else 'cpu-bound' if not io_seq else 'mixed'),'assumptions':['compute(n) costs 10 simulated CPU units per n','each simple statement costs 1 CPU unit','I/O event costs 5 simulated time units','repeat bounds are exact; branches conservatively include maximum branch cost'],'limitations':['Static costs are estimates, not real execution time.','Data-dependent branch conditions are conservatively represented by both paths.'],'uncertainty':{'level':'medium' if stats['branches'] else 'low','reason':'branch paths may be data-dependent' if stats['branches'] else 'bounded straight-line analysis'}}
            return {'ok':True,'tokens':[asdict(x) for x in tokens if x.kind!='EOF'],'ast':ast.obj(),'ir':ir,'diagnostics':[],'metadata':metadata}
        except CompileError as e: return {'ok':False,'tokens':[],'ast':None,'ir':[],'diagnostics':[{'severity':'error','message':e.message,'line':e.line,'column':e.col}],'metadata':None}
    def check_block(self,body,sym):
        for n in body:
            if n.kind=='let':
                if n.value in sym: raise CompileError(f"'{n.value}' already declared",n.line,n.col)
                typ=self.typeof(n.children[0],sym); sym[n.value]=typ
            elif n.kind=='assign':
                if n.value not in sym: raise CompileError(f"Undeclared variable '{n.value}'",n.line,n.col)
                typ=self.typeof(n.children[0],sym)
                if typ!=sym[n.value] and not (sym[n.value]=='float' and typ=='int'): raise CompileError('Incompatible assignment type',n.line,n.col)
            elif n.kind=='repeat': self.check_block(n.children,sym.copy())
            elif n.kind=='if':
                if self.typeof(n.children[0],sym)!='bool': raise CompileError('if condition must be boolean',n.line,n.col)
                self.check_block(n.children[1].children,sym.copy()); self.check_block(n.children[2].children,sym.copy())
            elif n.kind=='call':
                arity={'compute':1,'read_input':0,'write_output':1}[n.value]
                if len(n.children)!=arity: raise CompileError(f'{n.value} expects {arity} argument(s)',n.line,n.col)
                for x in n.children: self.typeof(x,sym)
                if n.value=='compute' and self.const(n.children[0]) is not None and (self.const(n.children[0])<0 or self.const(n.children[0])>1000000): raise CompileError('compute argument must be from 0 to 1000000',n.line,n.col)
            elif n.kind in ('print',): self.typeof(n.children[0],sym)
    def typeof(self,n,sym):
        if n.kind=='call' and n.value=='read_input' and not n.children: return 'int'
        if n.kind=='number': return 'float' if isinstance(n.value,float) else 'int'
        if n.kind=='bool': return 'bool'
        if n.kind=='var':
            if n.value not in sym: raise CompileError(f"Undeclared variable '{n.value}'",n.line,n.col)
            return sym[n.value]
        if n.kind=='unary':
            t=self.typeof(n.children[0],sym)
            if n.value in ('!','not') and t=='bool': return 'bool'
            if n.value=='-' and t in ('int','float'): return t
            raise CompileError('Invalid unary operand',n.line,n.col)
        if n.kind=='binary':
            a=self.typeof(n.children[0],sym); b=self.typeof(n.children[1],sym); op=n.value
            if op in ('and','or') and a==b=='bool': return 'bool'
            if op in ('==','!=') and a==b: return 'bool'
            if op in ('<','>','<=','>=') and a in ('int','float') and b in ('int','float'): return 'bool'
            if op in ('+','-','*','/','%') and a in ('int','float') and b in ('int','float'): return 'float' if 'float' in (a,b) or op=='/' else 'int'
            raise CompileError(f'Incompatible operands for {op}',n.line,n.col)
    def const(self,n):
        if n.kind=='number': return n.value
        if n.kind=='unary' and n.value=='-': return -self.const(n.children[0])
        return None
    def lower_expr(self,n,ir,s):
        if n.kind=='call' and n.value=='read_input':
            ir.append({'op':'io','units':self.COST['io'],'kind':'read_input','source_line':n.line}); s['reads']+=1
        for ch in n.children: self.lower_expr(ch,ir,s)
    def lower(self,body,ir,s):
        for n in body:
            if n.kind in ('let','assign','print'):
                if n.children and n.kind in ('let','assign'): self.lower_expr(n.children[0],ir,s)
                ir.append({'op':'cpu','units':self.COST['statement'],'source_line':n.line})
            elif n.kind=='call':
                if n.value=='compute':
                    val=self.const(n.children[0]); units=(val if val is not None else 100)*self.COST['compute_per_unit']; ir.append({'op':'cpu','units':units,'source_line':n.line}); s['computes']+=1
                elif n.value in ('read_input','write_output'):
                    kind=n.value; ir.append({'op':'io','units':self.COST['io'],'kind':kind,'source_line':n.line}); s['reads' if kind=='read_input' else 'writes']+=1
            elif n.kind=='repeat':
                for _ in range(n.value): self.lower(n.children,ir,s)
            elif n.kind=='if':
                s['branches']+=1; ir.append({'op':'cpu','units':1,'source_line':n.line}); s['cpu']+=1
                # Both alternatives are represented as conservative sequential worst-case demand.
                self.lower(n.children[1].children,ir,s); self.lower(n.children[2].children,ir,s)
