"""Crea variantes del mismo programa y conserva su objetivo de evaluación."""
import ast
from dataclasses import dataclass
import re
import tokenize
from io import StringIO

from laboratorios import outcome, source_span


FIXTURE_CALLS = {
    "StringIO","BytesIO","fromstring","XML","loads","parse_args","PurePosixPath","Path",
    "date","Decimal","range","set","list","tuple","float","int","bool","len","round",
    "divmod","sorted","enumerate","Counter","mean","median","escape","unescape",
    "ceil","floor","sqrt","fnmatch","urlparse","urlsplit","urljoin","urlencode","parse_qs",
    "parse_qsl","wrap","feed","encode","decode","executemany","execute","executescript",
}
REGEX_CALLS = {"search","match","fullmatch","findall","finditer","sub","subn","split"}
STRUCTURAL = {"append","extend","get","format","replace","strip","upper","lower","find","count",
              "items","keys","values","issubclass","exec","compile"}


@dataclass(frozen=True)
class FixtureChange:
    start: int
    end: int
    before: str
    after: str

    def apply(self,code):
        return code[:self.start]+self.after+code[self.end:]

    def mirror(self,from_code,other_code):
        row=from_code.count("\n",0,self.start)
        first=from_code.rfind("\n",0,self.start)+1
        col=self.start-first
        lines=other_code.splitlines(keepends=True)
        if row>=len(lines) or lines[row][col:col+len(self.before)]!=self.before:
            return None
        start=sum(map(len,lines[:row]))+col
        return FixtureChange(start,start+len(self.before),self.before,self.after).apply(other_code)


def called(node):
    func=node.func
    return func.id if isinstance(func,ast.Name) else func.attr if isinstance(func,ast.Attribute) else ""


def literal_nodes(node):
    try:
        ast.literal_eval(node)
    except (ValueError,SyntaxError):
        return []
    return [child for child in ast.walk(node) if isinstance(child,ast.Constant)
            and type(child.value) in (str,int,float,bytes)]


def call_inputs(call):
    name=called(call)
    if name in {"execute","executescript","executemany"}:
        if not call.args:
            return []
        sql=call.args[0]
        is_fixture=isinstance(sql,ast.Constant) and isinstance(sql.value,str) and re.search(r"\bINSERT\b|\bSELECT\s+\d+\b",sql.value,re.I)
        sql_data=[sql] if is_fixture else []
        return sql_data+[x for a in call.args[1:] for x in literal_nodes(a)]
    if name in REGEX_CALLS and isinstance(call.func,ast.Attribute) and getattr(call.func.value,"id","")=="re":
        position=2 if name in ("sub","subn") else 1
        return literal_nodes(call.args[position]) if len(call.args)>position else []
    if name in REGEX_CALLS and isinstance(call.func,ast.Attribute) and name!="split":
        position=1 if name in ("sub","subn") else 0
        return literal_nodes(call.args[position]) if len(call.args)>position else []
    if name in STRUCTURAL or name=="print":
        return []
    if name in FIXTURE_CALLS or isinstance(call.func,ast.Name):
        args=list(call.args)
        if isinstance(call.func,ast.Name):
            args.extend(kw.value for kw in call.keywords if kw.arg in {"n","start","stop","offset","factor","width","limit"})
        return [x for a in args for x in literal_nodes(a)]
    return []


