#!/usr/bin/env bash
# Linux/macOS: BLENDER=/caminho/blender ./iniciar.sh
cd "$(dirname "$0")"
"${BLENDER:-blender}" -b --factory-startup --python servidor/servidor.py -- --porta "${PORTA:-8765}"
