#!/usr/bin/env python3
"""Lee las pestañas publicadas del Google Sheet y genera beta/datos.js.

Si algo no cuadra (falta una columna, un ID repetido, un número mal escrito...),
termina con error y no toca nada: la web se queda como estaba.
Solo usa la biblioteca estándar de Python, y Node para cifrar (tools/cifrar.js).
"""
import csv, io, json, os, re, subprocess, sys, tempfile, unicodedata, urllib.request

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SALIDA = os.path.join(RAIZ, "beta", "datos.js")
CONFIG = os.path.join(RAIZ, "tools", "fuentes.json")

LANAS = {"ID": "id", "ID marca": "mid", "Marca": "m", "Línea": "sub", "Nombre": "n", "Composición": "f",
         "Fibras": "tags", "Gramos": "g", "Metros": "mt", "Grosor": "gr", "Agujas (mm)": "ag", "Muestra": "mu",
         "Ovillos jersey": "ov", "Precio (€)": "pr", "Cuidados": "care", "Certificaciones": "cl", "Origen": "or",
         "Ficha original": "url", "Notas públicas": "nt", "Etiquetas": "etq"}
MARCAS = {"ID": "id", "Nombre": "n", "Tipo": "t", "País": "p", "Web": "w", "Instagram": "ig",
          "Propietaria o grupo": "o", "Notas públicas": "nt"}
TIENDAS = {"ID": "id", "Nombre": "n", "Provincia": "p", "Municipio": "m", "Tipo": "t", "Dirección": "d",
           "Código postal": "cp", "Barrio": "b", "Instagram": "ig", "Talleres": "tal", "Independiente": "ind",
           "Web": "w", "Notas públicas": "nt", "Estado": "e"}
LISTAS, ENTEROS, DECIMALES = {"tags", "etq"}, {"g", "mt", "ov"}, {"pr"}
MINIMO = 0.8  # si desaparece más del 20 % de las filas, se para
errores = []


def norm(s):
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def orden(s):
    return re.sub(r"^\W+", "", norm(s))


def numero(texto, donde, entero):
    try:
        t = texto.replace("€", "").replace(" ", "").replace("\u00a0", "")
        if "," in t:
            t = t.replace(".", "").replace(",", ".")
        elif entero and re.fullmatch(r"\d{1,3}(\.\d{3})+", t):
            t = t.replace(".", "")
        v = float(t)
        if v <= 0 or (entero and v != int(v)):
            raise ValueError
        return int(v) if entero else v
    except ValueError:
        errores.append(f"{donde}: «{texto}» no es un número válido")


def leer(pestana, origen, columnas):
    if re.match(r"https?://", origen):
        if not origen.startswith("https://docs.google.com/spreadsheets/"):
            sys.exit(f"ERROR: el enlace de {pestana} no es de Google Sheets")
        with urllib.request.urlopen(origen, timeout=60) as r:
            texto = r.read().decode("utf-8-sig")
    else:
        with open(origen, encoding="utf-8-sig", newline="") as fh:
            texto = fh.read()
    filas = list(csv.reader(io.StringIO(texto, newline="")))
    cab = [c.strip() for c in filas[0]] if filas else []
    faltan = [c for c in ["Publicar", *columnas] if c not in cab]
    if faltan:
        sys.exit(f"ERROR: en la pestaña {pestana} faltan estas columnas: {', '.join(faltan)}")
    todas, vistos = [], set()
    for i, fila in enumerate(filas[1:], 2):
        d = {c: (fila[j].strip() if j < len(fila) else "") for j, c in enumerate(cab)}
        if not d["Nombre"]:
            if d["ID"]:
                errores.append(f"{pestana}, fila {i}: falta el nombre")
            continue
        donde = f"{pestana}, fila {i} ({d['Nombre']})"
        pub = norm(d["Publicar"])
        if pub not in ("si", "no", ""):
            errores.append(f"{donde}: en Publicar pon «sí» o «no»")
        x = {}
        for col, k in columnas.items():
            v = d[col]
            if k in LISTAS or (pestana == "Marcas" and k == "t"):
                x[k] = [p.strip() for p in v.split(",") if p.strip()]
            elif k in ENTEROS or k in DECIMALES:
                x[k] = numero(v, f"{donde}, {col}", k in ENTEROS) if v else None
            else:
                x[k] = v
        if not x["id"]:  # filas nuevas añadidas a mano: el ID sale del nombre
            base = " ".join([x.get("m", ""), x["n"]])
            x["id"] = "n-" + re.sub(r"[^a-z0-9]+", "-", norm(base)).strip("-")
        if x["id"] in vistos:
            errores.append(f"{donde}: el ID {x['id']} está repetido")
        vistos.add(x["id"])
        for k in ("url", "w"):
            if pestana != "Tiendas" and x.get(k) and not re.match(r"https?://\S+$", x[k]):
                errores.append(f"{donde}: el enlace «{x[k]}» tiene que empezar por http:// o https://")
        ver = d.get("Verificado", "")
        if ver:
            m = re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})", ver)
            if m:
                x["nt"] = (x["nt"] + f" Verificado {int(m[1]):02d}-{int(m[2]):02d}-{m[3]}.").strip()
            else:
                errores.append(f"{donde}: escribe la fecha de Verificado como 22-12-2026")
        x["_pub"] = pub == "si"
        x["_donde"] = donde
        todas.append(x)
    return todas


