"""Observa programas didácticos y guarda una traza compacta para la corrección."""
import contextlib
from decimal import Decimal
from functools import lru_cache
import io
from pathlib import PurePath
import re
import reprlib
import sys
import warnings


SOURCE = "<biopy-ejercicio>"
formatter = reprlib.Repr()
formatter.maxstring = 72
formatter.maxother = 56
formatter.maxlist = 6
formatter.maxtuple = 6
formatter.maxdict = 5
TEMP_FOLDER = re.compile(r"""(?<=carpeta = )(['"])(?:.*?[\\/])?tmp[a-z0-9_]+\1""", re.IGNORECASE)


def portable_trace(rows):
    return [[line,scope,kind,TEMP_FOLDER.sub("'<carpeta temporal>'",text)] for line,scope,kind,text in rows]


def safe_value(value, depth=0):
    kind = type(value)
    if kind in (str,int,float,bool,bytes,type(None),Decimal) or isinstance(value,PurePath):
        return True
    if depth>=3:
        return False
    if kind in (tuple,list):
        return len(value)<=28 and all(safe_value(v,depth+1) for v in value)
    if kind is dict:
        return len(value)<=20 and all(safe_value(k,depth+1) and safe_value(v,depth+1) for k,v in value.items())
    return False


def variables(frame):
    return {k:formatter.repr(v) for k,v in frame.f_locals.items() if not k.startswith("_") and safe_value(v)}


@lru_cache(maxsize=9000)
def inspect_trace(code, edited_line=0):
    chain=[]
    frames={}
    original=sys.gettrace()

    def trace(frame,event,arg):
        if frame.f_code.co_filename!=SOURCE:
            return None
        scope=frame.f_code.co_name
        if scope in {"<listcomp>","<setcomp>","<dictcomp>","<genexpr>"}:
            return None
        if event=="call":
            initial={}
            if scope!="<module>":
                initial=variables(frame)
                if initial:
                    summary=", ".join(f"{k} = {v}" for k,v in list(initial.items())[:4])
                    chain.append((frame.f_lineno,scope,"entrada",summary))
            frames[id(frame)]=(frame.f_lineno,initial)
        if event in {"line","return","exception"}:
            before_line,old=frames.get(id(frame),(frame.f_lineno,{}))
            current=variables(frame)
            changed=[f"{k} = {v}" for k,v in current.items() if old.get(k)!=v]
            if changed:
                chain.append((before_line,scope,"estado",", ".join(changed[:4])))
            frames[id(frame)]=(frame.f_lineno,current)
        if event=="return":
            frames.pop(id(frame),None)
            if scope!="<module>" and arg is not None and safe_value(arg):
                chain.append((frame.f_lineno,scope,"retorno",formatter.repr(arg)))
        elif event=="exception":
            cls,error,_=arg
            message=str(error)
            if cls not in (StopIteration,GeneratorExit) and len(message)<=110:
                chain.append((frame.f_lineno,scope,"excepción",f"{cls.__name__}: {message}" if message else cls.__name__))
        return trace

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore",SyntaxWarning)
            compiled=compile(code,SOURCE,"exec")
        with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
            sys.settrace(trace)
            exec(compiled,{})
    except SyntaxError as error:
        return [[error.lineno or 1,"<module>","excepción",f"SyntaxError: {error.msg}"]]
    except (Exception,SystemExit):
        pass
    finally:
        sys.settrace(original)

    if len(chain)<=7:
        return [list(row) for row in chain]
    keep={0,len(chain)-1}
    for matches in (
        [i for i,row in enumerate(chain) if row[0]==edited_line],
        [i for i,row in enumerate(chain) if row[2]=="retorno"],
        [i for i,row in enumerate(chain) if row[2]=="excepción"],
    ):
        if matches:
            keep.add(matches[0])
            keep.add(matches[-1])
    for i in range(len(chain)-1,-1,-1):
        if len(keep)>=7:
            break
        keep.add(i)
    return [list(chain[i]) for i in sorted(keep)]


def add_diagnostics(bank):
    for chapter in bank:
        for lesson in chapter["lessons"]:
            for root in lesson["questions"]:
                for question in (root,*root["variants"]):
                    if question.get("trace"):
                        question["trace"]=portable_trace(question["trace"])
                        continue
                    kind=question["type"]
                    if kind not in {"output","fill","patch","order","debug","locate"}:
                        continue
                    trace_source=question.pop("_traceSource",None)
                    code=question["answer"] if kind=="order" else question["code"]
                    if kind in {"patch","fill"}:
                        code=code.replace("___",question["answer"],1)
                    steps=inspect_trace(trace_source or code,0 if trace_source else question.get("editedLine",0))
                    if steps:
                        question["trace"]=portable_trace(steps)
                        if trace_source:
                            question["traceCode"]=trace_source
                    if question.get("referenceCode"):
                        reference=question["referenceCode"]
                        if kind=="patch":
                            reference=reference.replace("___",question["answer"],1)
                        first=inspect_trace(reference,question.get("editedLine",0))
                        if first:
                            question["referenceTrace"]=portable_trace(first)