def candidates(tree):
    data={}
    for statement in tree.body:
        if isinstance(statement,(ast.Assign,ast.AnnAssign)) and statement.value is not None:
            for node in literal_nodes(statement.value):
                data[(node.lineno,node.col_offset)]=node
        if isinstance(statement,ast.For):
            for node in literal_nodes(statement.iter):
                data[(node.lineno,node.col_offset)]=node
        if isinstance(statement,ast.With):
            for item in statement.items:
                if isinstance(item.context_expr,ast.Call):
                    for node in call_inputs(item.context_expr):
                        data[(node.lineno,node.col_offset)]=node
        if isinstance(statement,(ast.Assign,ast.AnnAssign,ast.Expr)):
            for call in ast.walk(statement):
                if isinstance(call,ast.Call):
                    for node in call_inputs(call):
                        data[(node.lineno,node.col_offset)]=node
    if data:
        return list(data.values())
    # Una expresión autónoma puede tener sus entradas directamente en print.
    # En los programas largos, no se alteran literales de la lógica como sustituto de datos.
    if len(tree.body)==1 and isinstance(tree.body[0],ast.Expr):
        return [n for n in ast.walk(tree.body[0]) if isinstance(n,ast.Constant) and type(n.value) in (str,int,float,bytes)]
    if len(tree.body)<=4:
        for node in ast.walk(tree):
            if isinstance(node,ast.Call) and called(node)=="print":
                for arg in node.args:
                    for value in literal_nodes(arg):
                        data[(value.lineno,value.col_offset)]=value
            if isinstance(node,ast.ClassDef):
                for statement in node.body:
                    if isinstance(statement,ast.Assign):
                        for value in literal_nodes(statement.value):
                            data[(value.lineno,value.col_offset)]=value
        return list(data.values())
    return []


def edit_value(value,shift):
    if type(value) is int:
        return [value+shift,value-shift,value*(1+shift)]
    if type(value) is float:
        return [round(value+0.125*shift,10),round(value-0.125*shift,10),round(value*(1+shift),10)]
    if type(value) is bytes:
        try:
            return [x.encode() for x in edit_value(value.decode(),shift) if isinstance(x,str)]
        except UnicodeError:
            return []
    if not value:
        return [" ", "0", "AC"]
    trimmed=value.strip()
    if re.fullmatch(r"[+-]?\d+(?:\.\d+)?",trimmed):
        lead=value[:len(value)-len(value.lstrip())]
        tail=value[len(value.rstrip()):]
        if "." in trimmed:
            places=len(trimmed.rsplit(".",1)[1])
            return [lead+f"{float(trimmed)+shift:.{places}f}"+tail,
                    lead+f"{float(trimmed)-shift:.{places}f}"+tail]
        return [lead+str(int(trimmed)+shift).zfill(len(trimmed))+tail]
    if "def " in value or "class " in value:
        return []
    if re.search(r"\b(?:SELECT|CREATE|INSERT|UPDATE|DELETE|PRAGMA)\b",value,re.I):
        def alter_insert(match):
            return re.sub(r"\d+",lambda m:str(int(m[0])+shift),match[0])
        changed=re.sub(r"\bINSERT\b[^;]*",alter_insert,value,flags=re.I)
        selected=re.sub(r"\bSELECT(\s+)(\d+)\b", lambda m:"SELECT"+m[1]+str(int(m[2])+shift),value,flags=re.I)
        return list(dict.fromkeys(x for x in (changed,selected) if x!=value))
    sequence=str.maketrans("ACGTacgt","CGTAcgta" if shift%2 else "GTACgtac")
    if re.fullmatch(r"[ACGTacgt]{2,30}",value):
        base=value.translate(sequence)
        return [base+base[:shift],base[max(1,shift-1):],base]
    identifier = re.sub(r"(?<=[mM_])\d+|(?<![\w.])\d+(?![\w.])",
                        lambda m:str(int(m[0])+shift).zfill(len(m[0])),value)
    stream=re.sub(r"(?<![A-Za-z0-9])[ACGTacgt]{2,18}(?![A-Za-z0-9])",
                  lambda m:m[0].translate(sequence),value)
    if identifier!=value or stream!=value:
        return [identifier,stream]
    if value.isalpha() and len(value)>=3:
        return [value[::-1],value.swapcase()]
    if "|" in value or "_" in value or " " in value or "\n" in value:
        word = re.search(r"[a-záéíóúñ]{3,}",value)
        if word:
            src=word[0]
            alt=src[shift%len(src):]+src[:shift%len(src)]
            return [value[:word.start()]+alt+value[word.end():],
                    value[:word.start()]+src[::-1]+value[word.end():]]
    return []


