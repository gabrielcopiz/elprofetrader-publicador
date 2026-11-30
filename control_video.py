"""Revisión técnica de los reels ANTES de mandarlos a Instagram (30/11: el reel h02-16dias salió 6 h tarde porque
Instagram lo rechazó 26 veces con el error 2207082: el archivo no tenía pista de sonido, venía a 60 cuadros y en
formato de color yuvj420p).

Lo que tiene que cumplir cada reel:
  - video H.264, 1080x1920, 30 cuadros por segundo, color yuv420p
  - pista de sonido AAC (aunque sea silencio), 48000 o 44100 Hz, 1 o 2 canales
  - duración entre 3 s y 15 min (lo que permite Instagram para reels) y menos de 300 MB
  - "moov" al principio del archivo (Instagram lo pide para leerlo por internet)

Uso:
  python control_video.py revisar ARCHIVO.mp4 [...]   -> dice OK o lista los problemas (sale con 1 si hay alguno)
  python control_video.py corregir ARCHIVO.mp4         -> lo re-exporta con ffmpeg a lo que pide Instagram (mismo contenido)
  python control_video.py agenda [--desde AAAA-MM-DD]  -> revisa todos los reels de agenda.json desde esa fecha (por defecto hoy)
"""
import json, os, shutil, subprocess, sys, datetime, tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
DUR_MIN, DUR_MAX, PESO_MAX = 3.0, 900.0, 300 * 1024 * 1024


def _sondear(ruta):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "stream=codec_type,codec_name,width,height,avg_frame_rate,pix_fmt,sample_rate,channels:format=duration,size",
                        "-of", "json", ruta], capture_output=True, text=True)
    if r.returncode:
        raise ValueError(f"ffprobe no pudo leer el archivo: {r.stderr.strip()[:200]}")
    return json.loads(r.stdout)


def _moov_al_principio(ruta):
    """Recorre las cajas de primer nivel del mp4: True si 'moov' aparece antes que 'mdat'."""
    with open(ruta, "rb") as f:
        while True:
            cab = f.read(8)
            if len(cab) < 8:
                return False
            tam, tipo = int.from_bytes(cab[:4], "big"), cab[4:8]
            if tipo == b"moov": return True
            if tipo == b"mdat": return False
            if tam == 1: tam = int.from_bytes(f.read(8), "big"); f.seek(tam - 16, 1)
            elif tam == 0: return False
            else: f.seek(tam - 8, 1)


def revisar(ruta):
    """Devuelve la lista de problemas (vacía = el archivo está bien para Instagram)."""
    if not os.path.exists(ruta):
        return [f"no existe el archivo {ruta}"]
    try:
        d = _sondear(ruta)
    except ValueError as e:
        return [str(e)]
    p = []
    vid = [s for s in d.get("streams", []) if s.get("codec_type") == "video"]
    aud = [s for s in d.get("streams", []) if s.get("codec_type") == "audio"]
    if not vid:
        return ["no tiene pista de video"]
    v = vid[0]
    if v.get("codec_name") != "h264": p.append(f"video en {v.get('codec_name')} (tiene que ser H.264)")
    if (v.get("width"), v.get("height")) != (1080, 1920): p.append(f"mide {v.get('width')}x{v.get('height')} (tiene que ser 1080x1920)")
    num, _, den = (v.get("avg_frame_rate") or "0/1").partition("/")
    fps = float(num) / float(den or 1) if float(den or 1) else 0
    if not 29.9 <= fps <= 30.05: p.append(f"va a {fps:g} cuadros por segundo (tiene que ser 30)")
    if v.get("pix_fmt") != "yuv420p": p.append(f"formato de color {v.get('pix_fmt')} (tiene que ser yuv420p)")
    if not aud:
        p.append("no tiene pista de sonido (Instagram lo rechaza con el error 2207082)")
    else:
        a = aud[0]
        if a.get("codec_name") != "aac": p.append(f"sonido en {a.get('codec_name')} (tiene que ser AAC)")
        if int(a.get("sample_rate") or 0) not in (44100, 48000): p.append(f"sonido a {a.get('sample_rate')} Hz (tiene que ser 44100 o 48000)")
        if int(a.get("channels") or 0) not in (1, 2): p.append(f"sonido con {a.get('channels')} canales (máximo 2)")
    dur = float(d.get("format", {}).get("duration") or 0)
    if not DUR_MIN <= dur <= DUR_MAX: p.append(f"dura {dur:.1f} s (Instagram acepta de 3 s a 15 min)")
    if os.path.getsize(ruta) > PESO_MAX: p.append(f"pesa {os.path.getsize(ruta) / 2**20:.0f} MB (máximo 300 MB)")
    if not _moov_al_principio(ruta): p.append("el índice del archivo (moov) está al final; Instagram lo pide al principio")
    return p


