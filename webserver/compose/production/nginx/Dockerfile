FROM registry.ccb-gitlab.cs.uni-saarland.de/webserver/mirpathdb2/mirpathdb2_production_django

FROM nginx:latest
COPY compose/production/nginx/nginx.conf /etc/nginx/nginx.conf
COPY --from=0 /app/staticfiles /static
