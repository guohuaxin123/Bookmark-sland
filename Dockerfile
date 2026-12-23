FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py wsgi.py ./
COPY static ./static
COPY background ./background
RUN mkdir -p /data
ENV BOOKMARKS_DB=/data/bookmarks.db
EXPOSE 8080
CMD ["waitress-serve", "--listen=0.0.0.0:8080", "wsgi:application"]
