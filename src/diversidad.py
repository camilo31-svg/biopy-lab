"""Construye retos a partir de implementaciones alternativas y casos discriminantes."""
from dataclasses import dataclass
from functools import cached_property
from io import StringIO
from itertools import combinations, permutations
from pathlib import Path
from random import Random
import ast
from collections import Counter
import re
import tokenize

from variantes import FixtureLimit, inspect


ROOT = Path(__file__).resolve().parent
NAMES = ("a", "b", "c", "d")
ACTIVITIES = {
    "trace": "Predice la salida", "order": "Ordena el programa", "batch": "Sigue varios casos",
    "witness": "Detecta el caso límite", "agreement": "Encuentra un caso equivalente",
    "fingerprint": "Identifica la implementación", "audit": "Compara salidas",
    "coverage": "Diseña una prueba", "repair": "Repara el código",
    "exception": "Localiza la excepción", "identify": "Identifica la entrada",
    "compare_batch": "Audita un lote", "debug_patch": "Corrige el error",
    "debug_locate": "Localiza el fallo", "fill": "Completa el código",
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

    @cached_property
    def completions(self):
        return completion_patterns(self)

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


def case_log(run, observations):
    return "\n".join(f"M{i+1}: {v.replace(chr(10), ' ↵ ')}" for i,v in zip(run,observations))


def executable(suite, operation, fixture):
    call = suite.call(operation,fixture)
    if suite.primitives:
        return call
    return suite.definitions((operation,),("calcular",))+"\n\n"+call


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


def response(suite,prompt,code,answer,explanation,options=None,kind="choice",notes=None):
    result=dict(type=kind,prompt=prompt,code=code,answer=answer,explanation=explanation,
                case=suite.title,context=suite.context,traced=True)
    if options:
        assert 2<=len(options)<=4 and len(set(options))==len(options) and answer in options
        result["options"]=list(options)
    if notes:
        result["choiceNotes"]=notes
    return result


def mark(result, circuit, fixtures):
    result["_circuit"] = circuit
    result["_fixtures"] = frozenset(fixtures)
    return result


def output_question(suite, rng, prompt, source, calls, explanation):
    results = [suite.observations[f][i] for f,i in calls]
    answer = "\n".join(results)
    alternatives = list(dict.fromkeys(
        "\n".join([*results[:j],outcome,*results[j+1:]])
        for j,(f,i) in enumerate(calls)
        for outcome in (*[row[i] for row in suite.observations],*suite.observations[f])
        if outcome != results[j] and not outcome.startswith("Error: ")
        and outcome.count("\n") == results[j].count("\n")
    ))
    if len(calls)>1 and len(set(results))>1:
        shifted = "\n".join(results[1:]+results[:1])
        if shifted!=answer and shifted not in alternatives:
            alternatives.insert(0,shifted)
    if not alternatives:
        return None
    pool = rng.sample(alternatives,min(3,len(alternatives)))
    return response(suite,prompt,source,answer,explanation,[answer,*pool],"output")


def trace(suite,rng):
    f=rng.randrange(4)
    candidates=[i for i,v in enumerate(suite.observations[f]) if not v.startswith("Error: ")]
    row=choose(candidates,rng)
    if row is None:
        return None
    answer=suite.observations[f][row]
    source=executable(suite,f,row)
    result=output_question(suite,rng,"¿Qué imprime el programa?",source,[(f,row)],
                           f"Con la entrada mostrada, la operación produce {answer}. La traza sigue la evaluación de ese caso.")
    return mark(result,f,(row,)) if result else None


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
    operation="expresión" if suite.primitives else "función"
    result=response(suite,f"¿Qué {operation} pudo generar esta bitácora?",source,NAMES[winner],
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
    explanations=" · ".join(f"caso {number} → {observations[i]}" for number,i in enumerate(run,1))
    result=output_question(suite,rng,"¿Qué imprime el programa en los casos mostrados?",source,[(f,i) for i in run],
                           f"Evalúa cada entrada en el orden de las llamadas. {explanations}.")
    return mark(result,f,run) if result else None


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
    result=output_question(suite,rng,"¿Qué imprime cada operación, en el orden mostrado?",source,[(f,i) for f in functions],
                           f"La primera produce {a}. La segunda, con la misma entrada, produce {b}.")
    return mark(result,tuple(sorted(functions)),(i,)) if result else None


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

    expected=case_log(run,records[f])
    source="\n\n".join(v for v in (suite.setup,fragment,data_rows(suite,run)) if v)
    result=response(suite,prompt,source,options[f],
                    f"El fragmento elegido coincide en las cuatro pruebas. {suite.context}",
                    options,"patch")
    result.update(goal=expected,goalLabel="Pruebas que debe superar",
                  optionNotes={option:["pruebas",case_log(run,records[i])] for i,option in enumerate(options) if i!=f},
                  editedLine=source[:source.index("___")].count("\n")+1)
    result["_traceSource"]=executable(suite,f,run[0])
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
    result=output_question(suite,rng,"¿Qué imprime el programa al pasar las mismas dos muestras por las tres operaciones?",
                           source,[(f,i) for i in run for f in functions],analysis)
    return mark(result,tuple(sorted(functions)),run) if result else None


def differing_fragments(suite):
    bodies=[(suite.expression(i),) if suite.primitives else tuple(body.splitlines())
            for i,body in enumerate(suite.implementations)]
    shortest=min(map(len,bodies))
    start=0
    end=0
    while start+1<shortest and len({body[start] for body in bodies})==1:
        start+=1
    while start+end+1<shortest and len({body[-end-1] for body in bodies})==1:
        end+=1
    return start,["\n".join(body[start:len(body)-end]) for body in bodies]


def bug_context(result,suite,buggy,correct,case):
    before=suite.observations[buggy][case]
    after=suite.observations[correct][case]
    assert before!=after and not after.startswith("Error: ")
    result.update(bugExample=f"M{case+1} con el código mostrado → {before}",
                  bugExpected=f"M{case+1} con la corrección → {after}",
                  _bugSource=executable(suite,buggy,case),_bugExpected=before,
                  _traceSource=executable(suite,correct,case),_traceExpected=after)
    return result


def debug_patch(suite,rng,rank):
    run=rng.sample(range(len(suite.fixtures)),2 if rank<=23 else (3 if rank<=64 else 4))
    outcomes=[tuple(values[i] for i in run) for values in suite.observations]
    pairs=[(bad,good) for bad,good in permutations(range(4),2)
           if outcomes.count(outcomes[good])==1 and not any(v.startswith("Error: ") for v in outcomes[good])]
    if not pairs:
        return None
    partial=[(bad,good) for bad,good in pairs if any(a==b for a,b in zip(outcomes[bad],outcomes[good]))]
    buggy,correct=rng.choice(partial or pairs)
    witness=next(i for i in run if suite.observations[buggy][i]!=suite.observations[correct][i])
    start,options=differing_fragments(suite)
    if len(set(options))!=4:
        return None
    source=executable(suite,buggy,run[0])+"\n\n"+data_rows(suite,run)
    if suite.primitives:
        line=len(suite.operands(run[0]))+1
    else:
        line=(len(suite.setup.splitlines())+2 if suite.setup else 0)+2+start
    result=response(suite,"¿Qué cambio corrige el fragmento marcado y supera todas las pruebas?",
                    source,options[correct],
                    f"El fragmento original falla en M{witness+1}. Aplica el cambio a las mismas entradas y compara sus salidas. {suite.context}",
                    [option for i,option in enumerate(options) if i!=buggy],"debug")
    result.update(goal=case_log(run,outcomes[correct]),goalLabel="Resultados que debe producir",
                  editedLine=line,optionNotes={
                      options[i]:["pruebas",case_log(run,outcomes[i])]
                      for i in range(4) if i not in (buggy,correct)
                  },editedThrough=line+options[buggy].count("\n"))
    return mark(bug_context(result,suite,buggy,correct,witness),(buggy,correct),run)


def debug_locate(suite,rng,rank):
    actual=rng.sample(range(4),3)
    replacement=next(i for i in range(4) if i not in actual)
    culprit=rng.randrange(3)
    wanted=list(actual)
    buggy=actual[culprit]
    wanted[culprit]=replacement
    valid=[i for i in range(len(suite.fixtures))
           if int(suite.lesson.split(".")[0])>=4 or not any(suite.observations[f][i].startswith("Error: ") for f in wanted)]
    count=1 if rank<=23 else (2 if rank<=64 else 3)
    if len(valid)<count:
        return None
    run=rng.sample(valid,count)
    failing=[i for i in run if suite.observations[buggy][i]!=suite.observations[replacement][i]
             and not suite.observations[replacement][i].startswith("Error: ")]
    if not failing:
        return None
    labels=["Bloque A","Bloque B","Bloque C"]
    segments=[]
    for label,f,name in zip(labels,actual,NAMES):
        body=suite.expression(f) if suite.primitives else implementation(name,suite.implementations[f])
        segments.append(f"# {label}\n{body}")
    source="\n\n".join(filter(None,(suite.setup,*segments,data_rows(suite,run))))
    expected="\n\n".join(f"{label}\n"+case_log(run,[suite.observations[f][i] for i in run])
                         for label,f in zip(labels,wanted))
    witness=failing[0]
    notes={
        label:f"{label} sí produce los resultados requeridos en las entradas mostradas."
        for i,label in enumerate(labels) if i!=culprit
    }
    answer=labels[culprit]
    result=response(suite,"¿Qué bloque contiene el fallo que explica la salida incorrecta?",
                    source,answer,f"{answer} es el único que se desvía. {suite.context}",labels,"locate",notes)
    if "Error: " in expected:
        result["context"]+=" Comprueba cada bloque por separado. Una salida «Error: …» indica la excepción esperada."
    result.update(goal=expected,goalLabel="Resultados esperados por bloque")
    return mark(bug_context(result,suite,buggy,replacement,witness),(buggy,replacement),run)


TOKEN_GROUPS=(
    "int float str bool type round", "% // / * ** + -", "< > <= >= == != and or",
    "strip lstrip rstrip lower upper casefold replace", "find index rfind count",
    "append extend insert remove pop clear", "get keys values items setdefault",
    "read readline readlines getvalue", "encode decode", "len sum min max sorted",
    "fetchall fetchone fetchmany", "search match fullmatch findall finditer",
    "iter find findall itertext", "basename dirname split splitext",
    "start end span group groups groupdict",
    "return print yield", "dumps loads dump load", "seek tell read readline",
    "sub subn split findall", "M MULTILINE S DOTALL I IGNORECASE",
    "feed close reset", "escape unescape", "handle_starttag handle_endtag handle_data",
    "Parse ParseFile", "StartElementHandler EndElementHandler CharacterDataHandler",
    "urlsplit urlparse urljoin", "urlencode quote quote_plus unquote unquote_plus",
    "parse_qs parse_qsl", "path query fragment scheme netloc",
    "execute executemany executescript", "commit rollback",
)
SQL_GROUPS=(
    "COUNT SUM MIN MAX AVG", "WHERE HAVING", "ASC DESC", "LEFT INNER CROSS",
    "IGNORE REPLACE ABORT", "CASCADE RESTRICT", "PRIMARY UNIQUE CHECK",
)


def completion_patterns(suite):
    alternatives=[]
    words=[tuple(group.split()) for group in TOKEN_GROUPS]
    names=tuple(dict.fromkeys(re.findall(r"^def ([a-zA-Z_]\w*)\(",suite.setup,re.M)))
    if len(names)>1:
        words.append(names)
    sql_words=[tuple(group.split()) for group in SQL_GROUPS] if suite.lesson.startswith("10.") else []
    def scan(source, part):
        lines=source.splitlines(keepends=True)
        for token in tokenize.generate_tokens(StringIO(source).readline):
            if token.type not in (tokenize.NAME,tokenize.OP,tokenize.STRING):
                continue
            start=sum(map(len,lines[:token.start[0]-1]))+token.start[1]
            if token.type==tokenize.STRING:
                for match in re.finditer(r"\b[A-Z]+\b",token.string):
                    word=match[0]
                    group=next((group for group in sql_words if word in group),None)
                    if group:
                        alternatives.append((part,source[:start+match.start()]+"___"+source[start+match.end():],word,group,True))
            else:
                groups=[group for group in words if token.string in group]
                if groups:
                    group=tuple(dict.fromkeys(word for group in groups for word in group))
                    stop=start+len(token.string)
                    alternatives.append((part,source[:start]+"___"+source[stop:],token.string,group,False))
    for f,body in enumerate(suite.implementations):
        scan(suite.expression(f) if suite.primitives else body,f)
    if suite.setup:
        scan(suite.setup,None)
    return alternatives


def fill(suite,rng):
    target=choose(suite.completions,rng)
    if target is None:
        return None
    part,fragment,token,group,sql=target
    f=rng.randrange(4) if part is None else part
    valid=[i for i,v in enumerate(suite.observations[f]) if not v.startswith("Error: ")]
    if len(valid)<2:
        return None
    run=rng.sample(valid,2)
    if suite.primitives:
        def candidate(index,word):
            binding=suite.call(f,index).rsplit("\n",1)[0]
            return binding+f"\nprint(repr({fragment.replace('___',word,1)}))"
    else:
        def candidate(index,word):
            replaced=fragment.replace("___",word,1)
            setup=replaced if part is None else suite.setup
            body=suite.implementations[f] if part is None else replaced
            return "\n\n".join(filter(None,(setup,implementation("calcular",body),suite.call(f,index))))
    source=candidate(run[0],"___")
    expected=[suite.observations[f][i] for i in run]
    accepted=[token]
    for word in group:
        if word==token:
            continue
        try:
            if all(value(candidate(i,word))==outcome for i,outcome in zip(run,expected)):
                accepted.append(word)
        except (SyntaxError,ValueError):
            continue
    if len(accepted)==len(group):
        return None
    prompt="¿Qué palabra de SQL completa la consulta para las dos entradas?" if sql else "¿Qué nombre u operador completa el código para las dos entradas?"
    result=response(suite,prompt,
                    source+"\n\n"+data_rows(suite,run),token,
                    f"Con {token}, la operación produce los dos resultados pedidos. {suite.context}",kind="fill")
    result.update(goal=case_log(run,expected),goalLabel="Resultados que debe producir",accepted=accepted,
                  editedLine=source[:source.index("___")].count("\n")+1,
                  sqlFill=sql,_traceSource=candidate(run[0],token),_traceExpected=expected[0])
    return mark(result,(f,token),run)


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
        if name=="repair":
            item=repair(suite,rng,require_multiple=rank>94)
        elif name in ("debug_patch","debug_locate"):
            item=MAKERS[name](suite,rng,rank)
        else:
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
                if version["type"]=="output":
                    check_source(version["code"],version["answer"])
                if "_traceSource" in version:
                    check_source(version["_traceSource"],version.pop("_traceExpected"))
                if "_bugSource" in version:
                    check_source(version.pop("_bugSource"),version.pop("_bugExpected"))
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
    debug_ranks=(*range(9,91,3),96,99)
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
        if rank in debug_ranks:
            ordered=["debug_patch" if rank%2==0 else "debug_locate"]
        if rank in (17,29,44,59,74,89):
            ordered.insert(0,"fill")
        if rank==97 and suites[0].lesson=="11.3":
            ordered=["coverage",*(name for name in ordered if name!="coverage")]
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
    assert sum(q["type"] in ("debug","locate") for q in result)==30
    return result
