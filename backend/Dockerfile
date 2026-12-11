FROM python:3.12-slim@sha256:aa943ce411423c7582288f18707ff66eddcbaeb510502d747a72aeb34f30d159

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    HOME=/tmp

RUN apt-get update && apt-get install -y --no-install-recommends \
        tesseract-ocr tesseract-ocr-spa poppler-utils \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# uv itself is pinned with hashes: a replaced artifact fails the build instead
# of being installed silently (defect O-13).
COPY requirements-tools.txt ./
RUN pip install --no-cache-dir --require-hashes -r requirements-tools.txt

# Dependencias fijadas por uv.lock (capa cacheable: solo cambia con el lock).
# The export keeps the hashes so pip verifies every runtime artifact too.
COPY pyproject.toml uv.lock ./
RUN uv export --frozen --no-dev --no-emit-project -o /tmp/requirements.txt \
    && pip install --no-cache-dir --require-hashes -r /tmp/requirements.txt

COPY src ./src
COPY migrations ./migrations
COPY alembic.ini ./

RUN pip install --no-cache-dir --no-deps .

# El proceso no necesita privilegios: corre como usuario sin shell ni home.
RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app \
    && chown -R app:app /app /tmp

USER 10001:10001

EXPOSE 8000

CMD ["uvicorn", "licitdata.main:app", "--host", "0.0.0.0", "--port", "8000"]
