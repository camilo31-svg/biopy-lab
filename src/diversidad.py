"""Construye retos a partir de implementaciones alternativas y casos discriminantes."""
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path
from random import Random
import ast
from collections import Counter

from variantes import FixtureLimit, inspect


ROOT = Path(__file__).resolve().parent
NAMES = ("a", "b", "c", "d")
ACTIVITIES = {
    "trace": "Predice la salida", "order": "Ordena el programa", "state": "Rastrea una ejecución",
    "witness": "Detecta el caso límite", "agreement": "Encuentra un caso equivalente",
    "fingerprint": "Identifica la implementación", "matrix": "Compara ejecuciones",
    "coverage": "Diseña una prueba", "complete": "Completa el criterio de control",
    "contract": "Verifica el contrato", "exception": "Localiza la excepción",
    "fallback": "Sigue el plan de contingencia",
}


@dataclass(frozen=True)
class Suite:
    title: str
    context: str
    fixtures: tuple
    setup: str
    implementations: tuple
    observations: tuple

    def definitions(self, indices, names=None):
        names = names or NAMES[:len(indices)]
        return "\n\n".join(filter(None, (self.setup, *(
            implementation(name,self.implementations[i]) for i,name in zip(indices,names)
        ))))


def implementation(name, body):
    return f"def {name}(x):\n" + "\n".join("    "+line for line in body.splitlines())


def value(code):
    try:
        return inspect(code)[0]
    except FixtureLimit:
        raise ValueError("El ejemplo supera el presupuesto de ejecución") from None
    except Exception as error:
        if type(error) is SyntaxError:
            raise
        return "Error: "+type(error).__name__


def read_suites():
    lessons={}
    for lineno,line in enumerate((ROOT/"casos.txt").read_text(encoding="utf-8").splitlines(),1):
        if not line or line.startswith("#"):
            continue
        try:
            lesson,title,context,inputs,setup,*bodies=line.split(" ~~ ")
            assert len(bodies)==4
            fixtures=tuple(ast.literal_eval(inputs))
            assert len(set(map(repr,fixtures)))>=7
            setup="" if setup=="-" else setup.replace("↵","\n")
            bodies=tuple(body.replace("↵","\n") if "↵" in body or body.startswith(("return ","raise ")) else "return "+body for body in bodies)
            results=tuple(tuple(value("\n".join(filter(None,(setup,implementation("solve",body),f"print(repr(solve({x!r})))"))))
                                for x in fixtures) for body in bodies)
            assert all(len(set(row))>=2 for row in results), results
            assert len(set(results))==4, results
        except Exception as error:
            raise RuntimeError(f"casos.txt, línea {lineno}: {line[:100]}") from error
        lessons.setdefault(lesson,[]).append(Suite(title,context,fixtures,setup,bodies,results))
    assert len(lessons)==33 and all(len(items)==5 for items in lessons.values())
    return lessons


def choose(options,rng):
    if not options:
        return None
    return rng.choice(tuple(options))


def data_rows(suite, indices, name="casos"):
    return f"{name} = {{\n" + "\n".join(f"    'M{i+1}': {suite.fixtures[i]!r}," for i in indices) + "\n}"


def driver(suite, functions, rows, body, names=None):
    task="def ejecutar():\n"+"\n".join("    "+line for line in body.splitlines())
    return "\n\n".join((suite.definitions(functions,names),CAPTURE,data_rows(suite,rows),task,"ejecutar()"))


def check_source(code,expected):
    actual=value(code)
    if actual!=expected:
        raise ValueError((expected,actual,code))


def response(suite,prompt,code,answer,explanation,options=None,kind="write",notes=None):
    result=dict(type=kind,prompt=prompt,code=code,answer=answer,explanation=explanation,
                case=suite.title,context=suite.context,traced=True)
    if options:
        assert len(set(options))==4 and answer in options
        result["options"]=list(options)
    if notes:
        result["choiceNotes"]=notes
    return result


def mark(result, circuit, fixtures):
    result["_circuit"] = circuit
    result["_fixtures"] = frozenset(fixtures)
    return result


