"""Construye retos a partir de implementaciones alternativas y casos discriminantes."""
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path
from random import Random
import ast
from collections import Counter
import re

from variantes import FixtureLimit, inspect


ROOT = Path(__file__).resolve().parent
NAMES = ("a", "b", "c", "d")
ACTIVITIES = {
    "trace": "Predice la salida", "order": "Ordena el programa", "batch": "Sigue varios casos",
    "witness": "Detecta el caso límite", "agreement": "Encuentra un caso equivalente",
    "fingerprint": "Identifica la implementación", "audit": "Compara salidas",
    "coverage": "Diseña una prueba", "repair": "Repara el código",
    "exception": "Localiza la excepción", "identify": "Identifica la entrada",
    "compare_batch": "Audita un lote",
}


@dataclass(frozen=True)
class Suite:
    lesson: str
    title: str
    context: str
    fixtures: tuple
    setup: str
    implementations: tuple
    observations: tuple

    @property
    def primitives(self):
        return self.lesson.startswith("1.")

    def operands(self, index):
        fixture = self.fixtures[index]
        if isinstance(fixture, tuple):
            return dict(zip(("x", "y", "z"), fixture))
        return {"x": fixture}

    def expression(self, index):
        expression = self.implementations[index].removeprefix("return ")
        if isinstance(self.fixtures[0], tuple):
            return re.sub(r"\bx\[([012])\]", lambda m: "xyz"[int(m[1])], expression)
        return expression

    def call(self, operation, fixture, name="calcular"):
        if self.primitives:
            bindings = "\n".join(f"{key} = {value!r}" for key,value in self.operands(fixture).items())
            return f"{bindings}\nprint(repr({self.expression(operation)}))"
        return f"print(repr({name}({self.fixtures[fixture]!r})))"

    def definitions(self, indices, names=None):
        names = names or NAMES[:len(indices)]
        if self.primitives:
            return "\n\n".join(f"# {name}\n{self.expression(i)}" for i,name in zip(indices,names))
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
        suite = Suite(lesson,title,context,fixtures,setup,bodies,results)
        if suite.primitives:
            assert not setup and all(body.startswith("return ") and "\n" not in body for body in bodies)
            for f, outcomes in enumerate(results):
                for i, outcome in enumerate(outcomes):
                    check_source(suite.call(f,i),outcome)
        lessons.setdefault(lesson,[]).append(suite)
    assert len(lessons)==33 and all(len(items)==5 for items in lessons.values())
    return lessons


def choose(options,rng):
    if not options:
        return None
    return rng.choice(tuple(options))


def data_rows(suite, indices):
    if suite.primitives:
        rows = [", ".join(f"{k} = {v!r}" for k,v in suite.operands(i).items()) for i in indices]
    else:
        rows = [repr(suite.fixtures[i]) for i in indices]
    return "# Casos independientes\n" + "\n".join(f"# M{i+1}: {row}" for i,row in zip(indices,rows))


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
    source=suite.call(f,row)
    if not suite.primitives:
        source=suite.definitions((f,),("calcular",))+"\n\n"+source
    return mark(response(suite,"¿Qué imprime el programa?",source,answer,
                         f"Con la entrada mostrada, la operación produce {answer}. La traza sigue la evaluación de ese caso."),
                f,(row,))


def order(suite,rng):
    f=rng.randrange(4)
    row=choose([i for i,v in enumerate(suite.observations[f]) if not v.startswith("Error: ")],rng)
    if row is None:
        return None
    if suite.primitives:
        bindings, _ = suite.call(f,row).rsplit("\n",1)
        blocks=[bindings,f"resultado = {suite.expression(f)}","print(repr(resultado))"]
        why="Coloca primero los datos que usa la expresión, después el cálculo y por último la impresión."
    else:
        blocks=[suite.definitions((f,),("calcular",)),
                f"resultado = calcular({suite.fixtures[row]!r})","print(repr(resultado))"]
        why="La definición debe estar disponible antes de llamar a calcular. La impresión usa el resultado de esa llamada."
    code="\n".join(blocks)
    return mark(dict(type="order",case=suite.title,context=suite.context,prompt="Ordena los bloques para calcular y mostrar el informe.",
                     lines=blocks,answer=code,code="",
                     explanation=why),
                f,(row,))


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


