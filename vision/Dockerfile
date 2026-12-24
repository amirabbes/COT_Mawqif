# Vision de la passerelle : détection + lecture des plaques tunisiennes, flux annoté (même image sur PC et Raspberry Pi arm64).
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --uid 10001 --create-home --home-dir /home/vision vision
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --root-user-action=ignore -r requirements.txt
USER vision
# Détecteur YOLOv9 (MIT) téléchargé à la construction : la passerelle n'a pas besoin d'Internet pour tourner.
RUN python -c "from open_image_models import LicensePlateDetector as D; D('yolo-v9-t-384-license-plate-end2end', providers=['CPUExecutionProvider'])"
COPY --chown=vision models ./models
COPY --chown=vision mawqif_vision ./mawqif_vision
ENV PYTHONUNBUFFERED=1
# 8091 : flux annoté (MJPEG) et /health
EXPOSE 8091
CMD ["python", "-m", "mawqif_vision"]
