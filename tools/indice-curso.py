#!/usr/bin/env python3
"""Genera los archivos derivados de las notas del curso (ver cursos/notas/CONVENCIONES.md).

  python3 tools/indice-curso.py              índice de búsqueda y página de erratas
  python3 tools/indice-curso.py --pdf 4      además, el PDF de la unidad 4 (se pueden dar varias)
  python3 tools/indice-curso.py --pdf todas  además, los PDF de todas las unidades
  python3 tools/indice-curso.py --revisar    no escribe nada; sale con código 1 si algo está desactualizado

Archivos que produce (no se editan a mano):
  cursos/notas/indice.json                  índice para el buscador (notas y ejercicios de práctica), los
                                            enlaces a enunciados y el índice de enunciados de la página del curso
  cursos/topologia-algebraica-erratas.html  todas las «Observaciones y erratas del video»
  cursos/notas/unidades/unidad-N.tex y .pdf las notas de la unidad N en un solo documento

`nueva-nota.py enganchar` lo ejecuta solo (con --pdf de la unidad de la nota).
"""
import glob, html, json, os, re, shutil, subprocess, sys
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CURSOS = os.path.join(ROOT, "cursos")
NOTAS = os.path.join(CURSOS, "notas")
PAGINA = os.path.join(CURSOS, "topologia-algebraica.html")
INDICE = os.path.join(NOTAS, "indice.json")
ERRATAS = os.path.join(CURSOS, "topologia-algebraica-erratas.html")
UNIDADES = os.path.join(NOTAS, "unidades")

# Bloques que se indexan. La página numera los mismos elementos, en el mismo orden,
# para poder saltar a ellos: p, li, h4, figcaption, div.def y div.thm que no estén dentro de otro de ellos.
SEL = {"p", "li", "h4", "figcaption", "div"}
VACIAS = {"br", "img", "hr", "input", "meta", "link", "wbr", "source", "col", "area", "base", "embed", "param", "track"}
TIPOS = {"Definición": "defn", "Proposición": "prop", "Teorema": "teo", "Lema": "lema", "Corolario": "cor"}


def leer(p):
    with open(p, encoding="utf8") as f:
        return f.read()


def escribir(p, s):
    with open(p, "w", encoding="utf8") as f:
        f.write(s)


def temario():
    C = json.loads(re.search(r"^const C=(\{.*\});$", leer(PAGINA), re.M).group(1))
    temas = []
    for ui, un in enumerate(C["units"], 1):
        for ii, it in enumerate(un["items"], 1):
            nbs = [it["nb"]] if isinstance(it.get("nb"), dict) else list(it.get("nb", []))
            temas.append({"no": "%d.%d" % (ui, ii), "t": it["t"], "u": ui, "nv": len(it["videos"]),
                          "videos": it["videos"],
                          "notas": [{"v": nb.get("video", 1), "slug": os.path.basename(nb["src"])[:-5]} for nb in nbs]})
    return C, temas