def corregible(problemas):
    """La duración, el peso o un archivo ilegible no se arreglan solos (cambiaría el contenido): eso se frena."""
    return bool(problemas) and not any(("dura " in x) or ("pesa " in x) or ("no existe" in x) or ("ffprobe" in x)
                                       or ("pista de video" in x) for x in problemas)


def corregir(ruta):
    """Re-exporta el archivo con ffmpeg a lo que pide Instagram, sin tocar el contenido. Devuelve los problemas que quedan."""
    d = _sondear(ruta)
    tiene_audio = any(s.get("codec_type") == "audio" for s in d.get("streams", []))
    tmp = os.path.join(tempfile.mkdtemp(), "corregido.mp4")
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", ruta]
    if not tiene_audio:  # pista de silencio, del mismo largo que el video
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
    cmd += ["-map", "0:v:0", "-map", "0:a:0" if tiene_audio else "1:a:0",
            "-vf", "scale=1080:1920:force_original_aspect_ratio=decrease:out_range=tv,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,fps=30,format=yuv420p",
            "-pix_fmt", "yuv420p", "-color_range", "tv", "-c:v", "libx264", "-profile:v", "high", "-preset", "medium", "-crf", "18",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-shortest", "-movflags", "+faststart", tmp]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        return [f"ffmpeg no pudo corregirlo: {r.stderr.strip()[:200]}"]
    quedan = revisar(tmp)
    if not quedan:
        shutil.move(tmp, ruta)
    return quedan


def ruta_reel(item):
    return os.path.join(AQUI, "publicaciones", item["carpeta"], f"{item['id']}.mp4")


def revisar_agenda(desde):
    agenda = json.load(open(os.path.join(AQUI, "agenda.json"), encoding="utf-8"))
    reels = [a for a in agenda if a.get("tipo") == "reel" and a["fecha"] >= desde]
    malos = 0
    for a in reels:
        p = revisar(ruta_reel(a))
        malos += bool(p)
        print(f"{a['fecha']}  {a['id']}: " + ("OK" if not p else "FALLA -> " + "; ".join(p)))
        for extra in ("caption.txt",) + (("portada.jpg",) if a.get("portada") else ()):
            if not os.path.exists(os.path.join(AQUI, "publicaciones", a["carpeta"], f"{a['id']}-{extra}")):
                malos += 1; print(f"    falta el archivo {a['id']}-{extra}")
    print(f"Reels revisados desde {desde}: {len(reels)}; con problemas: {malos}")
    return malos


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(0)
    orden = sys.argv[1]
    if orden == "revisar":
        mal = 0
        for r in sys.argv[2:]:
            p = revisar(r); mal += bool(p)
            print(f"{os.path.basename(r)}: " + ("OK" if not p else "FALLA -> " + "; ".join(p)))
        sys.exit(1 if mal else 0)
    elif orden == "corregir":
        r = sys.argv[2]; p = revisar(r)
        if not p: print("Ya estaba bien:", r); sys.exit(0)
        if not corregible(p): print("No se puede corregir solo:", "; ".join(p)); sys.exit(1)
        quedan = corregir(r)
        print("Corregido:" if not quedan else "Sigue mal:", r, "; ".join(quedan)); sys.exit(1 if quedan else 0)
    elif orden == "agenda":
        hoy = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=3)).date().isoformat()
        desde = sys.argv[sys.argv.index("--desde") + 1] if "--desde" in sys.argv else hoy
        sys.exit(1 if revisar_agenda(desde) else 0)
    else:
        print(__doc__); sys.exit(2)
