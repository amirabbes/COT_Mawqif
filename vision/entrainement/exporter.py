"""Export ONNX du modèle entraîné (à lancer avec KERAS_BACKEND=tensorflow).

  KERAS_BACKEND=tensorflow python exporter.py best.keras plate_config.yaml ../models/plaques-tn.onnx

Deux contournements par rapport à « fast-plate-ocr export » :
- GELU exacte : TensorFlow la calcule avec Erfc, qui n'existe pas en ONNX ; on la réécrit avec Erf (même fonction :
  0,5·x·(1 + erf(x/√2))). L'export vérifie ensuite que la sortie ONNX est identique à celle de Keras.
- Windows : un NamedTemporaryFile ouvert ne peut pas être rouvert par un autre programme ; dossier temporaire à la place.
"""
import math
import pathlib
import sys
import tempfile

import keras.src.backend.tensorflow.ops.nn as tf_nn
import tensorflow as tf

_gelu = tf_nn.gelu


def gelu_erf(x, approximate=True):
    if approximate:
        return _gelu(x, approximate=True)
    x = tf.convert_to_tensor(x)
    return 0.5 * x * (1.0 + tf.math.erf(x / math.sqrt(2.0)))


tf_nn.gelu = gelu_erf

import fast_plate_ocr.cli.export as ex  # noqa: E402 (après le remplacement de gelu)
from fast_plate_ocr.train.model.config import load_plate_config_from_yaml  # noqa: E402


class _FichierTemporaire:
    def __init__(self, suffix=""):
        self._dossier = tempfile.TemporaryDirectory()
        self.name = str(pathlib.Path(self._dossier.name) / f"modele{suffix}")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self._dossier.cleanup()


ex.NamedTemporaryFile = _FichierTemporaire

if __name__ == "__main__":
    modele, config, sortie = map(pathlib.Path, sys.argv[1:4])
    cfg = load_plate_config_from_yaml(config)
    ex.export_onnx(model=ex.load_keras_model(modele, cfg), plate_config=cfg, out_file=sortie,
                   simplify=True, dynamic_batch=True)
    print("modèle ONNX :", sortie)
