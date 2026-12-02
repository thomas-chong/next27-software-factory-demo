FROM python:3.12-slim
WORKDIR /app
COPY factory.py .
USER 65532:65532
CMD ["python", "-Bu", "factory.py", "serve", "--host", "0.0.0.0"]