def construir(fuentes):
    marcas = leer("Marcas", fuentes["Marcas"], MARCAS)
    lanas = leer("Lanas", fuentes["Lanas"], LANAS)
    tiendas = leer("Tiendas", fuentes["Tiendas"], TIENDAS)
    por_id = {m["id"]: m for m in marcas}
    por_nombre = {norm(m["n"]): m for m in marcas}
    for h in lanas:
        marca = por_id.get(h["mid"]) if h["mid"] else por_nombre.get(norm(h["m"]))
        if not marca:
            errores.append(f"{h['_donde']}: la marca «{h['mid'] or h['m']}» no está en la pestaña Marcas")
            continue
        h["mid"], h["m"] = marca["id"], h["m"] or marca["n"]
        if h["_pub"] and marca["_pub"]:
            marca["c"] = marca.get("c", 0) + 1
        h["_pub"] = h["_pub"] and marca["_pub"]  # ocultar una marca oculta también sus lanas
    if errores:
        print("ERROR: no se ha cambiado nada en la web. Hay que corregir:", file=sys.stderr)
        for e in errores:
            print(" -", e, file=sys.stderr)
        sys.exit(1)

    def limpiar(lista):
        return [{k: v for k, v in x.items() if not k.startswith("_")} for x in lista if x["_pub"]]

    for m in marcas:
        m.setdefault("c", 0)
    M = sorted(limpiar(marcas), key=lambda x: orden(x["n"]))
    H = sorted(limpiar(lanas), key=lambda x: (orden(x["n"]), orden(x["m"])))
    return M, H, limpiar(tiendas)


def previas():
    try:
        with open(SALIDA, encoding="utf-8") as fh:
            m = re.search(r"^// Filas: (\d+) marcas, (\d+) lanas, (\d+) tiendas", fh.read(), re.M)
            return [int(n) for n in m.groups()] if m else None
    except FileNotFoundError:
        return None


def main():
    with open(CONFIG, encoding="utf-8") as fh:
        fuentes = json.load(fh)
    if not all(fuentes.get(p) for p in ("Marcas", "Lanas", "Tiendas")):
        sys.exit("ERROR: faltan los enlaces del Google Sheet en tools/fuentes.json")
    M, H, T = construir(fuentes)
    antes = previas()
    if antes and os.environ.get("PERMITIR_BAJADA") != "true":
        for nombre, a, n in zip(("marcas", "lanas", "tiendas"), antes, (len(M), len(H), len(T))):
            if n < a * MINIMO:
                sys.exit(f"ERROR: hay muchas menos {nombre} que antes ({a} → {n}). Si es a propósito, "
                         "ejecútalo a mano marcando «Permitir que desaparezcan muchas filas».")

    cabecera = ("// Generado automáticamente desde el Google Sheet «Laquelana · Datos» por tools/actualizar_datos.py. No lo edites a mano.\n"
                "// Los datos van cifrados con la contraseña de la beta.\n"
                f"// Filas: {len(M)} marcas, {len(H)} lanas, {len(T)} tiendas\n")
    # Los datos en claro solo pasan por un archivo temporal, nunca por el repositorio.
    with tempfile.TemporaryDirectory() as tmp:
        claro = os.path.join(tmp, "datos.json")
        with open(claro, "w", encoding="utf-8") as fh:
            json.dump({"cabecera": cabecera, "datos": {"M": M, "H": H, "T": T}}, fh, ensure_ascii=False)
        r = subprocess.run(["node", os.path.join(RAIZ, "tools", "cifrar.js"), claro, SALIDA])
    if r.returncode:
        sys.exit(r.returncode)
    print(f"Correcto: {len(M)} marcas, {len(H)} lanas, {len(T)} tiendas")


if __name__ == "__main__":
    main()