def trace(suite,rng):
    f=rng.randrange(4)
    candidates=[i for i,v in enumerate(suite.observations[f]) if not v.startswith("Error: ")]
    row=choose(candidates,rng)
    if row is None:
        return None
    answer=suite.observations[f][row]
    source=suite.definitions((f,),("calcular",))+f"\n\nmuestra = {suite.fixtures[row]!r}\nprint(repr(calcular(muestra)))"
    return mark(response(suite,"¿Qué imprime el programa?",source,answer,
                         f"Aplica calcular al valor mostrado de muestra. repr convierte su resultado en el texto que imprime el programa: {answer}."),
                f,(row,))


def order(suite,rng):
    f=rng.randrange(4)
    row=choose([i for i,v in enumerate(suite.observations[f]) if not v.startswith("Error: ")],rng)
    if row is None:
        return None
    blocks=[suite.definitions((f,),("calcular",)),
            f"resultado = calcular({suite.fixtures[row]!r})",
            "informe = repr(resultado)",
            "print(informe)"]
    code="\n".join(blocks)
    return mark(dict(type="order",case=suite.title,context=suite.context,prompt="Ordena los bloques para calcular y mostrar el informe.",
                     lines=blocks,answer=code,code="",
                     explanation="Define calcular, ejecútala con la muestra y convierte el resultado en texto antes de imprimirlo."),
                f,(row,))


CAPTURE = """def observar(funcion, muestra):
    try:
        return repr(funcion(muestra))
    except Exception as error:
        return "Error: " + type(error).__name__"""


def state(suite,rng):
    f,g=rng.sample(range(4),2)
    i,j,k=rng.sample(range(len(suite.fixtures)),3)
    frames=(i,j,k)
    style=rng.randrange(3)
    if style==0:
        code="""salidas = []
for identificador, muestra in casos.items():
    if observar(control, muestra) == observar(medir, muestra):
        salidas.append(identificador)
print(salidas)"""
        answer=repr([f"M{row+1}" for row in frames if suite.observations[f][row]==suite.observations[g][row]])
        text="¿Qué identificadores quedan en salidas?"
    elif style==1:
        code="""primero = next(iter(casos.values()))
base = observar(control, primero)
salidas = [etiqueta for etiqueta, muestra in casos.items()
           if observar(medir, muestra) == base]
print(salidas)"""
        answer=repr([f"M{row+1}" for row in frames if suite.observations[g][row]==suite.observations[f][i]])
        text="¿Qué muestras reproducen la salida del control inicial?"
    else:
        code="""registro = {}
for clave, datos in casos.items():
    salida = observar(medir, datos)
    registro.setdefault(salida, []).append(clave)
print(list(registro.values()))"""
        groups={}
        for row in frames:
            groups.setdefault(suite.observations[g][row],[]).append(f"M{row+1}")
        answer=repr(list(groups.values()))
        text="¿Cómo se agrupan los identificadores por resultado observado?"
    implementations=(f,g) if style!=2 else (g,)
    names=("control","medir") if style!=2 else ("medir",)
    source=driver(suite,implementations,frames,code,names)
    return mark(response(suite,text,source,answer,
                         "Sigue el orden de inserción de casos. Las comparaciones utilizan la representación completa del valor o el nombre de la excepción."),
                (tuple(sorted(implementations)),style),frames)


def discriminant(suite,rng,wanted):
    f,g=rng.sample(range(4),2)
    pairs=list(zip(suite.observations[f],suite.observations[g]))
    if wanted=="exception":
        matches=[a.startswith("Error: ") != b.startswith("Error: ") for a,b in pairs]
        prompt="¿Qué muestra hace que una implementación devuelva un valor y la otra lance una excepción?"
    else:
        matches=[(a==b)==(wanted=="agreement") for a,b in pairs]
        prompt=("¿En qué muestra coinciden los resultados observados?" if wanted=="agreement" else
                "¿Qué muestra revela una diferencia entre las dos implementaciones?")
    good=choose([i for i,yes in enumerate(matches) if yes],rng)
    wrong=[i for i,yes in enumerate(matches) if not yes]
    if good is None or len(wrong)<3:
        return None
    selected=[good,*rng.sample(wrong,3)]
    rng.shuffle(selected)
    labels=[f"M{i+1}" for i in selected]
    notes={f"M{i+1}":f"a → {pairs[i][0]}. b → {pairs[i][1]}." for i in selected}
    answer=f"M{good+1}"
    code=suite.definitions((f,g))+"\n\n"+data_rows(suite,selected)
    return mark(response(suite,prompt,code,answer,notes[answer],labels,"choice",notes),
                tuple(sorted((f,g))),(good,))


