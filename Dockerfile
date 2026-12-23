FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN groupadd --system --gid 10001 bookmarks \
    && useradd --system --uid 10001 --gid bookmarks --home-dir /app bookmarks \
    && mkdir -p /data \
    && chown bookmarks:bookmarks /data
COPY --chown=bookmarks:bookmarks app.py wsgi.py ./
COPY --chown=bookmarks:bookmarks static ./static
COPY --chown=bookmarks:bookmarks background ./background
ENV BOOKMARKS_DB=/data/bookmarks.db
ENV PYTHONDONTWRITEBYTECODE=1
EXPOSE 8080
USER bookmarks
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2)"]
CMD ["waitress-serve", "--listen=0.0.0.0:8080", "wsgi:application"]
