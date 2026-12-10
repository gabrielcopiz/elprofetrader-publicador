"""Comentarios de Threads desde la nube (10/12: "si la computadora está apagada igual debés trabajar").
Uso: python comentar_threads.py --probar   -> SOLO LEE: dice si la llave deja buscar posteos ajenos. No publica nada.
"""
import json, sys, urllib.request, urllib.parse, urllib.error
from publicar_threads import API, leer_token


def leer(ruta, datos, token):
    cuerpo = urllib.parse.urlencode(dict(datos, access_token=token))
    try:
        return json.load(urllib.request.urlopen(f"{API}/{ruta}?{cuerpo}", timeout=60)), None
    except urllib.error.HTTPError as e:
        return None, e.read().decode()[:400]


def probar():
    token = leer_token()
    yo, err = leer("me", {"fields": "id,username"}, token)
    print("Cuenta:", (yo or {}).get("username"), "| error:", err)
    for palabra in ("trading", "futuros", "fondeo"):
        r, err = leer("keyword_search", {"q": palabra, "search_type": "RECENT",
                                          "fields": "id,username,permalink,timestamp,text"}, token)
        if err:
            print(f"BUSQUEDA '{palabra}': NO se puede ->", err)
            continue
        datos = r.get("data", [])
        print(f"BUSQUEDA '{palabra}': {len(datos)} posteos")
        for d in datos[:5]:
            print("  ", d.get("timestamp", "")[:16], "@" + str(d.get("username")), d.get("permalink"),
                  "|", (d.get("text") or "")[:70].replace("\n", " "))


if __name__ == "__main__":
    if "--probar" in sys.argv:
        probar()
    else:
        raise SystemExit(__doc__)
