# Simulateur dans Docker : nécessaire pour --capteurs coaps (DTLSSocket se compile sous Linux, pas sous Windows).
FROM python:3.12-slim AS build
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential autoconf automake libtool pkg-config autoconf-archive \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir --root-user-action=ignore --prefix=/install "paho-mqtt>=2.0" "aiocoap[tinydtls]==0.4.17"

FROM python:3.12-slim
COPY --from=build /install /usr/local
WORKDIR /app
COPY simulator.py snapshot.py ./
RUN useradd --system --uid 10001 sim
USER sim
ENV PYTHONUNBUFFERED=1 \
    PYTHONWARNINGS=ignore::UserWarning
ENTRYPOINT ["python", "simulator.py"]