def witness(suite,rng):
    return discriminant(suite,rng,"witness")


def agreement(suite,rng):
    return discriminant(suite,rng,"agreement")


def exception(suite,rng):
    return discriminant(suite,rng,"exception")


def fingerprint(suite,rng):
    candidates=rng.sample(range(4),4)
    run=rng.sample(range(len(suite.fixtures)),3)
    samples=[tuple(suite.observations[f][i] for i in run) for f in candidates]
    winner=choose([i for i,sample in enumerate(samples) if samples.count(sample)==1],rng)
    if winner is None:
        return None
    source=suite.definitions(candidates)+"\n\n"+data_rows(suite,run)
    notes={n: " · ".join(f"M{i+1} → {v}" for i,v in zip(run,observed))
           for n,observed in zip(NAMES,samples)}
    goal="\n".join(f"M{i+1}: {v}" for i,v in zip(run,samples[winner]))
    result=response(suite,"¿Qué función pudo generar esta bitácora?",source,NAMES[winner],
                    f"Los tres resultados coinciden con {NAMES[winner]}. {notes[NAMES[winner]]}.",NAMES,"choice",notes)
    result["goal"]=goal
    result["goalLabel"]="Bitácora observada"
    return mark(result,candidates[winner],run)


def matrix(suite,rng):
    functions=rng.sample(range(4),3)
    run=rng.sample(range(len(suite.fixtures)),4)
    style=rng.randrange(2)
    criterion=("salidas.count(salidas[0])" if style==0 else "len(set(salidas))")
    outcome=lambda xs: xs.count(xs[0]) if style==0 else len(set(xs))
    expected=repr({f"M{i+1}":outcome([suite.observations[f][i] for f in functions]) for i in run})
    source=driver(suite,functions,run,
        "resumen = {}\nfor clave, muestra in casos.items():\n"
        "    salidas = [observar(f, muestra) for f in (a, b, c)]\n"
        f"    resumen[clave] = {criterion}\nprint(resumen)")
    purpose="cuenta las funciones que coinciden con a, incluida a" if style==0 else "cuenta las observaciones distintas, incluidas las excepciones"
    return mark(response(suite,"¿Qué mapa de recuentos produce la auditoría?",source,expected,
                         f"El programa {purpose}. Construye un recuento separado para cada muestra."),
                (tuple(sorted(functions)),style),run)


def coverage(suite,rng):
    funcs=rng.sample(range(4),4)
    run=list(range(len(suite.fixtures)))
    masks={i:{f for f in funcs[1:] if suite.observations[funcs[0]][i]!=suite.observations[f][i]} for i in run}
    pairs=list(combinations(run,2))
    good=[p for p in pairs if len(masks[p[0]]|masks[p[1]])==3 and max(map(lambda i:len(masks[i]),p))<3]
    wrong=[p for p in pairs if len(masks[p[0]]|masks[p[1]])<3]
    best=choose(good,rng)
    if best is None or len(wrong)<3:
        return None
    selected=[best,*rng.sample(wrong,3)]
    names={f:label for f,label in zip(funcs,NAMES)}
    def label(pair):
        return f"M{pair[0]+1} + M{pair[1]+1}"
    def explanation(pair):
        return " · ".join(
            f"M{i+1} detecta {', '.join(sorted(names[f] for f in masks[i])) or 'ninguna'}"
            for i in pair
        )+"."
    code=suite.definitions(funcs)+"\n\n"+data_rows(suite,sorted({i for pair in selected for i in pair}))
    options=[label(pair) for pair in selected]
    return mark(response(suite,"¿Qué pareja detecta las tres alternativas distintas de a, sin que una sola muestra las detecte todas?",
                         code,label(best),explanation(best),options,"choice",{label(p):explanation(p) for p in selected}),
                funcs[0],best)


