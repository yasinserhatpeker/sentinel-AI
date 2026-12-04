FROM python:3.13-slim
WORKDIR /app
COPY common /app/common
COPY inventory-api /app/inventory-api
RUN pip install --no-cache-dir Django==5.2.8 djangorestframework==3.16.1 psycopg[binary]==3.2.10 celery==5.5.3 redis==6.4.0
# Zero-code OpenTelemetry: the distro plus instrumentations for the installed libraries.
RUN pip install --no-cache-dir opentelemetry-distro==0.60b0 "opentelemetry-exporter-otlp-proto-http~=1.39.0" \
    && opentelemetry-bootstrap -a install
ENV PYTHONPATH=/app
WORKDIR /app/inventory-api
CMD ["sh", "-c", "python manage.py makemigrations inventory --noinput && python manage.py migrate --run-syncdb --noinput --fake-initial && python manage.py runserver 0.0.0.0:8080"]
