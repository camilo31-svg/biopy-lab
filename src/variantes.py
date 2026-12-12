"""Ejecuta ejemplos didácticos del banco con un presupuesto de instrucciones."""
import contextlib
from functools import lru_cache
import io
import sys
import warnings


SOURCE="<variante de aprendizaje>"


class FixtureLimit(Exception):
    pass


@lru_cache(maxsize=9000)
def inspect(code):
    remaining=4000

    def trace(frame,event,arg):
        nonlocal remaining
        if frame.f_code.co_filename!=SOURCE:
            return None
        if event=="line":
            remaining-=1
            if remaining<=0:
                raise FixtureLimit("Se agotó el presupuesto de pasos al verificar los datos.")
        return trace

    env={}
    previous=sys.gettrace()
    with warnings.catch_warnings(),contextlib.redirect_stdout(io.StringIO()) as out:
        warnings.simplefilter("ignore",SyntaxWarning)
        program=compile(code,SOURCE,"exec")
        try:
            sys.settrace(trace)
            exec(program,env)
        finally:
            sys.settrace(previous)
    sample=[]
    for key,value in reversed(list(env.items())):
        if not key.startswith("_") and type(value) in (str,list,tuple,dict,int,float,bool,type(None)):
            short=repr(value)
            if len(short)<=68 and "0x" not in short:
                sample.append(f"{key} = {short}")
            if len(sample)==3:
                break
    return out.getvalue().strip(),"; ".join(reversed(sample))
