#!/usr/bin/env python3
"""Fusiona la rama de producción en la de desarrollo tras un hotfix.

Uso (dentro del repo, con el árbol limpio y la rama de trabajo recién creada
desde la de desarrollo):

    backmerge.py origin/main

Solo trabaja en local: no publica nada. Termina con uno de estos códigos:

    0  fusión lista, con el commit hecho
    3  no hay nada que llevar
    4  hace falta una persona; no se deja nada a medias

Resuelve por su cuenta dos conflictos, los que salen en todos los hotfixes:

- VERSION en el Makefile: se conserva la de desarrollo.
- CHANGELOG.md: se mezcla sección a sección (`## [X.Y.Z]`).

Con cualquier otro conflicto se detiene.
"""

import re
import subprocess
import sys
import tempfile
from pathlib import Path

LISTO, NADA, AYUDA = 0, 3, 4
VERSION = re.compile(r"^(VERSION\s*:?=\s*)(\d+\.\d+\.\d+)[ \t]*$", re.M)
SECCION = re.compile(r"^## \[([^\]]+)\]", re.M)


class Ayuda(Exception):
    """Hay algo que debe decidir una persona."""


def git(*args, check=True):
    r = subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8")
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip() or r.stdout.strip()}")
    return r


def contenido(ref, ruta):
    """Texto de un fichero en un commit, o None si no existe."""
    r = git("show", f"{ref}:{ruta}", check=False)
    return r.stdout if r.returncode == 0 else None


def version(texto):
    m = VERSION.search(texto or "")
    return tuple(int(n) for n in m[2].split(".")) if m else None


def mezclar_makefile(base, nuestro, suyo):
    """Mezcla el Makefile como si la versión no hubiera cambiado en ningún lado."""
    if None in (base, nuestro, suyo) or not version(nuestro):
        raise Ayuda("Makefile: falta en alguna rama o no tiene VERSION.")
    linea = VERSION.search(nuestro)[0]
    with tempfile.TemporaryDirectory() as d:
        rutas = []
        for nombre, texto in (("nuestro", nuestro), ("base", base), ("suyo", suyo)):
            ruta = Path(d, nombre)
            ruta.write_text(VERSION.sub(lambda _: linea, texto, count=1), encoding="utf-8")
            rutas.append(str(ruta))
        r = git("merge-file", "-p", *rutas, check=False)
    if r.returncode:
        raise Ayuda("Makefile: hay cambios distintos además de la versión.")
    return r.stdout


def secciones(texto):
    """[(nombre, texto)] en orden. La primera, con nombre '', es la cabecera."""
    cortes = [(m[1], m.start()) for m in SECCION.finditer(texto)]
    partes = [("", texto[: cortes[0][1]] if cortes else texto)]
    for i, (nombre, inicio) in enumerate(cortes):
        fin = cortes[i + 1][1] if i + 1 < len(cortes) else len(texto)
        partes.append((nombre, texto[inicio:fin]))
    nombres = [n for n, _ in partes]
    if len(set(nombres)) != len(nombres):
        raise Ayuda("CHANGELOG.md: hay una versión repetida.")
    return partes


def _numero(nombre):
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", nombre)
    return tuple(map(int, m.groups())) if m else None


