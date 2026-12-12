"""Amplía cada recorrido con análisis de cambios y reparaciones verificadas."""
import ast
import contextlib
from dataclasses import dataclass
import io
from pathlib import Path
from variantes import FixtureLimit, inspect


ROOT = Path(__file__).resolve().parent
REWRITE = {
    ast.Gt: (">=", "<", "==", "!="), ast.GtE: (">", "<=", "==", "!="),
    ast.Lt: ("<=", ">", "==", "!="), ast.LtE: ("<", ">=", "==", "!="),
    ast.Eq: ("!=", "<", ">=", "in"), ast.NotEq: ("==", "<=", ">", "in"),
    ast.In: ("not in", "==", "!=", "is"), ast.NotIn: ("in", "==", "!=", "is not"),
    ast.Is: ("is not", "==", "!=", "in"), ast.IsNot: ("is", "==", "!=", "not in"),
    ast.Add: ("-", "*", "%", "//"), ast.Sub: ("+", "*", "%", "//"),
    ast.Mult: ("+", "-", "%", "//"), ast.Div: ("//", "*", "%", "+"),
    ast.FloorDiv: ("/", "%", "-", "*"), ast.Mod: ("//", "+", "-", "*"),
    ast.BitAnd: ("|", "^", "-", "+"), ast.BitOr: ("&", "^", "-", "+"),
}
CALLS = {
    "search": ("match", "fullmatch", "findall", "finditer"),
    "match": ("search", "fullmatch", "findall", "finditer"),
    "find": ("rfind", "index", "findall", "count"),
    "strip": ("lstrip", "rstrip", "upper", "lower"),
    "split": ("rsplit", "partition", "splitlines", "strip"),
    "append": ("extend", "remove", "reverse", "clear"),
    "get": ("pop", "setdefault", "get", "copy"),
    "fetchall": ("fetchone", "fetchmany", "fetchall", "close"),
}


@dataclass(frozen=True)
class Edit:
    start: int
    end: int
    proposals: tuple
    kind: str

    def apply(self, code, replacement):
        return code[:self.start] + replacement + code[self.end:]


def source_span(node, lines, offsets):
    a = len(lines[node.lineno-1].encode()[:node.col_offset].decode())
    b = len(lines[node.end_lineno-1].encode()[:node.end_col_offset].decode())
    return offsets[node.lineno-1]+a, offsets[node.end_lineno-1]+b


def ordered_edits(code):
    tree = ast.parse(code)
    lines = code.splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1]+len(line))
    edits = []

    def span(node):
        return source_span(node, lines, offsets)

    def between(left, right, proposals, kind):
        a = span(left)[1]
        b = span(right)[0]
        token = code[a:b]
        stripped = token.strip()
        if stripped and "\n" not in stripped and stripped in {
            '+','-','*','/','//','%','<','>','<=','>=','==','!=','in','not in','is','is not','|','&','and','or'
        }:
            a += len(token) - len(token.lstrip())
            edits.append(Edit(a,a+len(stripped),proposals,kind))

    for node in ast.walk(tree):
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            between(node.left,node.comparators[0],REWRITE.get(type(node.ops[0]),()),"condición")
        elif isinstance(node, ast.BinOp):
            between(node.left,node.right,REWRITE.get(type(node.op),()),"operador")
        elif isinstance(node, ast.BoolOp) and len(node.values) == 2:
            options = ("or","and","is","is not","==","!=")
            between(*node.values,options,"condición booleana")
        elif isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute) and node.func.attr in CALLS:
            end = span(node.func)[1]
            edits.append(Edit(end-len(node.func.attr),end,CALLS[node.func.attr],"método"))
        elif isinstance(node,ast.Subscript):
            part = node.slice
            if isinstance(part,ast.Constant) and type(part.value) is int:
                a,b = span(part)
                edits.append(Edit(a,b,("0","1","-1",":1","1:","::-1"),"índice"))
            elif isinstance(part,ast.Slice):
                a,b = span(part)
                edits.append(Edit(a,b,("0:","1:",":-1","::2","::-1"),"corte"))

    last = tree.body[-1]
    if isinstance(last,ast.Expr) and isinstance(last.value,ast.Call) and len(last.value.args)==1:
        arg = last.value.args[0]
        a,b = span(arg)
        expr = code[a:b]
        if isinstance(arg,ast.Tuple):
            expr = f"({ast.unparse(arg)})" if not expr.startswith("(") else expr
        if "\n" not in expr:
            alternatives = (
                f"len({expr})", f"({expr})[::-1]", f"({expr})[0]",
                f"({expr})[1:]", f"str({expr})", f"repr({expr})",
                f"bool({expr})", f"type({expr}).__name__", f"str({expr})[::-1]",
                f"str({expr}).upper()", f"str({expr}).lower()",
            )
            edits.append(Edit(a,b,alternatives,"expresión de salida"))
    return sorted(edits,key=lambda e:(e.kind=="expresión de salida",-e.start))