class Bloques(HTMLParser):
    """Separa un fragmento de notas en bloques (ver SEL) con su texto, conservando las fórmulas."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.pila, self.bloques, self.cap, self.n = [], [], None, 0
        self.en_erratas = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        clase = a.get("class", "") or ""
        if tag in VACIAS:
            if self.cap is not None and tag == "br":
                self.cap["txt"].append(" ")
            return
        seleccionado = tag in SEL and (tag != "div" or clase in ("def", "thm"))
        if seleccionado and self.cap is None:
            tipo = {"h4": "h", "figcaption": "f", "div": "e"}.get(tag, "p")
            if tag == "li" and any(t == "div" and c == "erratas" for t, c in self.pila):
                tipo = "x"
            self.cap = {"k": self.n, "tipo": tipo, "tag": tag, "nivel": len(self.pila), "txt": [], "b": None,
                        "href": None, "omitir": "nbsrc" in clase, "en_b": False}
            self.n += 1
        if self.cap is not None:
            if tag == "b" and self.cap["b"] is None:
                self.cap["en_b"] = True
                self.cap["b"] = []
            if tag == "a" and self.cap["href"] is None:
                self.cap["href"] = a.get("href")
        self.pila.append((tag, clase))

    def handle_startendtag(self, tag, attrs):
        if self.cap is not None and tag == "br":
            self.cap["txt"].append(" ")

    def handle_endtag(self, tag):
        if tag in VACIAS:
            return
        while self.pila:
            t, _ = self.pila.pop()
            if self.cap is not None:
                if t == "b":
                    self.cap["en_b"] = False
                if len(self.pila) == self.cap["nivel"]:
                    self.cerrar()
            if t == tag:
                break

    def handle_data(self, d):
        if self.cap is not None:
            self.cap["txt"].append(d)
            if self.cap["en_b"]:
                self.cap["b"].append(d)

    def cerrar(self):
        c, self.cap = self.cap, None
        if c["omitir"]:
            return
        c["txt"] = re.sub(r"\s+", " ", "".join(c["txt"])).strip()
        c["b"] = re.sub(r"\s+", " ", "".join(c["b"])).strip() if c["b"] is not None else None
        if c["txt"]:
            self.bloques.append(c)


def bloques_de(slug):
    s = re.sub(r"<!--.*?-->", "", leer(os.path.join(NOTAS, slug + ".html")), flags=re.S)
    p = Bloques()
    p.feed(s)
    p.close()
    return p.bloques


def generar_indice(temas):
    B, E, X = [], [], []
    for ti, t in enumerate(temas):
        for nota in sorted(t["notas"], key=lambda n: n["v"]):
            v, slug = nota["v"], nota["slug"]
            for b in bloques_de(slug):
                if b["tipo"] == "x":
                    m = re.search(r"[?&]t=(\d+)", b["href"] or "")
                    marca = b["b"] or ""
                    txt = b["txt"]
                    mm = re.match(r"(\d+:\d\d)\s*(.*)", txt)
                    if mm:
                        marca, txt = mm.group(1), mm.group(2)
                    X.append({"tema": ti, "v": v, "k": b["k"], "t": marca, "s": int(m.group(1)) if m else 0,
                              "url": b["href"], "txt": txt})
                B.append([ti, v, b["k"], b["tipo"], b["txt"]])
                if b["tipo"] == "e" and b["b"]:
                    m = re.match(r"(Definición|Proposición|Teorema|Lema|Corolario) (\d+)\.(\d+)\s*(?:\((.*)\))?\s*\.?$", b["b"])
                    if m:
                        resto = b["txt"][len(b["b"]):].strip() if b["txt"].startswith(b["b"]) else b["txt"]
                        E.append({"id": "%s-%s-%s" % (TIPOS[m.group(1)], m.group(2), m.group(3)), "tipo": m.group(1),
                                  "num": "%s.%s" % (m.group(2), m.group(3)), "nombre": m.group(4) or "",
                                  "tema": ti, "v": v, "k": b["k"], "txt": resto[:240]})
    # Ejercicios de práctica (cursos/ejercicios/unidad-N.html, generados por tools/ejercicios.py)
    J = []
    for f in sorted(glob.glob(os.path.join(CURSOS, "ejercicios", "unidad-*.html"))):
        u = int(re.search(r"unidad-(\d+)\.html$", f).group(1))
        for m in re.finditer(r'<div class="ej" id="ej-\d+-(\d+)">(.*?)</div>\n', leer(f), re.S):
            cuerpo = re.sub(r"<figure>.*?</figure>", " ", m.group(2), flags=re.S)
            txt = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", cuerpo))).strip()
            txt = re.sub(r"^Ejercicio \d+\.\s*", "", txt)
            J.append([u, int(m.group(1)), txt])
    T = [{"no": t["no"], "t": t["t"], "u": t["u"], "nv": t["nv"], "notas": [[n["v"], n["slug"]] for n in sorted(t["notas"], key=lambda n: n["v"])]} for t in temas]
    datos = {"temas": T, "bloques": B, "enunciados": E, "erratas": X, "ejercicios": J}
    return json.dumps(datos, ensure_ascii=False, separators=(",", ":")) + "\n", datos


def generar_erratas(C, temas, datos):
    filas = []
    for ui, un in enumerate(C["units"], 1):
        items = [x for x in datos["erratas"] if temas[x["tema"]]["u"] == ui]
        if not items:
            continue
        lis = []
        for x in items:
            t = temas[x["tema"]]
            vid = " · Video %d" % x["v"] if t["nv"] > 1 else ""
            lis.append('<li><div class="w"><a href="topologia-algebraica-curso.html#%s/%d/b%d">%s %s%s</a>'
                       ' <a class="tm" href="%s" target="_blank" rel="noopener">%s ↗</a></div><p>%s</p></li>'
                       % (t["no"], x["v"], x["k"], t["no"], html.escape(t["t"]), vid, html.escape(x["url"] or "", quote=True),
                          html.escape(x["t"]), html.escape(x["txt"])))
        filas.append('<section><h2><span>Unidad %d</span>%s</h2><ol>%s</ol></section>' % (ui, html.escape(un["name"]), "\n".join(lis)))
    n = len(datos["erratas"])
    cuerpo = "\n".join(filas) if filas else "<p>Por ahora no hay erratas registradas.</p>"
    return PLANTILLA_ERRATAS.replace("@N@", str(n)).replace("@CUERPO@", cuerpo)


PLANTILLA_ERRATAS = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Erratas de los videos · Topología algebraica</title>
<meta name="description" content="Observaciones y erratas de los videos del curso de introducción a la topología algebraica, con el minuto exacto de cada una.">
<link rel="canonical" href="https://luisjorgesanchezsaldana.github.io/cursos/topologia-algebraica-erratas.html">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Spectral:ital,wght@0,400;0,600;1,400&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap">
<link rel="icon" href="../assets/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css">
<!-- Archivo generado por tools/indice-curso.py a partir de las notas; no editar a mano. -->
<style>
:root{--bg:#f5f6f8;--surface:#fff;--fg:#17202b;--muted:#5b6675;--line:#d9dee6;--accent:#2c4a9a;--accent-soft:#e6ebf7;
  --display:"Spectral",Georgia,serif;--body:"IBM Plex Sans",system-ui,sans-serif;--mono:"IBM Plex Mono",ui-monospace,monospace}
@media (prefers-color-scheme:dark){:root{--bg:#0f141b;--surface:#161d26;--fg:#e3e8ef;--muted:#9aa5b4;--line:#2a3441;--accent:#93acf0;--accent-soft:#1e2a44;color-scheme:dark}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.6 var(--body)}
a{color:var(--accent);text-underline-offset:2px}
.wrap{max-width:820px;margin:0 auto;padding:0 max(16px,env(safe-area-inset-left,0px))}
.top{background:var(--surface);border-bottom:1px solid var(--line)}.top .wrap{padding-block:12px}
.top a{font-family:var(--display);font-weight:600;color:var(--fg);text-decoration:none}
h1{font:600 clamp(28px,4.4vw,40px)/1.15 var(--display);margin:36px 0 10px}
.lead{color:var(--muted);max-width:62ch;margin:0 0 28px}
h2{font:600 22px/1.25 var(--display);margin:34px 0 10px;padding-bottom:8px;border-bottom:2px solid var(--fg);display:flex;gap:12px;align-items:baseline}
h2 span{font:500 13px var(--mono);color:var(--muted)}
ol{list-style:none;margin:0;padding:0}
li{padding:14px 0;border-bottom:1px solid var(--line)}
.w{display:flex;flex-wrap:wrap;gap:6px 14px;align-items:baseline;font-weight:500}
.w a:first-child{color:var(--fg);text-decoration:none}.w a:first-child:hover{color:var(--accent)}
.tm{font:500 13px var(--mono)}
li p{margin:6px 0 0;color:var(--fg)}
.katex-display{overflow-x:auto;overflow-y:hidden}
footer{border-top:1px solid var(--line);margin-top:48px;padding-block:22px;color:var(--muted);font-size:13px}
</style>
</head>
<body>
<div class="top"><div class="wrap"><a href="topologia-algebraica-curso.html">← Introducción a la topología algebraica</a></div></div>
<main class="wrap">
<h1>Observaciones y erratas de los videos</h1>
<p class="lead">Las @N@ observaciones y erratas señaladas en las notas del curso, en el orden del temario. El minuto lleva al momento exacto del video; el tema lleva a las notas correspondientes.</p>
@CUERPO@
</main>
<footer><div class="wrap">Luis Jorge Sánchez Saldaña · Facultad de Ciencias, UNAM. Esta página se genera a partir de las notas de cada video.</div></footer>
<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js"></script>
<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js"
  onload="renderMathInElement(document.querySelector('main'),{delimiters:[{left:'\\\\[',right:'\\\\]',display:true},{left:'\\\\(',right:'\\\\)',display:false}],throwOnError:false})"></script>
</body>
</html>
"""


