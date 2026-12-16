# -*- coding: utf-8 -*-
"""09/12: pasa las piezas de la agenda que usan audio_id (música de Instagram, que sale SATURADA) a música aprobada
mezclada ADENTRO del archivo y medida. Carrusel -> reel de láminas + música. Reel mudo -> música. Reel con voz -> voz
adelante y música 18 dB abajo. Techo -4,4 dB (Instagram sube el volumen de lo que llega bajo: se entrega en ~-14).
Uso: python musica_adentro.py            (todas las pendientes)"""
import os, sys, json, subprocess
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "videos-sin-cara"))
import audio_control as ac, control_video, laminas_video
MUS = os.path.join(AQUI, "..", "videos-sin-cara", "musica")
PISTAS = [("1167.mp3", 10), ("871.mp3", 20), ("stakeout.mp3", 60), ("1168.mp3", 15), ("1167.mp3", 70), ("871.mp3", 80),
          ("stakeout.mp3", 120), ("1168.mp3", 60)]
TMP = os.path.join(AQUI, "_tmp_musica.mp4")

def dur(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p],
                                capture_output=True, text=True).stdout)

def mezclar(video, pista, ss, voz):
    D = dur(video); M = os.path.join(MUS, pista)
    f = ac.mezcla_exacta(M, ss, D, f"afade=in:d=1,afade=out:st={max(D-1.5,0):.2f}:d=1.5,").replace("alimiter=limit=0.668", "alimiter=limit=0.56")
    if not voz:
        cmd = ["ffmpeg", "-v", "error", "-y", "-i", video, "-ss", str(ss), "-i", M, "-map", "0:v", "-map", "1:a", "-af", f]
    else:
        # 16/12 fundador: "el problema es el volumen, tapa lo que digo, debe ser bien sutil".
        # Música 26 dB debajo de la voz y además se agacha sola cuando él habla (sidechain).
        mus = f.split(",lowpass")[0] + ",volume=-26dB"
        fc = (f"[1:a]{mus}[m];[0:a]asplit=2[v][k];[m][k]sidechaincompress=threshold=0.02:ratio=8:attack=20:release=400[md];"
              "[v][md]amix=inputs=2:normalize=0,"
              "aresample=192000,alimiter=limit=0.56:attack=1:release=50:level=disabled,aresample=48000[a]")
        cmd = ["ffmpeg", "-v", "error", "-y", "-i", video, "-ss", str(ss), "-i", M, "-filter_complex", fc, "-map", "0:v", "-map", "[a]"]
    subprocess.run(cmd + ["-t", f"{D:.2f}", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", TMP], check=True)
    return ac.medir(TMP)

def main():
    a = json.load(open(os.path.join(AQUI, "agenda.json"), encoding="utf-8"))
    hecho = json.load(open(os.path.join(AQUI, "publicado.json"), encoding="utf-8"))
    n = 0
    for x in a:
        if not x.get("audio_id") or x["id"] in hecho:
            continue
        pista, ss = PISTAS[n % len(PISTAS)]; n += 1
        if x.get("tipo") == "reel":
            video = os.path.join(AQUI, "publicaciones", x["carpeta"], x["id"] + ".mp4")
        else:
            laminas_video.armar(x["carpeta"], x["id"], x["laminas"])
            video = control_video.ruta_reel(x)
        voz = bool(x.get("voz"))
        antes = ac.medir(video)
        if not voz and antes["I"] > -60:
            print(f"SALTEADA {x['id']}: el video ya tiene sonido ({antes['I']} LUFS) y no está marcado con voz"); continue
        m = mezclar(video, pista, ss, voz)
        ok = -15.5 <= m["I"] <= -13 and m["TP"] <= -3.5
        if not ok:
            print(f"NO SIRVE {x['id']}: {m}"); continue
        os.replace(TMP, video)
        x.pop("audio_id", None); x["musica_propia"] = True
        print(f"OK {x['fecha']} {x['id']} ({'voz + ' if voz else ''}{pista} desde {ss}s): {m['I']} LUFS, pico {m['TP']}")
    json.dump(a, open(os.path.join(AQUI, "agenda.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

if __name__ == "__main__":
    main()