def complete(suite,rng):
    funcs=rng.sample(range(4),3)
    run=rng.sample(range(len(suite.fixtures)),4)
    predicates=(
        ("va == vb and va != vc", lambda a,b,c:a==b and a!=c,"a y b coinciden, pero c difiere"),
        ("va != vb and va == vc", lambda a,b,c:a!=b and a==c,"a y c coinciden, pero b difiere"),
        ("va != vb and vb == vc", lambda a,b,c:a!=b and b==c,"b y c coinciden, pero a difiere"),
        ("len({va, vb, vc}) == 3", lambda a,b,c:len({a,b,c})==3,"las tres observaciones son distintas"),
        ("va == vb == vc", lambda a,b,c:a==b==c,"las tres observaciones coinciden"),
        ("va != vb or va != vc", lambda a,b,c:a!=b or a!=c,"alguna alternativa difiere de a"),
        ("vb != vc", lambda a,b,c:b!=c,"b y c difieren"),
    )
    records={i:tuple(suite.observations[f][i] for f in funcs) for i in run}
    groups=[tuple(i for i,rec in records.items() if eval_fn(*rec)) for _,eval_fn,_ in predicates]
    potential=[i for i,g in enumerate(groups) if g and sum(g!=x for x in groups)>=3]
    winner=choose(potential,rng)
    if winner is None:
        return None
    other=rng.sample([i for i,g in enumerate(groups) if g!=groups[winner]],3)
    labels=lambda rows:repr([f"M{i+1}" for i in rows])
    source=driver(suite,funcs,run,
        "aceptadas = []\nfor clave, muestra in casos.items():\n"
        "    va, vb, vc = (observar(f, muestra) for f in (a, b, c))\n"
        "    if ___:\n        aceptadas.append(clave)\nprint(aceptadas)")
    goal=labels(groups[winner])
    answer,_,concept=predicates[winner]
    notes={predicates[i][0]:["salida",labels(groups[i])] for i in other}
    result=response(suite,"¿Qué condición reproduce la lista de muestras aceptadas?",source,answer,
                    f"La condición seleccionada comprueba si {concept}. Para estas muestras, produce exactamente {goal}.",
                    [answer,*(predicates[i][0] for i in other)],"patch")
    result.update(goal=goal,optionNotes=notes,editedLine=source[:source.index("___")].count("\n")+1)
    return mark(result,(tuple(sorted(funcs)),winner),run)


def contract(suite,rng):
    f,g,h=rng.sample(range(4),3)
    run=rng.sample(range(len(suite.fixtures)),4)
    source=driver(suite,(f,g,h),run,
        "aprobadas = []\ndivergencias = []\nfor clave, muestra in casos.items():\n"
        "    sa, sb, sc = (observar(f, muestra) for f in (a, b, c))\n"
        "    if sa == sb and not sa.startswith('Error: '):\n        aprobadas.append(clave)\n"
        "    if sb != sc:\n        divergencias.append(clave)\n"
        "print([k for k in aprobadas if k in divergencias])")
    pairs=[tuple(suite.observations[x][i] for x in (f,g,h)) for i in run]
    accepted=[f"M{i+1}" for i,(a,b,c) in zip(run,pairs) if a==b!=c and not a.startswith("Error: ")]
    expected=repr(accepted)
    return mark(response(suite,"¿Qué muestras pasan las dos comprobaciones del programa?",source,expected,
                         "La primera comprobación exige que a y b coincidan en un resultado válido. La segunda exige que b y c difieran. Se conservan las muestras presentes en ambas listas."),
                (min(f,g),max(f,g),h),run)