def identify(suite,rng):
    f=rng.randrange(4)
    row=suite.observations[f]
    candidates=[i for i,v in enumerate(row) if not v.startswith("Error: ")
                and sum(other!=v for other in row)>=3]
    winner=choose(candidates,rng)
    if winner is None:
        return None
    run=[winner,*rng.sample([i for i,v in enumerate(row) if v!=row[winner]],3)]
    rng.shuffle(run)
    name="la expresión" if suite.primitives else "calcular"
    code=suite.definitions((f,),("calcular",))+"\n\n"+data_rows(suite,run)
    labels=[f"M{i+1}" for i in run]
    notes={label:f"En {label}, el resultado es {row[i]}." for label,i in zip(labels,run)}
    answer=f"M{winner+1}"
    result=response(suite,f"¿Qué entrada produce esta salida al aplicar {name}?",code,answer,notes[answer],
                    labels,"choice",notes)
    result["goal"]=row[winner]
    result["goalLabel"]="Salida observada"
    return mark(result,f,run)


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



def batch(suite,rng):
    f=rng.randrange(4)
    observations=suite.observations[f]
    valid=[i for i,v in enumerate(observations) if not v.startswith("Error: ")]
    if len(valid)<3:
        return None
    run=rng.sample(valid,min(4,len(valid)))
    if len({observations[i] for i in run})<2:
        return None
    calls="\n\n".join(suite.call(f,i) for i in run)
    source=calls if suite.primitives else suite.definitions((f,),("calcular",))+"\n\n"+calls
    expected="\n".join(observations[i] for i in run)
    explanations=" · ".join(f"caso {number} → {observations[i]}" for number,i in enumerate(run,1))
    return mark(response(suite,"¿Qué imprime el programa en los casos mostrados?",source,expected,
                         f"Evalúa cada entrada en el orden de las llamadas. {explanations}."),
                f,run)


def audit(suite,rng):
    functions=rng.sample(range(4),2)
    differing=[i for i,(a,b) in enumerate(zip(*(suite.observations[f] for f in functions)))
               if a!=b and not (a.startswith("Error: ") or b.startswith("Error: "))]
    i=choose(differing,rng)
    if i is None:
        return None
    operations=[suite.call(f,i,name) for f,name in zip(functions,NAMES)]
    if suite.primitives:
        bindings,first=operations[0].rsplit("\n",1)
        source="\n".join((bindings,first,operations[1].rsplit("\n",1)[1]))
    else:
        source=suite.definitions(functions)+"\n\n"+"\n".join(operations)
    a,b=(suite.observations[f][i] for f in functions)
    return mark(response(suite,"¿Qué imprime cada operación, en el orden mostrado?",source,f"{a}\n{b}",
                         f"La primera produce {a}. La segunda, con la misma entrada, produce {b}."),
                tuple(sorted(functions)),(i,))


def repair(suite,rng,require_multiple=False):
    run=rng.sample(range(len(suite.fixtures)),4)
    records=[tuple(row[i] for i in run) for row in suite.observations]
    contenders=[]
    for f, record in enumerate(records):
        if records.count(record)!=1 or any(v.startswith("Error: ") for v in record):
            continue
        masks=[{i for i,(left,right) in enumerate(zip(record,other)) if left!=right}
               for g,other in enumerate(records) if f!=g]
        if not require_multiple or not set.intersection(*masks):
            contenders.append(f)
    f=choose(contenders,rng)
    if f is None:
        return None

    if suite.primitives:
        options=[suite.expression(i) for i in range(4)]
        fragment="print(repr(___))"
        prompt="¿Qué expresión completa el código y reproduce las cuatro salidas?"
    elif all(body.startswith("return ") and "\n" not in body for body in suite.implementations):
        options=[body.removeprefix("return ") for body in suite.implementations]
        fragment="def calcular(x):\n    return ___"
        prompt="¿Qué expresión debe devolver calcular para reproducir estas salidas?"
    else:
        options=list(suite.implementations)
        fragment="def calcular(x):\n    ___"
        prompt="¿Qué cuerpo de la función supera todas las pruebas?"

    def log(observations):
        return "\n".join(f"M{i+1}: {v.replace(chr(10), ' ↵ ')}" for i,v in zip(run,observations))

    expected=log(records[f])
    source="\n\n".join(v for v in (suite.setup,fragment,data_rows(suite,run)) if v)
    result=response(suite,prompt,source,options[f],
                    f"El fragmento elegido coincide en las cuatro pruebas. {suite.context}",
                    options,"patch")
    result.update(goal=expected,goalLabel="Pruebas que debe superar",
                  optionNotes={option:["pruebas",log(records[i])] for i,option in enumerate(options) if i!=f},
                  editedLine=source[:source.index("___")].count("\n")+1)
    if suite.primitives:
        result["_traceSource"]=suite.call(f,run[0])
    else:
        result["_traceSource"]=suite.definitions((f,),("calcular",))+"\n\n"+suite.call(f,run[0])
    result["_traceExpected"]=records[f][0]
    return mark(result,f,run)


