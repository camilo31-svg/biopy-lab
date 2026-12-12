"""Crea variantes de datos y verifica su salida antes de publicar la app."""
import ast
import contextlib
from functools import lru_cache
import io
import re
import tokenize


@lru_cache(maxsize=5000)
def inspect(code):
    env = {}
    with contextlib.redirect_stdout(io.StringIO()) as out:
        exec(compile(code, "<variante de aprendizaje>", "exec"), env)
    sample = []
    for k, v in reversed(list(env.items())):
        if not k.startswith("_") and type(v) in (str, list, tuple, dict, int, float, bool, type(None)):
            text = repr(v)
            if len(text) <= 68 and "0x" not in text:
                sample.append(f"{k} = {text}")
            if len(sample) == 3:
                break
    return out.getvalue().strip(), "; ".join(reversed(sample))


def shift_text(value, i):
    if "def " in value or "class " in value or re.match(r"\s*(SELECT|CREATE|INSERT|DELETE|UPDATE|WITH)\b", value, re.I):
        return value
    seq_shift = str.maketrans("ACGTacgt", "CGTAcgta" if i % 2 else "GTACgtac")
    if re.fullmatch(r"[ACGTacgt]{2,18}",value):
        edited = value.translate(seq_shift)
        if i == 2:
            return edited + edited[0]
        if i == 3:
            return edited[:-1]
    value2 = re.sub(r"(?<![A-Za-z0-9])[ACGTacgt]{2,18}(?![A-Za-z0-9])", lambda m: m[0].translate(seq_shift), value)
    if value2 != value:
        return value2
    return re.sub(r"(?<=[mM])\d+|(?<![\w.])\d+(?![\w.])",
                  lambda m: str(int(m[0]) + i).zfill(len(m[0])), value)


def mutations(code):
    lines = code.splitlines(keepends=True)
    candidates = []
    try:
        tokens = tokenize.generate_tokens(io.StringIO(code).readline)
        indent = 0
        for token in tokens:
            row, col = token.start
            if token.type == tokenize.INDENT:
                indent += 1
            elif token.type == tokenize.DEDENT:
                indent -= 1
            if indent or row != token.end[0] or token.type not in {tokenize.NUMBER, tokenize.STRING}:
                continue
            line = lines[row-1].lstrip()
            if line.startswith(("print(", "assert ", "import ", "from ")) or line.startswith("#"):
                continue
            try:
                original = ast.literal_eval(token.string)
            except (ValueError, SyntaxError):
                continue
            if type(original) in (int, float, str, bytes):
                candidates.append((token, original))
    except (tokenize.TokenError, IndentationError):
        return
    for i in (1, 2, 3, 5):
        for token, original in candidates:
            if isinstance(original, str):
                value = shift_text(original, i)
            elif isinstance(original, bytes):
                try:
                    value = shift_text(original.decode(), i).encode()
                except UnicodeError:
                    continue
            else:
                value = original + i
            if value == original:
                continue
            copy = lines[:]
            row, begin = token.start
            _, end = token.end
            copy[row-1] = copy[row-1][:begin] + repr(value) + copy[row-1][end:]
            yield "".join(copy)


def variant_choices(code, answer, prior, distractors, kind):
    values = [answer, *distractors(answer, prior)]
    return {
        "type":kind, "prompt":"¿Qué imprime el programa con estos datos?",
        "code":code, "answer":answer, "options":values,
    }


