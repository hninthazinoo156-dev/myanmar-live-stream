FROM python:3.12-slim

# ffmpeg for RTMP streaming; Noto fonts for Burmese text;
# libraqm (via libharfbuzz/fribidi) so Pillow shapes Myanmar script correctly.
RUN apt-get update && apt-get install -y --no-install-recommends \
        ffmpeg \
        fonts-noto-core fonts-dejavu-core \
        libharfbuzz0b \
        libfribidi0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py chat_bot.py .

# No port needed: this is a worker that pushes RTMP to YouTube.
CMD ["python", "-u", "main.py"]
