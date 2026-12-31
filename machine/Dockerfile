# La machine de 195 Eyes : tout ce qu'il faut pour faire une édition, figé. Si un outil disparaît d'Internet, cette image reste.
# Les modèles n'y sont pas : ils pèsent douze gigaoctets (machine/modeles.json).
FROM ubuntu:24.04@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09

ARG TARGETARCH
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl git libatomic1 libgomp1 openssl python3 python3-venv xz-utils zstd \
 && rm -rf /var/lib/apt/lists/* \
 && git config --system --add safe.directory '*'

COPY requirements.txt /tmp/requirements.txt
RUN python3 -m venv /opt/python \
 && /opt/python/bin/pip install --no-cache-dir --no-deps --only-binary :all: --require-hashes -r /tmp/requirements.txt \
 && rm /tmp/requirements.txt

# llama.cpp b13638 et Node 26.15.1, vérifiés par empreinte.
RUN set -eu; case "$TARGETARCH" in \
      amd64) L=x64;   LE=62c807f09f4450e346cbd288115e13950ff49f4ff8ad6bf86650ed4eb7aa09e4; NE=382e7f8a496c242fcfa2063d23d7904cb5b0629a6cb059e26548f047511e41ae ;; \
      arm64) L=arm64; LE=1dac5aace75d467695e7ce18b34a3e49c1b9fe6c2900bff3f03841aefdc7098a; NE=47740c479c839dec174bfffccda8207540211c4d33031759fa168472f2fa6420 ;; \
      *) echo "machine inconnue : $TARGETARCH"; exit 1 ;; esac; \
    curl -fsSL --retry 4 -o /tmp/llama.tar.gz "https://github.com/ggml-org/llama.cpp/releases/download/b13638/llama-b13638-bin-ubuntu-$L.tar.gz"; \
    curl -fsSL --retry 4 -o /tmp/node.tar.xz "https://nodejs.org/dist/v26.15.1/node-v26.15.1-linux-$L.tar.xz"; \
    printf '%s  /tmp/llama.tar.gz\n%s  /tmp/node.tar.xz\n' "$LE" "$NE" | sha256sum -c -; \
    mkdir /opt/llama /opt/node; \
    tar -xzf /tmp/llama.tar.gz -C /opt/llama --strip-components=1; \
    tar -xJf /tmp/node.tar.xz -C /opt/node --strip-components=1; \
    rm /tmp/llama.tar.gz /tmp/node.tar.xz

ENV PATH=/opt/python/bin:/opt/node/bin:/opt/llama:$PATH PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1

# La machine prouve qu'elle marche avant d'être rangée.
RUN python3 -c "import ctranslate2, numpy, tokenizers" && node --version && llama-server --version && openssl version
