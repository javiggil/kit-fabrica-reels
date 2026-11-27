#!/bin/sh
# Deja un render listo para Instagram y el móvil.
# Uso: kit/exportar.sh reel.mp4 [musica.mp3] [volumen_db=-3]   →   reel-final.mp4
# En un proyecto de la fábrica la música y su volumen están en config.json → ritmo.musica (los pone proyecto.py desde la cuenta):
#   kit/exportar.sh reel.mp4 "$(python3 -c 'import json;m=json.load(open("config.json"))["ritmo"]["musica"];print(m["archivo"] or "")')" -12
# - Con música: la mete debajo de la voz, más baja (volumen_db) y bajando sola cuando hay voz (sidechain),
#   entrando fuerte, tal cual empieza la pista (31-oct), y con salida de 1,5 s al final del vídeo.
# - Volumen (8-nov-2026): todo a NIVEL_LUFS (-9 por defecto,
#   antes -14) con ganancia lineal y un limitador a -1,2 dBFS, en dos pasadas: se mide, se sube y se vuelve a medir.
#   Sin loudnorm: al subir tanto, su modo dinámico hace que el volumen respire.
# - Con DUCK=0 la música no baja cuando hay voz: es la música del original, ya medida a su distancia de la voz
#   (motor/musica_original.py, 22-nov-2026).
# - Siempre: AAC 48 kHz y +faststart (el índice del MP4 va delante, así el móvil lo reproduce mientras baja).
set -e
ENT="$1"; SAL="${1%.mp4}-final.mp4"; MUS="$2"; VOL="${3:--3}"; NIVEL="${NIVEL_LUFS:--9}"; DUCK="${DUCK:-1}"
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
if [ -n "$MUS" ]; then
  DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$ENT")
  FIN=$(echo "$DUR - 1.5" | bc)
  ffmpeg -y -v error -i "$ENT" -stream_loop -1 -i "$MUS" -filter_complex \
    "[1:a]atrim=0:$DUR,asetpts=N/SR/TB,volume=${VOL}dB,afade=t=out:st=$FIN:d=1.5,aformat=sample_rates=48000:channel_layouts=stereo[m];\
     [0:a]aformat=sample_rates=48000:channel_layouts=stereo,asplit=2[v1][v2];\
     [m][v1]sidechaincompress=threshold=0.08:ratio=$( [ "$DUCK" = 0 ] && echo 1 || echo 2 ):attack=20:release=300[md];\
     [v2][md]amix=inputs=2:normalize=0:duration=first[a]" \
    -map "[a]" -c:a pcm_f32le -ar 48000 "$TMP/mezcla.wav"
else
  ffmpeg -y -v error -i "$ENT" -vn -af "aformat=sample_rates=48000:channel_layouts=stereo" -c:a pcm_f32le "$TMP/mezcla.wav"
fi
mide() { ffmpeg -hide_banner -nostats -i "$1" -af ebur128 -f null - 2>&1 | awk '/^ +I: /{v=$2} END{print v}'; }
cp "$TMP/mezcla.wav" "$TMP/sube.wav"; GAN=0
for _ in 1 2 3; do
  I=$(mide "$TMP/sube.wav")
  D=$(echo "$NIVEL - ($I)" | bc -l)
  # dentro de 0,3 LU vale
  if [ "$(echo "$D < 0.3 && $D > -0.3" | bc -l)" = 1 ]; then break; fi
  GAN=$(echo "$GAN + $D" | bc -l)
  ffmpeg -y -v error -i "$TMP/mezcla.wav" -af "volume=${GAN}dB,alimiter=limit=0.87:attack=3:release=60:level=0" -c:a pcm_f32le "$TMP/sube.wav"
done
ffmpeg -y -v error -i "$ENT" -i "$TMP/sube.wav" -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -ar 48000 -movflags +faststart -shortest "$SAL"
echo "nivel: $(mide "$SAL") LUFS (objetivo $NIVEL)" >&2
echo "$SAL"
