# miRNA–Pathway Explorer: Web Application

A Django web application for browsing, searching and exporting associations between microRNAs (miRNAs) and biological pathways. I built it as the web front end and database layer for a research publication on miRNA–pathway annotation.

> This repository contains the application source code only. It is not the official database website, and it does not ship the underlying data.

## Features

- **miRNA-centric and pathway-centric views**: look up a miRNA to see its associated pathways, or a pathway to see its miRNAs
- **Detailed views** for individual miRNAs and pathways, built from `.h5ad` (AnnData) data files
- **Heatmap** visualisation of miRNA–pathway associations
- **Search and filtering** across species, miRNAs and pathways
- **Export and downloads** of query results
- **Background jobs** with Celery (monitored with Flower) for long-running data processing

## Tech stack

- **Backend:** Python, Django (based on Cookiecutter Django)
- **Database:** PostgreSQL
- **Task queue:** Celery + Redis, Flower for monitoring
- **Frontend:** Django templates, HTML, CSS, JavaScript
- **Deployment:** Docker Compose, Nginx

## Repository structure

```text
.
├── webserver/                  # Django project
│   ├── config/                 # Settings (local, production, test)
│   ├── mirpathdb2/             # Core project app, templates, Celery task app
│   ├── database/               # Models, miRNA/pathway views, export, DB-building commands
│   ├── heatmap/                # Heatmap visualisation app
│   ├── downloadsapp/           # Download pages
│   ├── compose/                # Dockerfiles and start scripts (local / production)
│   ├── local.yml               # Docker Compose for local development
│   └── production.yml          # Docker Compose for production
└── data analysis scripts/      # Scripts for parsing CSV / .h5ad data and recreating
                                # the miRNA- and pathway-centric tables and figures
```

## Running locally

Requirements: Docker and Docker Compose.

```bash
cd webserver
# Create your own environment files in .envs/.local/ (.django and .postgres)
docker compose -f local.yml build
docker compose -f local.yml up
```

Then open http://localhost:8000.

To create an admin user:

```bash
docker compose -f local.yml run --rm django python manage.py createsuperuser
```

## License

See [`webserver/LICENSE`](webserver/LICENSE).
