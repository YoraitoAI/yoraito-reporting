FROM python:3.12-slim
WORKDIR /app
# yoraito-core is a sibling checkout (build context is the parent dir)
COPY yoraito-core /tmp/yoraito-core
COPY yoraito-reporting/pyproject.toml /app/
COPY yoraito-reporting/README.md /app/
COPY yoraito-reporting/src /app/src
RUN pip install --no-cache-dir /tmp/yoraito-core && pip install --no-cache-dir .
ENV PYTHONPATH=/app/src
EXPOSE 17922
CMD ["yoraito-reporting", "serve", "--host", "0.0.0.0", "--port", "17922"]