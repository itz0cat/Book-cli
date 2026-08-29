FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN ln -sf /app/main.py /usr/local/bin/book && \
    chmod +x /app/main.py

ENTRYPOINT ["book"]
CMD ["--help"]
