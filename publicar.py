"""Publica en Instagram (@elprofetrader) el carrusel agendado para hoy (hora Argentina).
Uso: python publicar.py --auto                     -> lo que toque según la hora (reel desde 12:30, carrusel desde 19:00)
     python publicar.py [--tipo carrusel|reel]  -> publica lo de hoy de ese tipo si no se publicó (por defecto carrusel)
     python publicar.py --prueba ID             -> arma la publicación de ID sin publicarla (control)
     python publicar.py --estado                -> muestra la pausa y las piezas frenadas, SIN consultar a Instagram
Un carrusel y un reel por día como máximo, cada uno en su horario.

Frenos (30/11: 6 h de reintentos iguales gastaron el cupo de Instagram, "Application request limit reached", código 4):
  - Pausa por límite: ante el código 4 (o 17, 32, 613) no se consulta a Instagram por 1 hora. La pausa queda en
    control/estado_instagram.json y la respetan el robot, el vigía y el control.
  - Mismo error dos veces: si la misma pieza falla 2 veces con el mismo código y sin cambios en sus archivos, queda
    FRENADA (se anota en control/informe.md) y no se reintenta hasta que cambie algo (video, texto, portada o sonido).
  - Antes de subir un reel se revisa el archivo (control_video.py). Si se puede, se corrige con ffmpeg y se sube el
    archivo nuevo; si no, se frena con el motivo."""
import json, os, re, sys, time, hashlib, subprocess, urllib.request, urllib.parse, datetime
import control_video

IG_USER = "17841433283485002"
API = "https://graph.facebook.com/v23.0"
REPO = "gabrielcopiz/elprofetrader-publicador"
AQUI = os.path.dirname(os.path.abspath(__file__))
ESTADO = os.path.join(AQUI, "control", "estado_instagram.json")
INFORME = os.path.join(AQUI, "control", "informe.md")
CODIGOS_LIMITE = {4, 17, 32, 613}
PAUSA_LIMITE = datetime.timedelta(hours=1)
REPETICIONES_PARA_FRENAR = 2


class FallaIG(Exception):
    def __init__(self, mensaje, codigo=None, subcodigo=None):
        super().__init__(mensaje)
        self.codigo, self.subcodigo = codigo, subcodigo

    @property
    def es_limite(self):
        return self.codigo in CODIGOS_LIMITE or self.subcodigo == 2207051


def ahora_utc():
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)


def art(dt):
    return (dt - datetime.timedelta(hours=3)).strftime("%d/%m %H:%M") + " ART"


