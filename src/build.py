import base64
import contextlib
import io
import json
from pathlib import Path
from argparse import ArgumentParser
from shutil import copyfile
from escaleras import distractors as trace_distractors, extend_bank
from laboratorios import extend_lesson, labs
from trazas import add_diagnostics
from recuperacion import attach_protocol


ROOT = Path(__file__).resolve().parent
OUTPUTS = ROOT.parent / "outputs"
WEB_ASSETS = (
    "app.webmanifest", "icons/apple-touch-icon.png", "icons/icon-192.png", "icons/icon-512.png",
)


def write_web_version(html, target):
    links = (
        '  <link rel="manifest" href="./app.webmanifest">\n'
        '  <link rel="apple-touch-icon" sizes="180x180" href="./icons/apple-touch-icon.png">\n'
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(html.replace("</head>", links + "</head>", 1), encoding="utf-8")
    for name in WEB_ASSETS:
        asset = target.parent / name
        asset.parent.mkdir(parents=True, exist_ok=True)
        copyfile(ROOT / name, asset)


def unfold(text):
    return text.replace("↵", "\n")


def run_example(code):
    with contextlib.redirect_stdout(io.StringIO()) as stdout:
        exec(compile(code, "<ejemplo del banco>", "exec"), {})
    return stdout.getvalue().strip()


def read_bank():
    modules = []
    for line_number, raw in enumerate((ROOT / "banco.txt").read_text(encoding="utf-8").splitlines(), 1):
        if not raw or raw.startswith("#"):
            continue
        kind, *fields = raw.split(" ~~ ")
        try:
            if kind == "C":
                title, desc, icon, pages = fields
                chapter = {"title": title, "description": desc, "icon": icon, "pages": pages, "lessons": []}
                modules.append(chapter)
                continue
            if kind == "L":
                title, pages, overview, tip, example = fields
                lesson = {"title": title, "pages": pages, "overview": overview, "tip": tip, "example": unfold(example), "questions": []}
                chapter["lessons"].append(lesson)
                if example != "-":
                    run_example(lesson["example"])
                continue
            if kind in {"P", "R"}:
                code, *distractors, explanation = fields
                code = unfold(code)
                result = run_example(code)
                assert result
                q = {"type": "output" if kind == "P" else "write", "prompt": "¿Qué imprime este código?", "code": code,
                     "answer": result, "options": [result, *map(unfold, distractors)], "explanation": explanation}
            elif kind in {"M", "D"}:
                prompt, code, answer, *distractors, explanation = fields
                q = {"type": "debug" if kind == "D" else "choice", "prompt": prompt, "code": "" if code == "-" else unfold(code),
                     "answer": unfold(answer), "options": list(map(unfold, [answer, *distractors])), "explanation": explanation}
            elif kind == "F":
                prompt, code, answer, explanation = fields
                answers = answer.split(" /OR/ ")
                code = unfold(code)
                assert code.count("___") == 1
                for value in answers:
                    run_example(code.replace("___", value, 1))
                q = {"type": "fill", "prompt": prompt, "code": code, "answer": answers[0], "accepted": answers, "explanation": explanation}
            elif kind == "O":
                prompt, explanation, *lines = fields
                assert len(lines) >= 3 and len(set(lines)) == len(lines)
                lines = [unfold(part).replace("⇥", "    ") for part in lines]
                code = "\n".join(lines)
                run_example(code)
                q = {"type": "order", "prompt": prompt, "answer": code, "lines": lines, "explanation": explanation}
            else:
                raise ValueError(f"Tipo desconocido {kind}")
            options = q.get("options", [])
            if q["type"] in {"choice", "debug", "output"}:
                assert len(options) == 4 and len(set(options)) == 4, options
            q["id"] = f'{len(modules)}.{len(chapter["lessons"])}.{len(lesson["questions"]) + 1}'
            lesson["questions"].append(q)
        except Exception as error:
            raise RuntimeError(f"Línea {line_number} del banco: {raw}") from error
    for chapter in modules:
        assert len(chapter["lessons"]) == 3, chapter["title"]
        for lesson in chapter["lessons"]:
            assert len(lesson["questions"]) == 8, (lesson["title"], len(lesson["questions"]))
    extend_bank(modules, run_example)
    projects = labs()
    for m, chapter in enumerate(modules, 1):
        for n, lesson in enumerate(chapter["lessons"], 1):
            key = f"{m}.{n}"
            lesson["questions"] = extend_lesson(key,lesson["questions"],projects[key],trace_distractors)
    attach_protocol(modules,trace_distractors)
    add_diagnostics(modules)
    return modules


if __name__ == "__main__":
    args = ArgumentParser(description="Construye la aplicación estática BioPy Lab.")
    args.add_argument("--output",default=OUTPUTS / "BioPy Lab.html",type=Path)
    args.add_argument("--web",action="store_true",help="Incluye el manifiesto y los iconos para la web.")
    options = args.parse_args()
    bank = read_bank()
    payload = json.dumps(bank, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    img = base64.b64encode((ROOT / "helix.webp").read_bytes()).decode("ascii")
    html = (ROOT / "app.html").read_text(encoding="utf-8")
    for name, value in {
        "STYLESHEET": (ROOT / "styles.css").read_text(encoding="utf-8"),
        "THEME_SCRIPT": (ROOT / "theme.js").read_text(encoding="utf-8"),
        "FAVICON": base64.b64encode((ROOT / "icons/favicon-32.png").read_bytes()).decode("ascii"),
        "HERO_IMAGE": img,
        "COURSE_DATA": payload,
        "APP_SCRIPT": (ROOT / "app.js").read_text(encoding="utf-8"),
    }.items():
        assert f"%%{name}%%" in html
        html = html.replace(f"%%{name}%%", value)
    target = options.output
    if options.web:
        write_web_version(html,target)
    else:
        target.parent.mkdir(exist_ok=True,parents=True)
        target.write_text(html, encoding="utf-8")
    print(f"{len(bank)} módulos, {sum(len(m['lessons']) for m in bank)} lecciones, {sum(len(l['questions']) for m in bank for l in m['lessons'])} retos. {target.stat().st_size:,} bytes.")
