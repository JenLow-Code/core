# True OMR requires native Java libraries, not a Cloudflare isolate.
# Audiveris 5.11.0 is AGPLv3.
FROM python:3.12-slim-bookworm AS certificates
FROM ubuntu:24.04
# Ubuntu minimal images may not have a CA bundle yet. Bootstrap it from
# the trusted Python base rather than disabling TLS verification.
COPY --from=certificates /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/ca-certificates.crt
RUN sed -i 's|http://archive.ubuntu.com|https://archive.ubuntu.com|g; s|http://security.ubuntu.com|https://security.ubuntu.com|g' /etc/apt/sources.list.d/ubuntu.sources
ENV DEBIAN_FRONTEND=noninteractive PYTHONUNBUFFERED=1 \
    AUDIVERIS_BIN=/opt/audiveris/bin/Audiveris OMR_TIMEOUT_SECONDS=110
RUN apt-get -o Acquire::Retries=3 -o APT::Update::Error-Mode=any update && apt-get install -y --no-install-recommends \
    python3 python3-venv ca-certificates curl ghostscript xvfb xauth \
    tesseract-ocr tesseract-ocr-fra tesseract-ocr-eng \
    tesseract-ocr-deu tesseract-ocr-por fonts-dejavu-core \
    libasound2t64 libfreetype6 libfontconfig1 libxi6 libxtst6 libxrender1 libxext6 libgtk-3-0t64 && \
    rm -rf /var/lib/apt/lists/*
# Audiveris JNA requests the unversioned GTK name; keep only runtime GTK.
RUN ln -sf /usr/lib/x86_64-linux-gnu/libgtk-3.so.0 /usr/lib/x86_64-linux-gnu/libgtk-3.so
ARG AUDIVERIS_VERSION=5.11.0
ARG AUDIVERIS_SHA256=f20113aaa33b3149ec8d6a09b2a7963360e65fafd92d69389987a85bbc3ec7a3
RUN curl -fsSL --retry 3 -o /tmp/audiveris.deb \
  "https://github.com/Audiveris/audiveris/releases/download/${AUDIVERIS_VERSION}/Audiveris-${AUDIVERIS_VERSION}-ubuntu24.04-x86_64.deb" \
  && echo "${AUDIVERIS_SHA256}  /tmp/audiveris.deb" | sha256sum -c - \
  # The native Linux accuracy tests use the extracted application bundle.
  # Avoid distro desktop registration hooks in this headless service.
  && dpkg-deb -x /tmp/audiveris.deb / \
  && test -x /opt/audiveris/bin/Audiveris \
  && rm /tmp/audiveris.deb && rm -rf /var/lib/apt/lists/*
WORKDIR /service
COPY requirements.txt /service/requirements.txt
RUN python3 -m venv /venv \
  && /venv/bin/pip install --no-cache-dir -r /service/requirements.txt
COPY app.py musicxml.py score_playback.py /service/
ENV PATH="/venv/bin:${PATH}"
RUN useradd --create-home --uid 10001 omr && chown -R omr:omr /service
USER omr
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn app:app --host 0.0.0.0 --port 8000 --workers 1"]