def direct(q, distractors):
    kind = q["type"]
    code = q.get("code") if kind != "order" else q["answer"]
    if not code or kind in {"choice", "debug"}:
        return []
    output = []
    seen = {q["answer"]}
    original_response = None
    if kind in {"fill", "order"}:
        original_response, _ = inspect(code.replace("___", q["answer"], 1) if kind == "fill" else code)
    for altered in mutations(code):
        try:
            value, sample = inspect(altered.replace("___", q["answer"], 1) if kind == "fill" else altered)
        except Exception:
            continue
        if len(value) > 400 or not value:
            continue
        if kind in {"write","output"} and value in seen:
            continue
        if kind in {"fill","order"} and (value == original_response or value in seen):
            continue
        proof = f"Con estos datos, la salida es {value}."
        if sample:
            proof += f" Últimos valores observables: {sample}."
        if kind == "fill":
            next_q = {"type":"fill", "prompt":f"Completa el hueco para obtener esta salida: {value}",
                      "code":altered, "answer":q["answer"], "accepted":q["accepted"], "solutionOutput":value}
        elif kind == "order":
            blocks = []
            lines = altered.split("\n")
            for block in q["lines"]:
                size = len(block.split("\n"))
                blocks.append("\n".join(lines[:size]))
                lines = lines[size:]
            next_q = {"type":"order", "prompt":f"Ordena los bloques para obtener esta salida: {value}",
                      "answer":altered, "lines":blocks}
        elif kind == "output":
            next_q = variant_choices(altered, value, [q["answer"]], distractors, kind)
        else:
            next_q = {"type":"write", "prompt":"¿Qué imprime el programa con estos datos?", "code":altered, "answer":value}
        output.append(dict(next_q, explanation=proof))
        seen.add(value)
        if len(output) == 2:
            break
    return output


def words(text):
    return set(re.findall(r"[a-záéíóú_][a-záéíóú_0-9]{2,}", text.lower())) - {
        "qué", "código", "este", "una", "para", "con", "los", "uno", "las", "por",
        "del", "que", "print", "cada", "solo",
    }


def transfer(q, sources, distractors, seen):
    request = words(q["prompt"] + " " + q["explanation"] + " " + q.get("code",""))
    pool = sorted(sources, key=lambda x: (
        -len(request & words(x["case"] + " " + x["explanation"])),
        abs(x["rank"] - max(9,q["rank"])),
    ))
    for trace in pool:
        if trace["type"] not in {"write","output"} or trace["id"] == q["id"]:
            continue
        for code in mutations(trace["code"]):
            if code in seen:
                continue
            try:
                answer, sample = inspect(code)
            except Exception:
                continue
            if not answer or len(answer) > 250 or answer == trace["answer"]:
                continue
            kind = q["type"]
            if kind in {"choice", "debug", "output"}:
                entry = variant_choices(code, answer, [trace["answer"]], distractors, "output")
            elif kind == "fill":
                setup, last = code.rsplit("\n",1)
                expr = last[6:-1]
                entry = dict(type="fill", prompt=f"Completa el hueco para obtener esta salida: {answer}",
                             code=setup + "\nprint(___)", answer=expr, accepted=[expr], solutionOutput=answer)
            elif kind == "order":
                statements = ast.parse(code).body
                if len(statements) < 3:
                    continue
                lines = code.splitlines()
                boundaries = [statements[-2].lineno-1, statements[-1].lineno-1]
                a, b = boundaries
                blocks = ["\n".join(t) for t in (lines[:a], lines[a:b], lines[b:])]
                entry = dict(type="order", prompt=f"Ordena los bloques para obtener esta salida: {answer}",
                             answer=code, lines=blocks)
            else:
                entry = dict(type="write", prompt="¿Qué imprime el programa con estos datos?", code=code, answer=answer)
            if entry.get("code",entry["answer"]) in seen:
                continue
            explanation = trace["explanation"] if trace["answer"] == answer else f"Últimos valores observables: {sample}."
            return dict(entry, case=trace["case"], traced=True, explanation=explanation if sample else f"Con estos datos se obtiene {answer}.")
    raise ValueError(f"No hay variante para {q['id']}")


def attach_variants(modules, distractors):
    for chapter in modules:
        for lesson in chapter["lessons"]:
            sources = lesson["questions"][8:]
            for q in lesson["questions"]:
                variants = direct(q, distractors)
                seen = {q.get("code",q["answer"]), *(v.get("code",v["answer"]) for v in variants)}
                while len(variants) < 2:
                    alternative = transfer(q, sources, distractors, seen)
                    variants.append(alternative)
                    seen.add(alternative.get("code",alternative["answer"]))
                q["variants"] = variants
