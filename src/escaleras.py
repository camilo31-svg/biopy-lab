"""Construye retos acumulativos y verifica las salidas con Python."""
import ast
from pathlib import Path
from variantes import attach_variants


ROOT = Path(__file__).resolve().parent
BLOCK_SIZES = (5, 5, 6, 6)


def difficulty(question):
    kind, code = question["type"], question.get("code", "")
    if kind == "order":
        code = question["answer"]
    try:
        tree = ast.parse(code)
        weight = sum(isinstance(node, (ast.stmt, ast.Call, ast.BinOp, ast.Compare, ast.Subscript))
                     for node in ast.walk(tree))
    except SyntaxError:
        weight = len(code.splitlines()) * 2
    format_weight = {"choice": 0, "output": 1, "fill": 2, "debug": 3, "write": 5, "order": 7}
    return weight + format_weight[kind]


def distractors(value, earlier):
    """Deriva distractores de estados anteriores o errores de lectura habituales."""
    candidates = list(reversed(earlier))
    try:
        parsed = ast.literal_eval(value)
    except (ValueError, SyntaxError):
        parsed = value
    if type(parsed) is bool:
        candidates.extend((str(not parsed), str(int(parsed)), "None"))
    elif type(parsed) in (int, float):
        candidates.extend(map(str, (parsed - 1, parsed + 1, 0, parsed * 2)))
    elif isinstance(parsed, (list, tuple)):
        candidates.extend(map(str, (parsed[::-1], parsed[:-1], len(parsed), parsed[1:], parsed + parsed)))
    elif isinstance(parsed, dict):
        candidates.extend(map(str, (list(parsed), list(parsed.values()), len(parsed), {})))
    else:
        candidates.extend((value.swapcase(), value[::-1], value.strip()[:-1], repr(value)))
    candidates.extend(("None", "0", "[]", "No imprime nada"))
    return list(dict.fromkeys(s for s in candidates if s.strip() and s != value))[:3]


def traces(run_example):
    lessons = {}
    for lineno, raw in enumerate((ROOT / "escaleras.txt").read_text(encoding="utf-8").splitlines(), 1):
        if not raw or raw.startswith("#"):
            continue
        fields = raw.split(" ~~ ")
        try:
            if fields[0] == "@":
                key, = fields[1:]
                assert key not in lessons
                cases = lessons[key] = []
            elif fields[0] == "S":
                title, code = fields[1:]
                lines = code.replace("↵", "\n").replace("⇥", "    ")
                case = []
                cases.append(case)
            else:
                marker, new, expression, reason = fields
                assert marker in {"T", "P", "F"}
                assert new and new != "-", "Cada reto incorpora operaciones nuevas"
                lines += "\n" + new.replace("↵", "\n").replace("⇥", "    ")
                parts = lines + "\nprint(" + expression + ")"
                if marker == "F":
                    template, token = expression.split(" => ")
                    parts = lines + "\n" + template
                answer = run_example(parts.replace("___", token) if marker == "F" else parts)
                assert answer and len(answer) < 280, answer
                step = len(case)
                rank = 9 + sum(BLOCK_SIZES[:len(cases) - 1]) + step
                entry = {"type": "write", "prompt": "¿Qué imprime el programa?", "code": parts,
                         "answer": answer, "explanation": reason, "case": title, "rank": rank, "traced": True}
                if marker == "P":
                    entry.update(type="output", options=[answer, *distractors(answer, [q["answer"] for q in case])])
                elif marker == "F":
                    assert parts.count("___") == 1
                    entry.update(type="fill", prompt=f"Completa el hueco para obtener esta salida: {answer}",
                                 code=parts, answer=token, accepted=[token], solutionOutput=answer)
                case.append(entry)
        except Exception as exc:
            raise RuntimeError(f"Escalera {lineno}: {raw}") from exc
    for key, cases in lessons.items():
        assert tuple(map(len, cases)) == BLOCK_SIZES, (key, tuple(map(len,cases)))
        for case in cases:
            assert all(len(q["code"].splitlines()) > len(p["code"].splitlines()) for p, q in zip(case, case[1:])), key
        lessons[key] = [q for case in cases for q in case]
    return lessons


def extend_bank(modules, run_example):
    extras = traces(run_example)
    assert len(extras) == 33
    for m, chapter in enumerate(modules, 1):
        for n, lesson in enumerate(chapter["lessons"], 1):
            key = f"{m}.{n}"
            base = lesson["questions"]
            if key == "1.1":
                base = base[:1] + sorted(base[1:], key=difficulty)
            else:
                base = sorted(base, key=difficulty)
            for rank, q in enumerate(base, 1):
                q["rank"] = rank
            for q in extras[key]:
                q["id"] = f'{key}.{q["rank"]}'
            lesson["questions"] = [*base, *extras[key]]
            assert sorted(q["rank"] for q in lesson["questions"]) == list(range(1, 31))
    attach_variants(modules, distractors)