def fallback(suite,rng):
    functions=rng.sample(range(4),3)
    run=rng.sample(range(len(suite.fixtures)),5)
    recovery=rng.randrange(2)
    observations={i:tuple(suite.observations[f][i] for f in functions) for i in run}
    rule="p == q and not p.startswith('Error: ')" if recovery==0 else "not p.startswith('Error: ') and r.startswith('Error: ')"
    accepted={}
    for i,(p,q,r) in observations.items():
        trust=p==q and not p.startswith("Error: ") if recovery==0 else not p.startswith("Error: ") and r.startswith("Error: ")
        if trust:
            accepted[f"M{i+1}"]=(NAMES[0],p)
        elif not r.startswith("Error: "):
            accepted[f"M{i+1}"]=(NAMES[2],r)
    if not accepted:
        return None
    source=driver(suite,functions,run,
        "auditoria = {}\nfor clave, muestra in casos.items():\n"
        "    p, q, r = (observar(f, muestra) for f in (a, b, c))\n"
        f"    if {rule}:\n        auditoria[clave] = ('a', p)\n"
        "    elif not r.startswith('Error: '):\n        auditoria[clave] = ('c', r)\n"
        "print([(k, f) for k, (f, _) in auditoria.items()])")
    expected=repr([(k,f) for k,(f,_) in accepted.items()])
    purpose="a y b coinciden y a devuelve un valor" if recovery==0 else "a devuelve un valor y c lanza una excepción"
    return mark(response(suite,"¿Qué función aporta el resultado de cada muestra que llega al informe?",source,expected,
                         f"El programa usa a cuando {purpose}. En los demás casos usa c si devuelve un valor. Las muestras sin una salida aceptada se omiten."),
                (functions[0],functions[2],recovery),run)


MAKERS={name:globals()[name] for name in ACTIVITIES}
STAGES=(
    (8, ("trace","trace","order","state")),
    (23, ("trace","state","witness","agreement","order")),
    (38, ("fingerprint","witness","matrix","state","exception")),
    (54, ("agreement","exception","fingerprint","complete","matrix")),
    (64, ("fallback","coverage","complete","fingerprint","matrix")),
    (94, ("coverage","matrix","complete","contract","fallback","fingerprint","exception")),
    (100, ("coverage","fingerprint","matrix","complete","contract","fallback")),
)


def make_reto(suite, name, rng, seen):
    versions=[]
    answers=set()
    signatures=set()
    circuits=set()
    fixtures=set()
    for _ in range(160):
        item=MAKERS[name](suite,rng)
        if not item:
            continue
        if item["type"]=="order":
            # La elección compara dependencias, no el orden aleatorio de los botones.
            signature=(item["type"],item["answer"])
        else:
            signature=(item["type"],item.get("goal",""),item["code"])
        logical_answer=(item["answer"] if name!="order" else item["lines"][1])
        circuit=item.pop("_circuit")
        rows=item.pop("_fixtures")
        if signature in seen or signature in signatures or logical_answer in answers or circuit in circuits or rows in fixtures:
            continue
        signatures.add(signature)
        answers.add(logical_answer)
        circuits.add(circuit)
        fixtures.add(rows)
        item["activity"]=ACTIVITIES[name]
        versions.append(item)
        if len(versions)==3:
            seen.update(signatures)
            for version in versions:
                if version["type"]=="write":
                    check_source(version["code"],version["answer"])
                if version["type"]=="patch":
                    for option,note in version["optionNotes"].items():
                        check_source(version["code"].replace("___",option),note[1])
                    check_source(version["code"].replace("___",version["answer"]),version["goal"])
            main,*alternates=versions
            main["variants"]=alternates
            return main
    return None


def rebuild_lesson(suites, original, seed):
    """Conserva las posiciones de progreso y reserva un caso nuevo para el examen."""
    rng=Random(seed)
    seen=set()
    result=[]
    previous_suite=None
    previous_name=None
    for old in original:
        rank=old["rank"]
        allowed=next(allowed for end,allowed in STAGES if rank<=end)
        names=list(dict.fromkeys((*allowed,"fingerprint","matrix","state")))
        if rank<=8:
            names=list(dict.fromkeys(allowed))
        ordered=names[(rank-1)%len(names):]+names[:(rank-1)%len(names)]
        ordered=sorted(ordered,key=lambda name:name==previous_name)
        offsets=[4] if rank>94 else [(rank+i)%4 for i in range(4)]
        offsets=sorted(offsets,key=lambda i:i==previous_suite)
        for name in ordered:
            for offset in offsets:
                item=make_reto(suites[offset],name,rng,seen)
                if item:
                    break
            if item:
                result.append(dict(item,id=old["id"],rank=rank))
                previous_suite,previous_name=offset,name
                break
        else:
            raise RuntimeError(f"No hay tres tareas distintas para {old['id']}")
    assert len(result)==100 and len(Counter(q["activity"] for q in result))>=7
    return result
