FROM python:3.11-slim
WORKDIR /bindery
COPY src src
ENV PYTHONPATH=/bindery/src PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
EXPOSE 8080
CMD ["python3", "-m", "threadstock", "--file", "/bindery/var/thread.sqlite", "serve", "--host", "0.0.0.0", "--port", "8080"]