def outcome(code):
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            value,_ = inspect(code)
        if len(value)>520:
            return None
        return ("salida",value)
    except FixtureLimit:
        return None
    except (Exception,SystemExit) as error:
        return ("error",type(error).__name__)


def compare_edit(code, edit, expected, *, excluded=None):
    original = code[edit.start:edit.end]
    for value in dict.fromkeys(edit.proposals):
        if value == original or value == excluded:
            continue
        changed = edit.apply(code,value)
        result = outcome(changed)
        if result is not None and result != ("salida",expected):
            yield value,result,changed


def behavioral_probe(code, topic, distractors, multiple):
    expected,_ = inspect(code)
    for edit in ordered_edits(code):
        for value,result,changed in compare_edit(code,edit,expected):
            state, observed = result
            if not observed:
                continue
            answer = observed if state=="salida" else f"Error: {observed}"
            line=code.count("\n",0,edit.start)+1
            explanation=(f"En la línea {line} se sustituyó «{code[edit.start:edit.end]}» por «{value}». "
                         f"Con el fragmento original salía {expected}. "
                         + (f"Al seguir la ejecución modificada, el resultado es {answer}." if state=="salida"
                            else f"La ejecución modificada se detiene con {observed} antes de producir el resultado previsto."))
            q = dict(type="output" if multiple else "write",code=changed,answer=answer,
                     traced=True,prompt="¿Qué salida o excepción produce esta versión?",case=topic,
                     explanation=explanation, editedLine=line, executionError=state=="error",
                     expectedOutput=answer)
            if multiple:
                q["options"]=[answer,*distractors(answer,[expected])]
            return q
    raise ValueError(f"No se encontró un cambio observable para {topic}")


def patch_options(hole, correct, candidates, expected):
    alternatives = {}
    for value in candidates:
        result = outcome(hole.replace("___",value,1))
        if result is not None and result != ("salida",expected):
            alternatives[value] = list(result)
    return alternatives


def repair(code, topic):
    expected,_ = inspect(code)
    for edit in ordered_edits(code):
        if edit.end-edit.start>160:
            continue
        answer = code[edit.start:edit.end]
        hole=edit.apply(code,"___")
        choices = list(compare_edit(code,edit,expected))
        if len(choices)<3:
            continue
        wrong = [value for value,_,_ in choices[:3]]
        line = code.count("\n",0,edit.start)+1
        return dict(type="patch",prompt="¿Qué fragmento restaura la salida requerida?",code=hole,
                    answer=answer,options=[answer,*wrong],goal=expected,
                    optionNotes={value:list(result) for value,result,_ in choices[:3]},
                    traced=True,case=topic,editedLine=line,
                    explanation=f"El hueco de la línea {line} corresponde a {edit.kind}. Con «{answer}» se obtiene la salida requerida. Cambiar ese fragmento altera el cálculo que llega a la salida o interrumpe la ejecución.")
    raise ValueError(f"No se encontró una reparación verificable para {topic}")


def executable(q):
    if q["type"]=="fill":
        return q["code"].replace("___",q["answer"],1)
    return q["code"]


def labs():
    cases = {}
    for line in (ROOT / "laboratorios.txt").read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        typ,*parts=line.split(" ~~ ")
        if typ=="S":
            key,title,source=parts
            code=source.replace("↵","\n")
            items=cases[key]=[]
        else:
            additions,expr=parts
            code+="\n"+additions.replace("↵","\n")
            items.append({"case":title,"code":code+"\nprint("+expr+")","type":"write"})
    assert len(cases)==33 and all(len(items)==5 for items in cases.values())
    return cases


def extend_lesson(key, old, capstone, distractors):
    basic=old[:8]
    source=[*old[8:24],*capstone]
    expanded=[]
    next_id=31
    for i, origin in enumerate(source):
        if i<16:
            expanded.append(origin)
        if i==10:
            continue
        code=executable(origin)
        topic=origin["case"]
        multiple=i<5
        one=behavioral_probe(code,topic,distractors,multiple)
        two=repair(code,topic)
        for q in (one,two):
            q["id"]=f"{key}.{next_id}"
            next_id+=1
            expanded.append(q)
    expert = []
    for origin in [*source[11:16],*capstone]:
        for q in code_audit(executable(origin),origin["case"],distractors):
            q["id"]=f"{key}.{next_id}"
            next_id+=1
            expert.append(q)
    result=[*basic,*expanded,*expert,*old[-6:]]
    for rank,q in enumerate(result,1):
        q["rank"]=rank
    assert next_id==101 and len(result)==100 and len({q["id"] for q in result})==100
    return result


