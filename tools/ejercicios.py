#!/usr/bin/env python3
"""Ejercicios de práctica por unidad (cursos/ejercicios/unidad-N.tex).

  python3 tools/ejercicios.py            compila los PDF y genera los fragmentos HTML de todas las unidades
  python3 tools/ejercicios.py 3          solo la unidad 3
  python3 tools/ejercicios.py --revisar  no escribe nada; sale con código 1 si algún .html o .pdf está desactualizado

La fuente es el .tex (una sola vez); el .html que carga la página se genera a partir de él.
En el .tex se usan: \\tema{...} para los subtítulos, el entorno ejer con la fuente como argumento
opcional (\\begin{ejer}[Examen general 2024-1, problema 3]), itemize con \\item[(a)], fórmulas con $...$
y \\[...\\], \\emph{...}, ?` para ¿, y figuras entre las marcas
  % <figura nombre>  ...  % </figura>
con la versión TikZ en figuras/nombre.tikz y la SVG en figuras/nombre.svg.
"""
import glob, html, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EJ = os.path.join(ROOT, "cursos", "ejercicios")


def leer(p):
    with open(p, encoding="utf8") as f:
        return f.read()


def texto(s):
    """Convierte un trozo de LaTeX en HTML (fórmulas para KaTeX)."""
    partes = re.split(r"(\$[^$]+\$|\\\[.*?\\\])", s, flags=re.S)
    out = []
    for i, p in enumerate(partes):
        if i % 2:
            if p.startswith("$"):
                out.append("\\(" + html.escape(p[1:-1], quote=False) + "\\)")
            else:
                out.append(html.escape(p, quote=False))
            continue
        p = html.escape(p, quote=False)
        p = p.replace("?`", "¿").replace("--", "–").replace("~", "\u00a0")
        p = re.sub(r"\\emph\{([^{}]*)\}", r"<i>\1</i>", p)
        p = re.sub(r"\\textbf\{([^{}]*)\}", r"<b>\1</b>", p)
        p = p.replace("\\\\", "<br>")
        out.append(p)
    return re.sub(r"[ \t]*\n[ \t]*", "\n", "".join(out)).strip()


def cuerpo_html(cuerpo, u):
    n = 0
    figs = {}

    def figura(m):
        nombre = m.group(1)
        cap = re.search(r"\\small\s+(.*?)\s*\n", m.group(2))
        svg = leer(os.path.join(EJ, "figuras", nombre + ".svg")).strip()
        figs[nombre] = '<figure>%s<figcaption>%s</figcaption></figure>' % (svg, texto(cap.group(1)) if cap else "")
        return "\n\n@@FIG:%s@@\n\n" % nombre

    cuerpo = re.sub(r"(?m)^% <figura ([\w-]+)>\n(.*?)^% </figura>\n?", figura, cuerpo, flags=re.S)
    cuerpo = re.sub(r"(?m)^\s*%.*\n", "", cuerpo)

    def lista(m):
        items = re.split(r"\\item\[([^\]]*)\]", m.group(1))[1:]
        lis = "".join('<li><span class="lab">%s</span> %s</li>' % (html.escape(items[i]), texto(items[i + 1]))
                      for i in range(0, len(items), 2))
        listas.append('<ul class="inc">%s</ul>' % lis)
        return "\n\n@@UL%d@@\n\n" % (len(listas) - 1)

    listas = []
    cuerpo = re.sub(r"\\begin\{itemize\}(.*?)\\end\{itemize\}", lista, cuerpo, flags=re.S)

    def bloques(s):
        out = []
        for par in [x.strip() for x in re.split(r"\n\s*\n", s) if x.strip()]:
            m = re.fullmatch(r"@@UL(\d+)@@", par)
            f = re.fullmatch(r"@@FIG:([\w-]+)@@", par)
            if m:
                out.append(listas[int(m.group(1))])
            elif f:
                out.append(figs[f.group(1)])
            else:
                out.append("<p>%s</p>" % texto(par))
        return out

    res = []
    pos = 0
    patron = re.compile(r"\\tema\{([^}]*)\}|\\begin\{ejer\}(?:\[([^\]]*)\])?(.*?)\\end\{ejer\}", re.S)
    for m in patron.finditer(cuerpo):
        if m.group(1) is not None:
            res.append("<h4>%s</h4>" % texto(m.group(1)))
        else:
            n += 1
            bs = bloques(m.group(3))
            fuente = ' <span class="src">(%s)</span>' % texto(m.group(2)) if m.group(2) else ""
            if bs and bs[0].startswith("<p>"):
                bs[0] = "<p><b>Ejercicio %d.</b>%s %s" % (n, fuente, bs[0][3:])
            else:
                bs.insert(0, "<p><b>Ejercicio %d.</b>%s</p>" % (n, fuente))
            res.append('<div class="ej" id="ej-%d-%d">\n%s\n</div>' % (u, n, "\n".join(bs)))
    return "\n".join(res), n