# ---------- PDF por unidad ----------

def partes_tex(slug):
    t = leer(os.path.join(NOTAS, slug + ".tex"))
    vid = re.search(r"\\newcommand\{\\videoid\}\{([\w-]+)\}", t).group(1)
    uni = re.search(r"^\\unidad\{(\d+)\}\{(\d+)\}", t, re.M)
    titulo = re.search(r"\\title\{(.*)\}", t).group(1)
    pre = t[t.index("\\input{preambulo}") + len("\\input{preambulo}"):t.index("\\begin{document}")]
    extra = [l for l in pre.splitlines() if re.match(r"\s*\\(definecolor|colorlet|newcommand|DeclareMathOperator|tikzset)", l)]
    cuerpo = t[t.index("\\begin{document}") + len("\\begin{document}"):t.rindex("\\end{document}")]
    cuerpo = cuerpo.replace("\\maketitle", "", 1)
    cuerpo = re.sub(r"\\section\*", r"\\subsection*", cuerpo)
    return vid, (int(uni.group(1)), int(uni.group(2))), titulo, extra, cuerpo


def tex_unidad(C, temas, u):
    nombre = C["units"][u - 1]["name"]
    extras, partes = [], []
    for t in temas:
        if t["u"] != u:
            continue
        for n in sorted(t["notas"], key=lambda n: n["v"]):
            vid, (uu, nn), titulo, extra, cuerpo = partes_tex(n["slug"])
            for e in extra:
                if e not in extras:
                    extras.append(e)
            etiqueta = "%s\\quad %s%s" % (t["no"], titulo, " (Video %d)" % n["v"] if t["nv"] > 1 else "")
            partes.append("%% ---- %s ----\n\\clearpage\n\\renewcommand{\\videoid}{%s}\n\\unidad{%d}{%d}\n"
                          "\\phantomsection\\addcontentsline{toc}{section}{%s}\n"
                          "\\section*{%s}\n%s" % (n["slug"], vid, uu, nn, etiqueta, etiqueta, cuerpo.strip() + "\n"))
    if not partes:
        return None
    return ("%% Generado por tools/indice-curso.py a partir de las notas de la unidad %d; no editar a mano.\n"
            "\\documentclass[11pt]{article}\n\\newcommand{\\videoid}{}\n\\input{../preambulo}\n%s\n"
            "\\renewenvironment{erratas}{\\subsection*{Observaciones y erratas del video}\\begin{itemize}}{\\end{itemize}}\n"
            "\\title{Introducción a la topología algebraica\\\\[6pt]\\large Unidad %d. %s}\n"
            "\\author{Luis Jorge Sánchez Saldaña\\\\[2pt]\\small Facultad de Ciencias, UNAM}\n\\date{}\n"
            "\\begin{document}\n\\maketitle\n\\noindent\\small Notas de los videos de la unidad %d del curso, reunidas en un solo documento. "
            "Cada sección corresponde a un video; los minutos de las erratas enlazan al video correspondiente.\\normalsize\n"
            "\\tableofcontents\n\n%s\n\\end{document}\n"
            % (u, "\n".join(extras), u, nombre, u, "\n".join(partes)))


