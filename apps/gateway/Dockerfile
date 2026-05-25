FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml .
COPY warden_gateway/ warden_gateway/
RUN pip install --no-cache-dir .
ENV WARDEN_CORE_URL=http://core:8000
EXPOSE 8080
CMD ["warden-gateway"]