def observe_state(code,topic):
    tree=ast.parse(code)
    roots=[target.id for s in tree.body if isinstance(s,ast.Assign) for target in s.targets if isinstance(target,ast.Name)]
    last=tree.body[-1]
    consumed={n.id for n in ast.walk(last) if isinstance(n,ast.Name)}
    roots=list(dict.fromkeys(reversed(roots)))
    names=sorted(roots,key=lambda k:k in consumed)
    for a,b in zip(names,names[1:]):
        program=code+f"\nprint(({a}, {b}))"
        result=outcome(program)
        if result and result[0]=="salida" and 3<=len(result[1])<=420 and "0x" not in result[1]:
            return dict(type="write",prompt="Predice las dos líneas de salida y contrasta el estado final.",code=program,
                        answer=result[1],traced=True,case=topic,
                        explanation=f"La primera línea conserva el resultado del cálculo. La segunda muestra {a} y {b} después de ejecutar todo el programa.")
    expr=ast.unparse(last.value.args[0])
    program=code+f"\nprint(len(repr({expr})))"
    result=outcome(program)
    assert result and result[0]=="salida",topic
    return dict(type="write",prompt="Predice el resultado y la longitud de su representación.",code=program,answer=result[1],
                traced=True,case=topic,explanation="La primera línea muestra el valor calculado. La segunda cuenta los caracteres de su representación de Python.")


def duel(code,topic,distractors):
    probe=behavioral_probe(code,topic,distractors,False)
    expected,_=inspect(code)
    return dict(probe,type="write",referenceCode=code,referenceLabel="Versión A",codeLabel="Versión B",
                answer=f"A: {expected}\nB: {probe['answer']}",executionError=False,
                comparisonError=probe["executionError"],pair=True,
                prompt="Compara ambas ejecuciones. Escribe las salidas en dos líneas, con A: y B:.",
                explanation=probe["explanation"]+" Compara los dos estados desde la línea modificada y conserva el orden A, B.")


def double_repair(code,topic):
    from recuperacion import code_changes
    base=repair(code,topic)
    for changed in code_changes(base["code"],base["answer"]):
        test=changed.apply(base["code"])
        result=outcome(test.replace("___",base["answer"],1))
        if not result or result[0]!="salida" or not result[1] or result[1]==base["goal"]:
            continue
        goal_B=result[1]
        notes={}
        for alternative in base["options"][1:]:
            state,value=outcome(test.replace("___",alternative,1)) or ("error","sin salida evaluable")
            state_A,value_A=base["optionNotes"][alternative]
            notes[alternative] = ("salida",f"A: {value_A}\nB: {value}") if state_A==state=="salida" else ("error",value_A if state_A=="error" else value)
        return dict(base,code=test,referenceCode=base["code"],referenceLabel="Caso A",codeLabel="Caso B",pair=True,
                    goal=f"A: {base['goal']}\nB: {goal_B}",optionNotes=notes,
                    prompt="Elige un fragmento que haga coincidir la salida en ambos casos.",
                    explanation=f"«{base['answer']}» satisface el contrato de la línea {base['editedLine']} en A y B. Las alternativas fallan al menos una de las dos verificaciones.")
    if "excepción" in base["prompt"]:
        raise ValueError(topic)
    target=base["goal"]
    duplicate=base["code"]+"\nprint(len(repr("+repr(target)+")))"
    notes={k:(typ,f"A: {v}\nB: {v}\n{len(repr(target))}" if typ=="salida" else v) for k,(typ,v) in base["optionNotes"].items()}
    return dict(base,code=duplicate,referenceCode=base["code"],referenceLabel="Caso A",codeLabel="Caso B",pair=True,
                goal=f"A: {target}\nB: {target}\n{len(repr(target))}",optionNotes=notes,
                prompt="Elige el fragmento común que hace pasar ambas comprobaciones.",
                explanation=f"«{base['answer']}» debe conservar el resultado requerido en ambos bloques.")


def code_audit(code,topic,distractors):
    return observe_state(code,topic),duel(code,topic,distractors),double_repair(code,topic)