def code_changes(code, token=None):
    mark=code.find("___") if token is not None else -1
    valid=code.replace("___",token,1) if mark>=0 else code
    try:
        tree=ast.parse(valid)
    except SyntaxError:
        return
    lines=valid.splitlines(keepends=True)
    offsets=[0]
    for line in lines:
        offsets.append(offsets[-1]+len(line))
    for shift in (1,2,4,7):
        for node in candidates(tree):
            a,b=source_span(node,lines,offsets)
            if mark>=0:
                token_end=mark+len(token)
                if b>mark and a<token_end:
                    continue
                if a>=token_end:
                    a,b=a+3-len(token),b+3-len(token)
            before=code[a:b]
            for value in dict.fromkeys(edit_value(node.value,shift)):
                if value!=node.value:
                    yield FixtureChange(a,b,before,repr(value))


def output(code):
    result=outcome(code)
    if result is None:
        return None
    state,value=result
    return ("Error: "+value) if state=="error" else value


def choice_variants(q):
    """Conserva el contenido lógico de preguntas sin una salida ejecutable."""
    identifiers = re.compile(r"\b(?:m|M|s|S)\d+\b")
    variants=[]
    intros=("En una segunda muestra, comprueba el mismo principio.",
            "En una réplica del laboratorio, decide cómo se aplica la misma regla.")
    for shift,intro in zip((6,13),intros):
        def shifted(text):
            return identifiers.sub(lambda m:m[0][0]+str(int(m[0][1:])+shift),text)
        item={key:shifted(q[key]) for key in ("prompt","answer","explanation")}
        if q.get("code"):
            item["code"]=shifted(q["code"])
        item["type"]=q["type"]
        item["options"]=list(map(shifted,q["options"]))
        item["context"]=intro
        item["recoveryKind"]="concept"
        variants.append(item)
    return variants


def ordered_blocks(code, original):
    lines=code.split("\n")
    cursor=0
    blocks=[]
    for block in original:
        length=len(block.split("\n"))
        blocks.append("\n".join(lines[cursor:cursor+length]))
        cursor+=length
    return blocks


def regenerate(q, changed, change, distractors, reference=None):
    kind=q["type"]
    item={"code":changed,"type":kind,"recoveryKind":"fixture","editedLine":q.get("editedLine",0)}
    if reference is not None:
        item.update(referenceCode=reference,referenceLabel=q.get("referenceLabel","Versión A"))
    if kind in {"write","output"}:
        value=output(changed)
        if not value:
            return None
        if reference is not None:
            first=output(reference)
            if not first or first.startswith("Error: "):
                return None
            if bool(q.get("comparisonError")) != value.startswith("Error: "):
                return None
            value=f"A: {first}\nB: {value}"
        if q.get("executionError",False) and value!=q["answer"] or not q.get("executionError",False) and value.startswith("Error: "):
            return None
        item.update(answer=value,executionError=q.get("executionError",False),
                    explanation="Se aplica la misma secuencia de operaciones a las entradas nuevas. La traza muestra el estado que produce esta respuesta.")
        if kind=="output":
            item["options"]=[value,*distractors(value,q["options"])]
        return item
    if kind=="order":
        value=output(changed)
        if not value or value.startswith("Error: "):
            return None
        return dict(type=kind,answer=changed,lines=ordered_blocks(changed,q["lines"]),recoveryKind="fixture",
                    prompt="Ordena los bloques del mismo procedimiento. La salida debe ser "+value+".",
                    explanation="El orden correcto deja definidos los datos y las dependencias antes de utilizarlos.")
    if kind=="fill":
        expected=output(changed.replace("___",q["answer"],1))
        if expected is None or expected.startswith("Error: "):
            return None
        if any(output(changed.replace("___",x,1))!=expected for x in q["accepted"]):
            return None
        prompt=q["prompt"].split("salida: ")[0] if "salida: " in q["prompt"] else q["prompt"]
        if expected:
            prompt=f"Completa el mismo hueco para obtener esta salida: {expected}"
        return dict(item,answer=q["answer"],accepted=q["accepted"],solutionOutput=expected,prompt=prompt,
                    explanation=f"El hueco sigue requiriendo «{q['answer']}». La ejecución con las entradas nuevas conserva la misma regla.")
    if kind=="patch":
        def run(fragment):
            result=outcome(changed.replace("___",fragment,1))
            if reference is None or result is None:
                return result
            first=outcome(reference.replace("___",fragment,1))
            if first is None:
                return None
            return ("salida",f"A: {first[1]}\nB: {result[1]}") if first[0]==result[0]=="salida" else ("error",first[1] if first[0]=="error" else result[1])
        result=run(q["answer"])
        if not result or result[0]!="salida" or not result[1]:
            return None
        wrong={option:run(option) for option in q["options"] if option!=q["answer"]}
        if any(not value or value==result for value in wrong.values()):
            return None
        return dict(item,answer=q["answer"],options=q["options"],goal=result[1],optionNotes=wrong,
                    explanation=f"En la línea {q['editedLine']}, «{q['answer']}» cumple el mismo contrato con las entradas nuevas.")
    raise ValueError(f"Tipo de reto desconocido: {kind}")


