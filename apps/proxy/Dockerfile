FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml .
COPY warden_proxy/ warden_proxy/
RUN pip install --no-cache-dir .
EXPOSE 9000
CMD ["python", "-m", "warden_proxy.server"]
