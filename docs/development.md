# GRC360 Local Development Guide

Welcome to GRC360! This guide explains how to set up, run, test, and develop the application locally.

---

## 1. Prerequisites & Required Tools

Ensure you have the following tools installed:
- **Git** & **GitHub CLI**
- **Python 3.13** (managed by `uv`)
- **uv 0.12.3+** (Fast Python package/project manager)
- **Node.js** (for running frontend tools)
- **pnpm 11.21.0+** (Fast package manager for Node.js)
- **Docker** & **Docker Compose**

---

## 2. Project Structure

```
GRC360/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   └── main.py
│   ├── tests/
│   │   └── test_health.py
│   ├── alembic/
│   │   ├── env.py
│   │   └── versions/
│   ├── alembic.ini
│   ├── pyproject.toml
│   ├── uv.lock
│   ├── Dockerfile
│   └── .dockerignore
├── frontend/
│   ├── src/
│   │   ├── App.test.tsx
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── index.html
│   ├── package.json
│   ├── pnpm-lock.yaml
│   ├── pnpm-workspace.yaml
│   ├── tsconfig.json
│   ├── vite.config.ts
│   ├── vitest.config.ts
│   ├── eslint.config.js
│   ├── prettier.config.js
│   ├── Dockerfile
│   └── .dockerignore
├── docs/
│   └── development.md
├── .env.example
├── .gitignore
├── README.md
└── docker-compose.yml
```

---

## 3. Development Modes

We support two distinct development modes depending on your workflow:

### Mode A: Docker-Based Development (Full Containerization)
- **What it does**: Spins up `frontend`, `backend`, and `postgres` entirely in Docker containers.
- **When to use**: Good for verifying that the production-like container architecture works, or for developers who do not want to run Node/Python runtimes directly on their host machine.
- **How to start**:
  ```bash
  docker compose up --build
  ```

### Mode B: Hybrid Local Development (Recommended for daily coding)
- **What it does**: PostgreSQL database runs in a Docker container, but the FastAPI backend and React frontend run directly on your host machine.
- **When to use**: Highly recommended for active coding! It provides near-instant hot-reloading, enables easier debugging (breakpoints, attaching IDE debuggers), and yields faster feedback loops.
- **How to configure**:
  1. Uncomment the `ports` mapping `127.0.0.1:5432:5432` in `docker-compose.yml` (so your host machine can reach the Docker database).
  2. Start only the database container:
     ```bash
     docker compose up -d postgres
     ```
  3. Start the backend locally (see setup steps below).
  4. Start the frontend locally (see setup steps below).

---

## 4. Setup & Running the Backend (Mode B)

1. Navigate to the `backend/` directory.
2. Initialize virtual environment and resolve dependencies:
   ```bash
   uv sync
   ```
3. Copy the `.env.example` in the root to `.env` (it will remain untracked in Git):
   ```bash
   cp ../.env.example ../.env
   ```
4. Define your local environment variables in `.env` (e.g. `POSTGRES_PASSWORD`).
5. Run the FastAPI development server:
   ```bash
   uv run uvicorn app.main:app --reload --port 8000
   ```
   The backend will be available at `http://localhost:8000`. You can inspect the health endpoint at `http://localhost:8000/health`.

---

## 5. Setup & Running the Frontend (Mode B)

1. Navigate to the `frontend/` directory.
2. Install Node dependencies (authorized via `pnpm-workspace.yaml`):
   ```bash
   pnpm install
   ```
3. Run the Vite development server:
   ```bash
   pnpm run dev
   ```
   The frontend will be available at `http://localhost:5173`.

---

## 6. PostgreSQL & Database Migrations (Alembic)

By default, PostgreSQL data is kept persistent using a Docker volume.
- To check current migrations on your local database in Mode B:
  ```bash
  cd backend
  uv run alembic current
  ```
- To run migrations once new revisions are added:
  ```bash
  uv run alembic upgrade head
  ```

---

## 7. Quality Tooling, Linting & Testing

We enforce high code quality standards on both the backend and frontend.

### Backend Verification (Python)

- **Run Tests** (pytest):
  ```bash
  cd backend
  uv run pytest
  ```
- **Lint Code** (Ruff):
  ```bash
  cd backend
  uv run ruff check       # Check code
  uv run ruff check --fix # Automatically fix formatting/imports
  ```
- **Static Type Checking** (mypy):
  ```bash
  cd backend
  uv run mypy app
  ```

### Frontend Verification (TypeScript/React)

- **TypeScript Compilation Check**:
  ```bash
  cd frontend
  pnpm exec tsc --noEmit
  ```
- **Lint Code** (ESLint 9):
  ```bash
  cd frontend
  pnpm run lint
  ```
- **Format Check** (Prettier):
  ```bash
  cd frontend
  pnpm run format         # Verify code style (does NOT modify files)
  pnpm run format:write   # Fix formatting automatically
  ```
- **Run Tests** (Vitest):
  ```bash
  cd frontend
  pnpm run test
  ```

---

## 8. Git Workflow & Security Rules

To maintain strict security and integrity:
1. **Never commit `.env` or `.env.*` files**. These are blocked by `.gitignore`.
2. **Never commit production credentials, API keys, or private keys**. Use placeholders in `.env.example`.
3. **Local development credentials are NOT production credentials**. The development environment runs with weak local passwords (`CHANGE_ME`) only intended to ease bootstrapping.
4. **No public PostgreSQL exposure**. Do not publish the PostgreSQL port (`5432`) to `0.0.0.0`. In hybrid mode, only bind to the local loopback interface (`127.0.0.1`).
5. **Non-root containers**. Containers are configured to run as `appuser` (backend) or `node` (frontend) to prevent privilege escalation.
6. **Dockerignore protection**. Avoid building local `.env`, `.venv`, and node cache assets into container contexts by utilizing `.dockerignore` files.
