#!/usr/bin/env bash
# Reconstruye todos los recursos. PY = python con bpy, o "blender -b -P" si usas Blender instalado.
set -e; cd "$(dirname "$0")"; PY=${PY:-python3}
mkdir -p ../assets
[ "$1" = "plaza" ] || { $PY 01_heroe.py; $PY 02_pintar.py; $PY 03_animar_exportar.py; }
[ "$1" = "heroe" ] || { $PY 04_texturas.py; $PY 05_plaza.py; $PY 06_efectos.py; }
cd ../herramientas; for f in heroe plaza objetos; do [ -f ../assets/$f.glb ] && node comprimir.mjs ../assets/$f.glb /tmp/$f.glb && mv /tmp/$f.glb ../assets/$f.glb; done
