# Serveur CoAPS de la passerelle (même image sur un PC et sur la Raspberry Pi, arm64).
# Étape 1 : compiler DTLSSocket (tinydtls, DTLS 1.2) ; étape 2 : image légère sans compilateur.
FROM python:3.12-slim AS build
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential autoconf automake libtool pkg-config autoconf-archive \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir --root-user-action=ignore --prefix=/install -r requirements.txt

FROM python:3.12-slim
COPY --from=build /install /usr/local
WORKDIR /app
COPY coap_gateway ./coap_gateway
RUN useradd --system --uid 10001 coap
USER coap
ENV PYTHONUNBUFFERED=1
# 5684 : CoAPS (DTLS) ; 5683 : CoAP sans DTLS, seulement si COAP_ALLOW_PLAIN=true
EXPOSE 5684/udp 5683/udp
CMD ["python", "-m", "coap_gateway.server"]
