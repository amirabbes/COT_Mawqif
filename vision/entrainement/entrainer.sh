#!/bin/sh
# Fine-tuning du modèle OCR cct-s-v1-global (fast-plate-ocr, MIT) sur les plaques tunisiennes.
#   sh entrainer.sh <dossier préparé par preparer.py>
# Prérequis : pip install "fast-plate-ocr[train]==1.1.0" torch (CUDA conseillé ; ~12 s par époque sur une RTX 3050).
# Le mot تونس est appris comme un seul caractère « T » : même alphabet que le modèle d'origine, dont on garde les poids.
set -e
DONNEES=${1:?dossier préparé par preparer.py}
BASE=${BASE:-./modele-base}
URL=https://github.com/ankandrew/cnn-ocr-lp/releases/download/arg-plates
mkdir -p "$BASE"
for f in cct_s_v1_global.keras cct_s_v1_global_model_config.yaml cct_s_v1_global_plate_config.yaml; do
  [ -f "$BASE/$f" ] || curl -sSL -o "$BASE/$f" "$URL/$f"
done
KERAS_BACKEND=torch fast-plate-ocr train \
  --model-config-file "$BASE/cct_s_v1_global_model_config.yaml" \
  --plate-config-file "$BASE/cct_s_v1_global_plate_config.yaml" \
  --weights-path "$BASE/cct_s_v1_global.keras" \
  --annotations "$DONNEES/train.csv" --val-annotations "$DONNEES/val.csv" \
  --lr 0.0003 --epochs 120 --batch-size 32 --early-stopping-patience 40 --seed 7 \
  --output-dir ./entrainements
# Puis : python exporter.py entrainements/<date>/best.keras entrainements/<date>/plate_config.yaml ../models/plaques-tn.onnx
