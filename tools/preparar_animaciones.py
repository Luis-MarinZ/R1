"""Genera las versiones web de las animaciones añadidas en diciembre de 2026.

No toca los originales: lee de las rutas de ORIGENES y escribe en assets/ y en
content/assets.json (solo las entradas de este script; el resto queda igual).

Uso: python tools/preparar_animaciones.py
Necesita ffmpeg con libwebp en el PATH.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DESCARGAS = Path.home() / "Downloads"
ANIMACIONES = Path.home() / "Animaciones"
VID = RAIZ / "assets" / "video"
IMG = RAIZ / "assets" / "img"
SEQ = RAIZ / "assets" / "seq"
BG = "0x111111"  # fondo del sitio (--bg), para encuadrar piezas no apaisadas en el reel

ORIGENES = {
    "tsunami": DESCARGAS / "uy.mp4",
    "teclado": DESCARGAS / "teclado-1.mov",
    "telefonos": DESCARGAS / "aison.mov",
    "mascota": DESCARGAS / "Timeline 1-15.mov",
    "grow": DESCARGAS / "reel.mp4",
}

# id -> (origen, inicio, duración o None, audio, póster en segundos)
VIDEOS = {
    # El original dura 14 s, pero desde el segundo 5 la imagen está quieta y cierra
    # con 3,5 s de cartel fijo. Se corta a 7,5 s: toda la acción y 2,5 s del plano final.
    "tsunami-video": ("tsunami", 0, 7.5, True, 7.0),
    "tsunami-loop": ("tsunami", 0, 5.4, False, 7.0),
    "tecnotech-video": ("teclado", 0, None, True, 3.2),
    "phone-array-video": ("telefonos", 0, None, True, 3.5),
    "mascot-loop": ("mascota", 0, None, False, 2.5),
    "grow-video": ("grow", 0, None, True, 16.5),
}

# El brillo granulado de «grow» pesa mucho a 1080 px: en pantalla nunca pasa de
# ~800 px de alto, así que va a 720 de ancho y con algo más de compresión.
# «cierre»: segundos de fundido del sonido al final; la imagen funde a negro en
# los últimos 0,4 s. En Tsunami el golpe de la llama ya bajó hacia el segundo 6,5.
AJUSTES = {
    "grow-video": {"ancho": 720, "crf": 27},
    "tsunami-video": {"cierre": 1.0},
}
FUNDIDO_IMAGEN = 0.4

# Showreel: (clip, inicio, duración). Todo a 1920x1080 y 24 fps, sin audio.
REEL = [
    (ORIGENES["tsunami"], 0.0, 5.2),
    (VID / "frescolita-video.mp4", 10.0, 2.6),
    (ORIGENES["teclado"], 1.6, 3.0),
    (VID / "border-video.mp4", 0.4, 3.0),
    (ORIGENES["telefonos"], 0.0, 3.0),
    (ORIGENES["mascota"], 0.0, 2.2),
    (VID / "rayquaza-video.mp4", 0.0, 2.5),
    (ORIGENES["grow"], 14.0, 3.5),
]

# Secuencia para la demo de scroll: fotogramas del giro de los audífonos, sin el
# texto «BORDER Best Quality» del principio y del final ni el negro del cierre.
SECUENCIA = {"id": "border-spin", "origen": VID / "border-video.mp4",
             "desde": 0.75, "hasta": 8.2, "paso": 2, "ancho": 900}


def ff(*args):
    cmd = ["ffmpeg", "-v", "error", "-y", *map(str, args)]
    subprocess.run(cmd, check=True)


def probe(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=width,height", "-of", "csv=p=0", str(path)],
        check=True, capture_output=True, text=True).stdout.strip()
    w, h = out.split(",")[:2]
    return int(w), int(h)


def poster(src, t, id_, w, h):
    """Póster WebP al ancho del video: el atributo poster solo usa uno."""
    fuentes = []
    for a in [w]:
        dst = IMG / f"{id_}-poster-{a}.webp"
        ff("-ss", t, "-i", src, "-frames:v", 1, "-vf", f"scale={a}:-2",
           "-c:v", "libwebp", "-quality", 82, dst)
        fuentes.append({"src": dst.relative_to(RAIZ).as_posix(), "width": a})
    return {"type": "image", "width": w, "height": h, "sources": fuentes}


def video(id_, origen, inicio, dur, audio):
    src = ORIGENES[origen]
    dst = VID / f"{id_}.mp4"
    args = ["-ss", inicio, "-i", src]
    if dur:
        args += ["-t", dur]
    ajuste = AJUSTES.get(id_, {})
    vf, af = [], []
    if "ancho" in ajuste:
        vf.append(f"scale={ajuste['ancho']}:-2")
    if "cierre" in ajuste and dur:
        vf.append(f"fade=t=out:st={dur - FUNDIDO_IMAGEN}:d={FUNDIDO_IMAGEN}")
        af.append(f"afade=t=out:st={dur - ajuste['cierre']}:d={ajuste['cierre']}")
    if vf:
        args += ["-vf", ",".join(vf)]
    if af and audio:
        args += ["-af", ",".join(af)]
    args += ["-c:v", "libx264", "-preset", "slow", "-crf", ajuste.get("crf", 23),
             "-pix_fmt", "yuv420p",
             "-profile:v", "high", "-movflags", "+faststart", "-map_metadata", -1,
             "-map", "0:v:0"]
    args += ["-map", "0:a:0?", "-c:a", "aac", "-b:a", "128k"] if audio else ["-an"]
    ff(*args, dst)
    return dst


def reel():
    entradas, filtros = [], []
    for k, (src, t, d) in enumerate(REEL):
        entradas += ["-ss", t, "-t", d, "-i", src]
        filtros.append(
            f"[{k}:v]fps=24,scale=1920:1080:force_original_aspect_ratio=decrease,"
            f"pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color={BG},setsar=1,format=yuv420p[v{k}]")
    cadena = "".join(f"[v{k}]" for k in range(len(REEL)))
    filtros.append(f"{cadena}concat=n={len(REEL)}:v=1:a=0[out]")
    dst = VID / "reel-2026.mp4"
    ff(*entradas, "-filter_complex", ";".join(filtros), "-map", "[out]",
       "-c:v", "libx264", "-preset", "slow", "-crf", 22, "-profile:v", "high",
       "-movflags", "+faststart", "-map_metadata", -1, "-an", dst)
    return dst


def secuencia():
    s = SECUENCIA
    carpeta = SEQ / s["id"]
    if carpeta.exists():
        shutil.rmtree(carpeta)
    carpeta.mkdir(parents=True)
    ff("-ss", s["desde"], "-i", s["origen"], "-t", s["hasta"] - s["desde"], "-vf",
       f"select='not(mod(n\\,{s['paso']}))',scale={s['ancho']}:-2",
       "-fps_mode", "vfr", "-c:v", "libwebp", "-quality", 72,
       "-start_number", 0, carpeta / "%03d.webp")
    n = len(list(carpeta.glob("*.webp")))
    w, h = probe(s["origen"])
    return {"type": "sequence", "dir": carpeta.relative_to(RAIZ).as_posix(),
            "count": n, "ext": "webp", "width": s["ancho"],
            "height": round(s["ancho"] * h / w)}


def main():
    faltan = [str(p) for p in ORIGENES.values() if not p.exists()]
    if faltan:
        print("Faltan originales:\n  " + "\n  ".join(faltan))
        return 1
    ruta = RAIZ / "content" / "assets.json"
    assets = json.loads(ruta.read_text(encoding="utf-8"))
    for id_, (origen, inicio, dur, audio, t_poster) in VIDEOS.items():
        dst = video(id_, origen, inicio, dur, audio)
        w, h = probe(dst)
        assets[f"{id_}-poster"] = poster(ORIGENES[origen], t_poster, id_, w, h)
        assets[id_] = {"type": "video", "src": dst.relative_to(RAIZ).as_posix(),
                       "width": w, "height": h, "poster": f"{id_}-poster",
                       "audio": audio}
        print("video", id_, w, h)
    dst = reel()
    assets["reel-2026-poster"] = poster(dst, 0.8, "reel-2026", 1920, 1080)
    assets["reel-2026"] = {"type": "video", "src": dst.relative_to(RAIZ).as_posix(),
                           "width": 1920, "height": 1080, "poster": "reel-2026-poster",
                           "audio": False}
    print("reel listo")
    assets[SECUENCIA["id"]] = secuencia()
    print("secuencia", assets[SECUENCIA["id"]]["count"], "fotogramas")
    ruta.write_text(json.dumps(assets, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
