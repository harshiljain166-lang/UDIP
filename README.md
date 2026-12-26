# UDIP — Universal Data Intelligence Platform

**A modular platform for universal data ingestion, interpretation, quality assessment, processing, and intelligence.**

[![Repository](https://img.shields.io/badge/GitHub-Public-black?logo=github)](https://github.com/harshiljain166-lang/UDIP)
[![Backend](https://img.shields.io/badge/Backend-FastAPI-009688?logo=fastapi)](https://fastapi.tiangolo.com/)
[![Frontend](https://img.shields.io/badge/Frontend-React-61DAFB?logo=react)](https://react.dev/)
[![Database](https://img.shields.io/badge/Database-PostgreSQL-4169E1?logo=postgresql)](https://www.postgresql.org/)

UDIP is a data intelligence platform designed to bring multiple stages of the data lifecycle into one modular environment. It aims to simplify how data is ingested, interpreted, represented, assessed, cleaned, integrated, and processed through configurable workflows.

---

## Overview

Working with data often requires multiple disconnected tools for ingestion, interpretation, quality assessment, transformation, integration, and analysis.

UDIP brings these capabilities together through a modular backend and an interactive frontend.

The platform is being developed with an emphasis on:

- Modular and extensible architecture.
- Structured data processing.
- Data quality and reliability.
- Reusable processing workflows.
- Security and governance.
- Traceability of data operations.

## Core Capabilities

| Module | Description |
|---|---|
| Data Ingestion | Upload and manage data sources. |
| Data Interpretation | Interpret uploaded datasets and their structures. |
| Universal Data Representation | Convert source data into a common representation. |
| Data Quality | Assess dataset quality and generate quality reports. |
| Data Cleaning | Execute cleaning operations and retrieve results and lineage. |
| Data Integration | Combine data sources through integration jobs. |
| Workflow Orchestration | Define, execute, and monitor processing workflows. |
| Data Analytics | Generate analytical outputs and reports. |
| Security | Authentication and security-related API capabilities. |
| Governance | Data governance and related management capabilities. |

### Supported Data Formats

The implemented ingestion and interpretation functionality has been tested with:

- CSV
- Excel (XLSX)
- JSON
- TXT
- PDF

Actual processing capabilities depend on the selected module and input format.

## Architecture

```mermaid
flowchart TD
    A[User / Data Source] --> B[React Frontend]
    B --> C[FastAPI Backend]

    C --> D[Authentication and Security]
    C --> E[Data Ingestion]

    E --> F[Data Interpretation]
    F --> G[Universal Data Representation]

    G --> H[Data Quality]
    H --> I[Data Cleaning]
    H --> J[Data Integration]

    I --> K[Workflow Orchestration]
    J --> K

    K --> L[Data Analytics]
    L --> M[Reports and Results]

    C --> N[(PostgreSQL)]
    C --> O[Local Storage]
```

The architecture is modular, with dedicated API routes and application packages for major data-processing capabilities.

## Technology Stack

### Backend

- Python
- FastAPI
- SQLAlchemy
- PostgreSQL
- Pydantic
- Alembic
- Pandas
- NumPy
- PyJWT

### Frontend

- React
- TypeScript
- Vite
- Tailwind CSS
- Recharts
- Lucide React
- Axios

### Infrastructure and Storage

- PostgreSQL database
- Local file storage
- Environment-based configuration
- Git and GitHub

## Project Structure

```text
UDIP/
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   └── routes/
│   │   ├── core/
│   │   ├── database/
│   │   ├── data_analytics/
│   │   ├── data_cleaning/
│   │   ├── data_integration/
│   │   ├── data_quality/
│   │   ├── ingestion/
│   │   ├── interpretation/
│   │   ├── models/
│   │   ├── representation/
│   │   ├── security/
│   │   ├── services/
│   │   ├── storage/
│   │   ├── workflow/
│   │   └── main.py
│   │
│   ├── .env.example
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   │   ├── App.tsx
│   │   ├── App.css
│   │   ├── DataIntegrationWorkspace.tsx
│   │   ├── WorkflowWorkspace.tsx
│   │   └── main.tsx
│   └── package.json
│
├── documentation/
├── infrastructure/
├── scripts/
├── tests/
├── .gitattributes
├── .gitignore
└── README.md
```

## Getting Started

### Prerequisites

Install the following:

- Python 3.12+
- Node.js and npm
- PostgreSQL
- Git

### 1. Clone the repository

```bash
git clone https://github.com/harshiljain166-lang/UDIP.git
cd UDIP
```

### 2. Backend setup

From the project root:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
cd backend
pip install -r requirements.txt
```

### 3. Configure environment variables

Create your local environment file:

```powershell
Copy-Item .env.example .env
```

Configure the required values in `backend/.env`, including:

- `DATABASE_URL`
- `UDIP_JWT_SECRET`
- `UDIP_SETUP_SECRET`
- `CORS_ORIGINS`
- Storage configuration

Use your own database credentials and securely generated secrets. Never commit `.env` files or real credentials.

### 4. Start the backend

From the `backend` directory:

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```

Backend:

`http://127.0.0.1:8001`

Health check:

`http://127.0.0.1:8001/health`

Interactive API documentation:

`http://127.0.0.1:8001/docs`

### 5. Frontend setup

Open another terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the local frontend URL printed by Vite.

Ensure the frontend API configuration points to the running backend.

### 6. Production frontend build

```powershell
npm run build
```

## API Modules

The backend exposes dedicated API routers for:

- Ingestion
- Interpretation
- Representation
- Data Quality
- Data Cleaning
- Data Integration
- Workflow
- Analytics
- Security
- Governance

For the complete and current endpoint definitions, request schemas, and response models, use the automatically generated FastAPI documentation:

`/docs`

## Security

UDIP includes security-related capabilities such as:

- JWT-based authentication functionality.
- Security and governance API modules.
- Configurable CORS origins.
- Security response headers.
- Environment-based secret configuration.
- No-store response policy for security API paths.

Security controls and production deployment requirements continue to evolve. Review configuration and hardening requirements before exposing an instance publicly.

## Development Roadmap

The platform is under active development.

Planned and evolving areas include:

- Advanced Data Profiling Engine.
- Visual Data Lineage.
- Dataset Versioning.
- Incremental Processing.
- AI-assisted Data Understanding.
- Improved workflow observability.
- Scalability and production hardening.

These items are roadmap objectives, not a claim that every capability is already production-ready.

## Project Status

**Current version:** `0.1.0`

UDIP is an actively developed project. Its public repository represents ongoing implementation and development.

## Contributing

Contributions, suggestions, and feedback are welcome.

1. Fork the repository.
2. Create a feature branch.
3. Implement and test your changes.
4. Submit a pull request with a clear description.

## Repository

GitHub: https://github.com/harshiljain166-lang/UDIP

---

**UDIP — Universal Data Intelligence Platform**

*Building a unified foundation for data intelligence.*