def mezclar_changelog(base, nuestro, suyo):
    """Conserva el de desarrollo y le añade lo que solo está en producción."""
    if None in (nuestro, suyo):
        raise Ayuda("CHANGELOG.md: falta en alguna rama.")
    # Sin base, el fichero se creó por separado en las dos ramas.
    antes = dict(secciones(base)) if base is not None else {}
    aqui, alli = secciones(nuestro), secciones(suyo)
    orden = [n for n, _ in alli]
    alli = dict(alli)
    limpio = lambda t: t.strip() if t is not None else None

    # Secciones que ya existen en desarrollo: solo se tocan si cambiaron allí y no aquí.
    resultado = []
    for nombre, texto in aqui:
        b, s = limpio(antes.get(nombre)), limpio(alli.get(nombre))
        if s != b and s != limpio(texto):
            if s is None or limpio(texto) != b:
                raise Ayuda(f"CHANGELOG.md: la sección «{nombre or 'cabecera'}» cambió en las dos ramas.")
            texto = alli[nombre]
        resultado.append((nombre, texto))

    # Secciones nuevas: van junto a la versión anterior, en el mismo lado que en producción.
    nombres = {n for n, _ in aqui}
    nuevas = [n for n in orden if n not in nombres]
    for n in nuevas:
        if n in antes:
            raise Ayuda(f"CHANGELOG.md: la sección «{n}» se quitó en desarrollo.")
        if _numero(n) is None:
            raise Ayuda(f"CHANGELOG.md: «{n}» no es una versión y solo está en producción.")
    for nombre in sorted(nuevas, key=_numero):
        i = orden.index(nombre)
        presentes = [n for n, _ in resultado]
        for vecina, salto in ((orden[i - 1], 1), (orden[i + 1] if i + 1 < len(orden) else "", 0)):
            if vecina in presentes and _numero(vecina) and _numero(vecina) < _numero(nombre):
                resultado.insert(presentes.index(vecina) + salto, (nombre, alli[nombre]))
                break
        else:
            raise Ayuda(f"CHANGELOG.md: no está claro dónde va la sección «{nombre}».")
    return "\n\n".join(t.strip("\n") for _, t in resultado if t.strip()) + "\n"


MEZCLAS = {"Makefile": mezclar_makefile, "CHANGELOG.md": mezclar_changelog}


def fusionar(origen):
    if git("status", "--porcelain", "--untracked-files=no").stdout.strip():
        raise RuntimeError("el árbol de trabajo tiene cambios")
    if git("merge-base", "--is-ancestor", origen, "HEAD", check=False).returncode == 0:
        return NADA, "Desarrollo ya tiene todo lo de producción."
    bases = git("merge-base", "--all", "HEAD", origen, check=False).stdout.split()
    if len(bases) != 1:
        raise Ayuda("Las ramas no tienen un único punto común.")
    base = bases[0]

    fusion = git("merge", "--no-ff", "--no-commit", origen, check=False)
    conflictos = git("diff", "--name-only", "--diff-filter=U", "-z").stdout.split("\0")[:-1]
    if fusion.returncode and not conflictos:
        raise RuntimeError(fusion.stderr.strip() or fusion.stdout.strip())
    otros = [c for c in conflictos if c not in MEZCLAS]
    if otros:
        raise Ayuda("Conflictos que no sé resolver:\n" + "\n".join(f"- `{c}`" for c in otros))

    # El Makefile se rehace siempre: sin conflicto, Git se quedaría con la versión
    # de producción.
    rehacer = set(conflictos)
    if version(contenido("HEAD", "Makefile")) and version(contenido(origen, "Makefile")):
        rehacer.add("Makefile")
    for ruta in sorted(rehacer):
        texto = MEZCLAS[ruta](*(contenido(r, ruta) for r in (base, "HEAD", origen)))
        Path(ruta).write_text(texto, encoding="utf-8")
        git("add", "--", ruta)

    # Una release que viene de staging deja commits de fusión, pero ningún cambio.
    if git("write-tree").stdout == git("rev-parse", "HEAD^{tree}").stdout:
        return NADA, "Producción no tiene cambios que falten en desarrollo."

    aqui, alli = version(contenido("HEAD", "Makefile")), version(contenido(origen, "Makefile"))
    if aqui and alli and aqui <= alli:
        n = lambda v: ".".join(map(str, v))
        raise Ayuda(f"La versión de desarrollo ({n(aqui)}) no es mayor que la de producción ({n(alli)}): hay que subirla.")

    etiqueta = f" {'.'.join(map(str, alli))}" if alli else ""
    git("commit", "--no-verify", "-m", f"chore: back merge de producción{etiqueta} a desarrollo")
    resueltos = ", ".join(f"`{c}`" for c in conflictos) or "ninguno"
    return LISTO, f"Conflictos resueltos: {resueltos}."


def main():
    if len(sys.argv) != 2 or sys.argv[1].startswith("-"):
        print(__doc__, file=sys.stderr)
        return 2
    try:
        codigo, mensaje = fusionar(sys.argv[1])
    except Ayuda as e:
        codigo, mensaje = AYUDA, str(e)
    if codigo != LISTO and git("rev-parse", "-q", "--verify", "MERGE_HEAD", check=False).returncode == 0:
        git("reset", "--hard", "HEAD")
    print(mensaje)
    return codigo


if __name__ == "__main__":
    sys.exit(main())