def compare_batch(suite,rng):
    functions=rng.sample(range(4),3)
    rows=[i for i in range(len(suite.fixtures))
          if all(not suite.observations[f][i].startswith("Error: ") for f in functions)
          and len({suite.observations[f][i] for f in functions})>1]
    if len(rows)<2:
        return None
    run=rng.sample(rows,2)
    values=[tuple(suite.observations[f][i] for i in run) for f in functions]
    if len(set(values))!=3:
        return None
    expected="\n".join(suite.observations[f][i] for i in run for f in functions)
    if len(expected)>2400:
        return None
    snippets=[]
    for i in run:
        calls=[suite.call(f,i,name) for f,name in zip(functions,NAMES)]
        if suite.primitives:
            calls=[calls[0],*(call.rsplit("\n",1)[1] for call in calls[1:])]
        snippets.append(f"# Caso M{i+1}\n"+"\n".join(calls))
    if not suite.primitives:
        snippets.insert(0,suite.definitions(functions))
    source="\n\n".join(snippets)
    analysis=" ".join(f"M{i+1} da "+", ".join(f"{n} → {suite.observations[f][i]}" for f,n in zip(functions,NAMES))+"."
                      for i in run)
    return mark(response(suite,"¿Qué imprime el programa al pasar las mismas dos muestras por las tres operaciones?",
                         source,expected,analysis),tuple(sorted(functions)),run)


MAKERS={name:globals()[name] for name in ACTIVITIES}
STAGES=(
    (8, ("trace","trace","order","audit")),
    (23, ("trace","batch","identify","witness","agreement","order")),
    (38, ("fingerprint","witness","batch","audit","identify")),
    (54, ("agreement","exception","fingerprint","repair","audit","identify")),
    (64, ("repair","coverage","fingerprint","batch","audit")),
    (94, ("coverage","repair","audit","fingerprint","batch","exception")),
    (100, ("coverage","fingerprint","repair","batch","audit","witness")),
)


def make_reto(suite, name, rng, seen, rank):
    versions=[]
    answers=set()
    signatures=set()
    circuits=set()
    fixtures=set()
    for _ in range(160):
        item=repair(suite,rng,require_multiple=rank>94) if name=="repair" else MAKERS[name](suite,rng)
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
                    check_source(version["_traceSource"],version.pop("_traceExpected"))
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
        names=list(dict.fromkeys((*allowed,"fingerprint","batch","audit")))
        if rank<=8:
            names=list(dict.fromkeys(allowed))
        if int(suites[0].lesson.split(".")[0])<4:
            names=[name for name in names if name!="exception"]
        ordered=names[(rank-1)%len(names):]+names[:(rank-1)%len(names)]
        ordered=sorted(ordered,key=lambda name:name==previous_name)
        if rank==100:
            ordered.insert(0,"compare_batch")
        offsets=[4] if rank>94 else [(rank+i)%4 for i in range(4)]
        offsets=sorted(offsets,key=lambda i:i==previous_suite)
        for name in ordered:
            for offset in offsets:
                item=make_reto(suites[offset],name,rng,seen,rank)
                if item:
                    break
            if item:
                result.append(dict(item,id=old["id"],rank=rank))
                previous_suite,previous_name=offset,name
                break
        else:
            raise RuntimeError(f"No hay tres tareas distintas para {old['id']}")
    counts=Counter(q["activity"] for q in result)
    assert len(result)==100 and len(counts)>=7, (suites[0].lesson,counts)
    return result
