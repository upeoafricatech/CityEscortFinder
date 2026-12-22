FROM python:3.13-slim AS wheels
WORKDIR /build
COPY requirements.txt .
RUN pip wheel --no-cache-dir --wheel-dir=/wheels -r requirements.txt

FROM python:3.13-slim AS runtime
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && apt-get clean
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN groupadd --system directory && useradd --system --gid directory directory \
    && mkdir -p /var/lib/celery /app/staticfiles /var/lib/directory-media \
    && chown directory:directory /var/lib/celery /app/staticfiles /var/lib/directory-media \
    && chmod 700 /var/lib/directory-media
COPY --from=wheels /wheels /wheels
COPY requirements.txt without_imagemath.py ./
RUN pip install --no-cache-dir --no-index --find-links=/wheels -r requirements.txt \
    && CEF_IMAGE_BUILD=1 python without_imagemath.py --strip \
    && rm -r /wheels
COPY config config
COPY apps apps
COPY manage.py .
USER directory
EXPOSE 8000
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--no-control-socket", "--workers", "2", "--threads", "2", "--access-logfile", "-", "--access-logformat", "%(h)s %(t)s \"%(m)s %(H)s\" %(s)s %(b)s"]
