#!/bin/sh
# À exécuter DANS le conteneur Ollama. Crée le modèle « aiesec-assistant » à partir du fichier
# /tmp/aiesec-assistant.gguf, en reprenant le gabarit de prompt et les paramètres de llama3.2:3b.
set -e
GGUF=${1:-/tmp/aiesec-assistant.gguf}
NOM=${2:-aiesec-assistant}

[ -f "$GGUF" ] || { echo "Fichier $GGUF introuvable dans le conteneur"; exit 1; }
ollama show --modelfile llama3.2:3b \
  | grep -v '^#' \
  | sed "s|^FROM .*|FROM $GGUF|" \
  | awk '/^LICENSE/{exit} {print}' > /tmp/Modelfile
ollama create "$NOM" -f /tmp/Modelfile
rm -f "$GGUF" /tmp/Modelfile
ollama list