# ---------- estado (pausa y piezas frenadas) ----------
def cargar_estado():
    try:
        e = json.load(open(ESTADO, encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        e = {}
    e.setdefault("pausa_hasta", None); e.setdefault("pausa_motivo", None); e.setdefault("fallas", {})
    return e


def guardar_estado(e):
    os.makedirs(os.path.dirname(ESTADO), exist_ok=True)
    json.dump(e, open(ESTADO, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def pausa_activa(e):
    if not e.get("pausa_hasta"): return None
    hasta = datetime.datetime.fromisoformat(e["pausa_hasta"])
    return hasta if hasta > ahora_utc() else None


def anotar_informe(linea):
    previo = open(INFORME, encoding="utf-8").read() if os.path.exists(INFORME) else ""
    cab = f"### {art(ahora_utc())} (robot de Instagram)\n- {linea}\n\n"
    open(INFORME, "w", encoding="utf-8").write(cab + previo)


def huella(item):
    """Resumen de todo lo que se manda a Instagram para esa pieza: si cambia, la pieza se vuelve a intentar."""
    h = hashlib.sha1(json.dumps({k: item.get(k) for k in ("audio_id", "voz", "laminas", "portada")}, sort_keys=True).encode())
    base = os.path.join(AQUI, "publicaciones", item["carpeta"], item["id"])
    archivos = ([f"{base}.mp4", f"{base}-portada.jpg"] if item.get("tipo") == "reel"
                else [f"{base}-{i:02d}.jpg" for i in range(1, item.get("laminas", 0) + 1)]) + [f"{base}-caption.txt"]
    for a in archivos:
        if os.path.exists(a): h.update(open(a, "rb").read())
    return h.hexdigest()[:16]


def frenada(e, item):
    f = e["fallas"].get(item["id"])
    return f if f and f.get("frenada") and f.get("huella") == huella(item) else None


def registrar_falla(e, item, falla):
    if falla.es_limite:
        hasta = ahora_utc() + PAUSA_LIMITE
        e["pausa_hasta"] = hasta.isoformat(); e["pausa_motivo"] = f"código {falla.codigo}: {str(falla)[:200]}"
        print(f"PAUSA: Instagram dio límite de pedidos (código {falla.codigo}). No se le consulta nada hasta las {art(hasta)}.")
        anotar_informe(f"Instagram en PAUSA por límite de pedidos (código {falla.codigo}) hasta las {art(hasta)}. "
                       f"Nadie (robot, vigía ni control) le consulta nada hasta esa hora. Pieza: {item['id']}.")
        return
    hz = huella(item)
    f = e["fallas"].get(item["id"])
    if f and f.get("codigo") == falla.codigo and f.get("huella") == hz:
        f["veces"] += 1
    else:
        f = {"codigo": falla.codigo, "huella": hz, "veces": 1, "primera": ahora_utc().isoformat()}
        e["fallas"][item["id"]] = f
    f.update(ultima=ahora_utc().isoformat(), detalle=str(falla)[:400])
    if f["veces"] >= REPETICIONES_PARA_FRENAR and not f.get("frenada"):
        f["frenada"] = True
        anotar_informe(f"FRENADA la pieza {item['id']}: falló {f['veces']} veces con el mismo error (código {falla.codigo}). "
                       f"Error exacto: {str(falla)[:300]}. No se reintenta hasta que cambie el video, el texto, la portada o el sonido.")
        print(f"FRENADA {item['id']}: mismo error {f['veces']} veces. Se anotó en control/informe.md.")


# ---------- Instagram ----------
def llamar(metodo, ruta, datos=None):
    datos = dict(datos or {}, access_token=os.environ["IG_TOKEN"])
    cuerpo = urllib.parse.urlencode(datos).encode()
    if metodo == "GET":
        req = urllib.request.Request(f"{API}/{ruta}?{cuerpo.decode()}")
    else:
        req = urllib.request.Request(f"{API}/{ruta}", data=cuerpo, method="POST")
    try:
        return json.load(urllib.request.urlopen(req, timeout=60))
    except urllib.error.HTTPError as ex:
        txt = ex.read().decode()[:500]
        try:
            err = json.loads(txt).get("error", {})
        except ValueError:
            err = {}
        raise FallaIG(f"Error de Instagram en {ruta.split('/')[-1]}: {txt}", err.get("code"), err.get("error_subcode"))


def esperar(cid, reel=False):
    """Pocas consultas: un reel se mira a los 30 s y después cada 30 s (máximo 10 consultas, unos 5 minutos);
    una imagen, cada 5 s (máximo 8). Antes eran hasta 60 consultas por reel."""
    primera, cada, vueltas = (30, 30, 10) if reel else (3, 5, 8)
    time.sleep(primera)
    for _ in range(vueltas):
        r = llamar("GET", cid, {"fields": "status_code,status"})
        st = r.get("status_code")
        if st == "FINISHED": return
        if st in ("ERROR", "EXPIRED"):
            detalle = r.get("status") or st
            m = re.search(r"\b(2\d{6})\b", detalle)
            raise FallaIG(f"Instagram rechazó el contenedor {cid} ({st}): {detalle}", int(m.group(1)) if m else st)
        time.sleep(cada)
    raise FallaIG(f"Contenedor {cid} no terminó a tiempo", "DEMORA")


def sha_actual():
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=AQUI, capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return "main"


def raw(item, sufijo):
    # Se usa la versión exacta (commit) y no "main": así Instagram baja el archivo nuevo aunque la copia de GitHub tarde en actualizarse.
    return f"https://raw.githubusercontent.com/{REPO}/{sha_actual()}/publicaciones/{item['carpeta']}/{item['id']}{sufijo}"


def subir_correccion(ruta, item):
    """Guarda en el repositorio el video corregido para que Instagram lo pueda bajar (solo en GitHub Actions)."""
    if not os.environ.get("GITHUB_ACTIONS"):
        return False
    rel = os.path.relpath(ruta, AQUI)
    for cmd in (["git", "add", rel], ["git", "commit", "-q", "-m", f"Reel {item['id']}: video corregido por el control técnico (30 cuadros, yuv420p, sonido AAC)"],
                ["git", "pull", "--rebase", "-q"], ["git", "push", "-q"]):
        if subprocess.run(cmd, cwd=AQUI).returncode:
            return False
    return True


def preparar_video(item):
    ruta = control_video.ruta_reel(item)
    problemas = control_video.revisar(ruta)
    if not problemas:
        return
    print(f"Control técnico de {item['id']}: " + "; ".join(problemas))
    if control_video.corregible(problemas):
        quedan = control_video.corregir(ruta)
        if not quedan and subir_correccion(ruta, item):
            print(f"Video {item['id']} corregido con ffmpeg y guardado en el repositorio; se sube el corregido.")
            return
        if not quedan:
            raise FallaIG(f"Video {item['id']} corregido pero no se pudo guardar en el repositorio", "CONTROL_TECNICO")
        problemas = quedan
    raise FallaIG(f"El video {item['id']} no pasa el control técnico y no se puede corregir solo: " + "; ".join(problemas), "CONTROL_TECNICO")


def armar_reel(item):
    preparar_video(item)
    texto = open(os.path.join(AQUI, "publicaciones", item["carpeta"], f"{item['id']}-caption.txt"), encoding="utf-8").read()
    datos = {"media_type": "REELS", "video_url": raw(item, ".mp4"), "caption": texto, "share_to_feed": "true"}
    if item.get("ia_realista"):  # 21/12: etiqueta de IA SOLO si hay imagen o voz realista creada con IA (regla de Meta)
        datos["is_ai_generated"] = "true"
    if item.get("portada"):
        datos["cover_url"] = raw(item, "-portada.jpg")
    if item.get("audio_id"):  # música licenciada de Instagram (Audio API): no la silencian
        if item.get("voz"):   # 27/11: video con la voz del fundador -> la voz manda y la música va de fondo
            datos["audio_configuration"] = json.dumps({"audio_id": item["audio_id"], "audio_volume": 12, "video_volume": 100})
        else:
            datos["audio_configuration"] = json.dumps({"audio_id": item["audio_id"], "audio_volume": 100, "video_volume": 1})
    cid = llamar("POST", f"{IG_USER}/media", datos)["id"]
    esperar(cid, reel=True)
    return cid


def reel_de_laminas(item):
    """05/12: carrusel con música = reel de láminas (Instagram no acepta música en carruseles)."""
    import laminas_video
    ruta = control_video.ruta_reel(item)
    if not os.path.exists(ruta) or not os.path.exists(ruta[:-4] + "-portada.jpg"):
        laminas_video.armar(item["carpeta"], item["id"], item["laminas"])
        if os.environ.get("GITHUB_ACTIONS"):
            rel = os.path.relpath(os.path.join(AQUI, "publicaciones", item["carpeta"]), AQUI)
            for cmd in (["git", "add", rel], ["git", "commit", "-q", "-m", f"Reel de láminas {item['id']}"],
                        ["git", "pull", "--rebase", "-q"], ["git", "push", "-q"]):
                if subprocess.run(cmd, cwd=AQUI).returncode:
                    raise FallaIG(f"No se pudo guardar el reel de láminas de {item['id']} en el repositorio", "LAMINAS")
            time.sleep(20)
    return armar_reel(dict(item, portada=True))


def armar(item):
    if item.get("tipo") == "reel":
        return armar_reel(item)
    if item.get("audio_id") or item.get("musica_propia"):  # 08/12: música mezclada y medida adentro del archivo (sin audio de la API)
        return reel_de_laminas(item)
    hijos = []
    for i in range(1, item["laminas"] + 1):
        r = llamar("POST", f"{IG_USER}/media", {"image_url": raw(item, f"-{i:02d}.jpg"), "is_carousel_item": "true"})
        hijos.append(r["id"])
    for h in hijos: esperar(h)
    texto = open(os.path.join(AQUI, "publicaciones", item["carpeta"], f"{item['id']}-caption.txt"), encoding="utf-8").read()
    datos = {"media_type": "CAROUSEL", "children": ",".join(hijos), "caption": texto}
    if item.get("ia_realista"):  # 21/12: etiqueta de IA solo para imagen realista creada con IA (regla de Meta)
        datos["is_ai_generated"] = "true"
    car = llamar("POST", f"{IG_USER}/media", datos)["id"]
    esperar(car)
    return car


def buscar_publicado(texto):
    """Busca en las últimas publicaciones de la cuenta una con el mismo comienzo de texto. Devuelve (id, link) o None."""
    try:
        ult = llamar("GET", f"{IG_USER}/media", {"fields": "id,caption,permalink", "limit": "10"}).get("data", [])
    except FallaIG as f:
        if f.es_limite: raise
        return None
    inicio = texto.strip()[:80]
    for m in ult:
        if (m.get("caption") or "").strip()[:80] == inicio:
            return m["id"], m.get("permalink")
    return None


def main():
    agenda = json.load(open(os.path.join(AQUI, "agenda.json"), encoding="utf-8"))
    estado = cargar_estado()
    if "--audios" in sys.argv:  # 05/12: canciones válidas para la Audio API (solo sirven ids que salen de esta búsqueda)
        for q in ["", "motivational", "epic", "cinematic", "inspiring", "lofi", "piano", "tension", "hip hop instrumental", "focus", "drums", "synthwave"]:
            try:
                r = llamar("GET", "ig_audio", dict({"search_query": q} if q else {}, audio_type="music", user_id=IG_USER))
                for a in r.get("audio", []):
                    print("AUD|" + q + "|" + a["audio_id"] + "|" + a.get("title", "") + "|" + a.get("display_artist", "") + "|" + str(a.get("duration_in_ms")))
            except FallaIG as e:
                print("LISTA FALLA", q, e)
        return
    if "--estado" in sys.argv:
        p = pausa_activa(estado)
        print("Pausa por límite:", f"hasta las {art(p)} ({estado['pausa_motivo']})" if p else "no")
        for k, f in estado["fallas"].items():
            print(f"{k}: código {f['codigo']}, {f['veces']} veces{' -> FRENADA' if f.get('frenada') else ''}. {f.get('detalle', '')[:150]}")
        return
    p = pausa_activa(estado)
    if p:  # no se consulta NADA a Instagram mientras dura la pausa
        print(f"Instagram en pausa por límite de pedidos hasta las {art(p)}: no se consulta nada. ({estado['pausa_motivo']})")
        return
    if len(sys.argv) > 2 and sys.argv[1] == "--prueba":
        item = next(a for a in agenda if a["id"] == sys.argv[2])
        try:
            print("Prueba OK, publicación armada y lista (sin publicar):", armar(item)); return
        except FallaIG as e:
            print(f"FALLA en la prueba de {item['id']}: {e}"); registrar_falla(estado, item, e); guardar_estado(estado); sys.exit(1)
    ahora = datetime.datetime.utcnow() - datetime.timedelta(hours=3)  # hora Argentina
    if "--auto" in sys.argv:
        # GitHub atrasa los horarios programados (medido: de 3 a 5 horas). El robot corre varias veces y
        # publica lo que corresponde según la hora real: reels desde las 12:30 y carruseles desde las 19:00.
        if ahora.hour < 6:  # corrida atrasada que cayó de madrugada: cuenta como el final del día anterior
            ahora = ahora.replace(hour=23, minute=59) - datetime.timedelta(days=1)
        hm = ahora.hour * 60 + ahora.minute
        # 16/12: las 19 quedan para el material real del fundador (reels con "desde": "19:00");
        # las láminas (carrusel) pasan al mediodía porque no traen gente (medido 16/12: ~45 vistas).
        tipos = (["reel"] if hm >= 750 else []) + (["carrusel"] if hm >= 750 else [])
    else:
        tipos = [sys.argv[sys.argv.index("--tipo") + 1] if "--tipo" in sys.argv else "carrusel"]
    fallo = False
    for tipo in tipos:
        if pausa_activa(estado): break
        fallo |= not publicar_tipo(agenda, tipo, ahora, estado)
    guardar_estado(estado)
    if fallo:
        sys.exit(1)


def publicar_tipo(agenda, tipo, ahora, estado):
    """Devuelve False si hubo una falla (para que la corrida quede en rojo)."""
    hoy = ahora.date().isoformat()
    hecho_p = os.path.join(AQUI, "publicado.json")
    hecho = json.load(open(hecho_p, encoding="utf-8"))
    hhmm = ahora.strftime("%H:%M")
    pend = [a for a in agenda if a["fecha"] <= hoy and a["id"] not in hecho and a.get("tipo", "carrusel") == tipo
            and (a["fecha"] < hoy or a.get("desde", "00:00") <= hhmm)]
    libres = []
    for a in pend:
        f = frenada(estado, a)
        if f:
            print(f"{a['id']} FRENADA (código {f['codigo']}, {f['veces']} veces): no se reintenta hasta que cambie algo. Error: {f.get('detalle', '')[:200]}")
        else:
            libres.append(a)
    if not libres:
        if not pend: print("Nada para publicar hoy", tipo, hoy)
        return True
    item = libres[0]  # uno por día como máximo
    texto = open(os.path.join(AQUI, "publicaciones", item["carpeta"], f"{item['id']}-caption.txt"), encoding="utf-8").read()
    try:
        ya = buscar_publicado(texto)  # ¿ya salió y no quedó anotado? (24/11: Instagram publicó y después dio error)
        if ya:
            post, link = ya
            print("Ya estaba publicado sin registrar:", item["id"], link)
        else:
            car = armar(item)
            try:
                post = llamar("POST", f"{IG_USER}/media_publish", {"creation_id": car})["id"]
                link = llamar("GET", post, {"fields": "permalink"}).get("permalink")
            except FallaIG as e:
                if e.es_limite:  # 30/11: el límite llegó justo al publicar; igual se busca UNA vez si salió
                    registrar_falla(estado, item, e); e.registrada = True
                time.sleep(20)
                try:
                    ya = buscar_publicado(texto)
                except FallaIG:
                    ya = None
                if not ya:
                    raise
                post, link = ya
                print("Instagram dio error pero la publicación salió; se registra igual:", e)
    except FallaIG as e:
        print(f"FALLA en {item['id']}: {e}")
        if not getattr(e, "registrada", False):
            registrar_falla(estado, item, e)
        return False
    estado["fallas"].pop(item["id"], None)
    hecho[item["id"]] = {"fecha": hoy, "post": post, "link": link}
    json.dump(hecho, open(hecho_p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("Publicado:", item["id"], link)
    return True


if __name__ == "__main__":
    main()
