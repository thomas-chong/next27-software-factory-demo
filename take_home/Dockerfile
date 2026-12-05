# Reference template — not yet run on Google Cloud.
FROM python:3.12-slim
WORKDIR /app
COPY banner_service.py /app/banner_service.py
USER 65532:65532
EXPOSE 8080
CMD ["python", "-I", "/app/banner_service.py"]