def renamed(code,index):
    """Renombra una variable local sin cambiar operadores ni valores."""
    try:
        tree=ast.parse(code.replace("___","None"))
    except SyntaxError:
        return None
    forbidden={n.arg for n in ast.walk(tree) if isinstance(n,ast.arg)}
    forbidden.update(n.attr for n in ast.walk(tree) if isinstance(n,ast.Attribute))
    forbidden.update(n.name for n in ast.walk(tree) if isinstance(n,(ast.ClassDef,ast.FunctionDef)))
    names=[n.id for n in ast.walk(tree) if isinstance(n,ast.Name) and isinstance(n.ctx,ast.Store)
           and not n.id.startswith("_") and n.id not in forbidden]
    if not names or re.search(r"\b(?:eval|exec|globals|locals|vars)\s*\(",code):
        return None
    name=names[0]
    replacement=f"{name}_replica_{index}"
    tokens=list(tokenize.generate_tokens(StringIO(code).readline))
    lines=code.splitlines(keepends=True)
    for tok in reversed(tokens):
        if tok.type==tokenize.NAME and tok.string==name:
            row,col=tok.start
            lines[row-1]=lines[row-1][:col]+replacement+lines[row-1][col+len(name):]
    return "".join(lines)


def equivalents(q,distractors):
    kind=q["type"]
    if kind in {"choice","debug"}:
        return choice_variants(q)
    code=q["answer"] if kind=="order" else q["code"]
    ref=q.get("referenceCode")
    token=q["answer"] if kind in {"fill","patch"} else None
    assembled=[]
    distinct=set()
    same_result=[]
    for change in code_changes(code,token):
        changed=change.apply(code)
        if changed in distinct:
            continue
        distinct.add(changed)
        second=change.mirror(code,ref) if ref else None
        if ref and kind=="patch":
            second=second or ref
        if ref and not second:
            continue
        item=regenerate(q,changed,change,distractors,second)
        if not item:
            continue
        value=item.get("goal",item.get("solutionOutput",item["answer"]))
        original=q.get("goal",q.get("solutionOutput",q["answer"]))
        known=[x.get("goal",x.get("solutionOutput",x["answer"])) for x in assembled]
        if value==original or value in known:
            same_result.append(item)
            continue
        assembled.append(item)
        if len(assembled)==2:
            return assembled
    if len(assembled)<2:
        assembled.extend(same_result[:2-len(assembled)])
    for index in range(len(assembled)+1,3):
        changed=renamed(code,index) if kind in {"output","write"} and not ref else None
        item=regenerate(q,changed,None,distractors) if changed else None
        if item:
            item["recoveryKind"]="structure"
        else:
            item={k:q[k] for k in ("type","answer","prompt","code","explanation","options",
                                   "accepted","solutionOutput","goal","optionNotes","referenceCode",
                                   "referenceLabel","trace","executionError","editedLine","lines") if k in q}
            item["recoveryKind"]="structure"
        context=("Vuelve a trazar el mismo procedimiento y anota el primer valor intermedio antes de responder.",
                 "Comprueba el punto de decisión de este mismo procedimiento antes de obtener su resultado.")
        item["context"]=context[(index-1)%2]
        assembled.append(item)
    return assembled


def attach_protocol(bank,distractors):
    for module in bank:
        for lesson in module["lessons"]:
            for question in lesson["questions"]:
                question["variants"]=equivalents(question,distractors)
                assert len(question["variants"])==2 and all(v["type"]==question["type"] for v in question["variants"])
