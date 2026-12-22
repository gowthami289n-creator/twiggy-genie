FROM node:24-bookworm-slim AS ui
WORKDIR /ui
COPY package.json package-lock.json ./
RUN npm ci
COPY *.jsx index.html style.css ./
COPY mic.js ./
RUN npm run build

FROM python:3.13-slim-bookworm
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8766
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 libstdc++6 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt && pip check
ENV TWIGGY_WHISPER_MODEL=/app/ggml-tiny-q5_1.bin
COPY install_voice.py ./
RUN python install_voice.py && chmod 644 "$TWIGGY_WHISPER_MODEL"
COPY *.py food_index.json SHA256SUMS ./
COPY --from=ui /ui/dist ./dist
RUN mkdir /app/data && useradd --system --uid 10001 twiggy && chown twiggy /app/data
USER 10001
EXPOSE 8766
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ['PORT']+'/healthz',timeout=3)"
CMD ["sh","-ec","python seed_host.py && unset TWIGGY_DATA_ZIP_URL && sha256sum -c SHA256SUMS && python validate.py && exec uvicorn server:app --host 0.0.0.0 --port \"$PORT\" --no-proxy-headers"]