def compilar_unidad(u, tex):
    os.makedirs(UNIDADES, exist_ok=True)
    base = "unidad-%d" % u
    escribir(os.path.join(UNIDADES, base + ".tex"), tex)
    r = subprocess.run(["latexmk", "-lualatex", "-interaction=nonstopmode", "-halt-on-error", base + ".tex"],
                       cwd=UNIDADES, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("No compila %s.tex; revisar cursos/notas/unidades/%s.log" % (base, base))
    for ext in ("aux", "fdb_latexmk", "fls", "log", "out", "toc"):
        p = os.path.join(UNIDADES, base + "." + ext)
        if os.path.exists(p):
            os.remove(p)
    print("compilado cursos/notas/unidades/%s.pdf" % base)


def main():
    args = sys.argv[1:]
    revisar = "--revisar" in args
    C, temas = temario()
    js, datos = generar_indice(temas)
    er = generar_erratas(C, temas, datos)
    unidades = []
    if "--pdf" in args:
        resto = args[args.index("--pdf") + 1:]
        if resto and resto[0] == "todas":
            unidades = list(range(1, len(C["units"]) + 1))
        else:
            unidades = [int(x) for x in resto if x.isdigit()]
    if revisar:
        mal = []
        if not os.path.exists(INDICE) or leer(INDICE) != js:
            mal.append("cursos/notas/indice.json")
        if not os.path.exists(ERRATAS) or leer(ERRATAS) != er:
            mal.append("cursos/topologia-algebraica-erratas.html")
        for u in range(1, len(C["units"]) + 1):
            tex = tex_unidad(C, temas, u)
            p = os.path.join(UNIDADES, "unidad-%d" % u)
            if tex and (not os.path.exists(p + ".tex") or leer(p + ".tex") != tex or not os.path.exists(p + ".pdf")):
                mal.append("cursos/notas/unidades/unidad-%d (python3 tools/indice-curso.py --pdf %d)" % (u, u))
        for m in mal:
            print("desactualizado:", m)
        sys.exit(1 if mal else 0)
    escribir(INDICE, js)
    escribir(ERRATAS, er)
    print("escrito cursos/notas/indice.json (%d bloques, %d enunciados, %d erratas)" % (len(datos["bloques"]), len(datos["enunciados"]), len(datos["erratas"])))
    print("escrito cursos/topologia-algebraica-erratas.html")
    for u in unidades:
        tex = tex_unidad(C, temas, u)
        if tex:
            compilar_unidad(u, tex)


if __name__ == "__main__":
    main()