def generar(u):
    tex = leer(os.path.join(EJ, "unidad-%d.tex" % u))
    cuerpo = tex[tex.index("\\portadaejercicios") + len("\\portadaejercicios"):tex.rindex("\\end{document}")]
    h, n = cuerpo_html(cuerpo, u)
    cab = ("<!-- Ejercicios de práctica de la unidad %d. Generado por tools/ejercicios.py a partir de unidad-%d.tex; no editar a mano. -->\n"
           '<p class="ejintro">Ejercicios de los exámenes generales de topología algebraica del Posgrado en Ciencias Matemáticas de la UNAM (2022-2 a 2026-2), agrupados por tema. Junto a cada ejercicio se indica el examen del que proviene. '
           '<span class="ejpdf"><a href="ejercicios/unidad-%d.pdf" download>Descargar en PDF</a>.</span></p>\n' % (u, u, u))
    return cab + h + "\n", n


def compilar(u):
    base = "unidad-%d" % u
    r = subprocess.run(["latexmk", "-lualatex", "-interaction=nonstopmode", "-halt-on-error", base + ".tex"],
                       cwd=EJ, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("No compila cursos/ejercicios/%s.tex (revisar %s.log)" % (base, base))
    for ext in ("aux", "fdb_latexmk", "fls", "log", "out"):
        p = os.path.join(EJ, base + "." + ext)
        if os.path.exists(p):
            os.remove(p)


PAGINA = os.path.join(ROOT, "cursos", "topologia-algebraica.html")


def pagina_con_ejercicios(cuentas):
    """Devuelve la página del curso con el campo "ej" de cada unidad al día (lo leen las dos vistas)."""
    import json
    s = leer(PAGINA)
    m = re.search(r"^const C=(\{.*\});$", s, re.M)
    C = json.loads(m.group(1))
    for ui, un in enumerate(C["units"], 1):
        if ui in cuentas:
            un["ej"] = {"src": "ejercicios/unidad-%d.html" % ui, "pdf": "ejercicios/unidad-%d.pdf" % ui, "n": cuentas[ui]}
        else:
            un.pop("ej", None)
    return s[:m.start(1)] + json.dumps(C, ensure_ascii=False) + s[m.end(1):]


def main():
    args = sys.argv[1:]
    us = sorted(int(re.search(r"unidad-(\d+)\.tex$", p).group(1)) for p in glob.glob(os.path.join(EJ, "unidad-*.tex")))
    pedidas = [int(a) for a in args if a.isdigit()] or us
    cuentas = {u: generar(u)[1] for u in us}
    if "--revisar" in args:
        mal = []
        if leer(PAGINA) != pagina_con_ejercicios(cuentas):
            mal.append("cursos/topologia-algebraica.html (campo ej de las unidades; python3 tools/ejercicios.py)")
        for u in us:
            h, _ = generar(u)
            p = os.path.join(EJ, "unidad-%d" % u)
            if not os.path.exists(p + ".html") or leer(p + ".html") != h or not os.path.exists(p + ".pdf"):
                mal.append("cursos/ejercicios/unidad-%d (python3 tools/ejercicios.py %d)" % (u, u))
        for m in mal:
            print("desactualizado:", m)
        sys.exit(1 if mal else 0)
    for u in pedidas:
        h, n = generar(u)
        with open(os.path.join(EJ, "unidad-%d.html" % u), "w", encoding="utf8") as f:
            f.write(h)
        compilar(u)
        print("unidad %d: %d ejercicios (unidad-%d.html y unidad-%d.pdf)" % (u, n, u, u))
    nueva = pagina_con_ejercicios(cuentas)  # se lee la página antes de abrirla para escribir
    with open(PAGINA, "w", encoding="utf8") as f:
        f.write(nueva)


if __name__ == "__main__":
    main()
