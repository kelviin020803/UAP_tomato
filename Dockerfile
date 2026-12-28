FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src ./src
COPY webapp ./webapp
COPY models ./models
COPY results ./results
COPY contoh_uji ./contoh_uji
ENV TF_CPP_MIN_LOG_LEVEL=2
EXPOSE 7860
CMD ["gunicorn", "-b", "0.0.0.0:7860", "--workers", "1", "--threads", "2", "--timeout", "180", "webapp.app:app"]
