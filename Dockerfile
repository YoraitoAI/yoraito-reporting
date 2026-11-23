FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
RUN pip install --no-cache-dir .
COPY src ./src
ENV PYTHONPATH=/app/src
EXPOSE 17922
CMD ["yoraito-reporting", "serve", "--host", "0.0.0.0", "--port", "17922"]