# Aspen
### AI-Powered Website Testing Platform

## Overview

Aspen is an AI-powered website testing platform that identifies functionality and UI/UX issues in websites and generates structured testing reports with supporting evidence.

It combines browser automation, AI-powered test generation, specialized testing agents, and coordinated multi-agent execution to evaluate website behaviour, usability, responsiveness, and overall quality.

## Features

- **AI-Powered Functionality Testing:** Generates and executes test workflows based on website context and testing objectives.
- **UI/UX Analysis:** Evaluates website structure, visual elements, accessibility, responsiveness, and usability.
- **Time Simulation:** Simulates time advancement to test time-dependent website behaviour.
- **Multi-Agent Orchestration:** Coordinates multiple testing agents through a unified execution workflow.
- **Automated Reporting:** Consolidates test results, findings, severity levels, and recommendations into structured reports.
- **Persistent Reports:** Stores and retrieves generated reports through the database.

## Development Overview

Aspen was developed across eight phases, covering backend infrastructure, browser execution, specialized testing agents, orchestration, reporting, and frontend implementation.

| Phase | Implementation | Status |
|---|---|---|
| 1 | Backend Infrastructure | Complete |
| 2 | Browser & Test Execution Infrastructure | Complete |
| 3 | Functionality Agent | Complete |
| 4 | UI/UX Agent | Complete |
| 5 | Time Simulation Agent | Complete |
| 6 | Orchestration Agent | Complete |
| 7 | Report Agent | Complete |
| 8 | Frontend | Complete |

## Implemented Agents

### 1. Functionality Agent

Executes website functionality tests using AI-generated test plans and browser automation.

**Capabilities:**
- Generates test workflows based on a testing objective and page context.
- Executes browser actions including navigation, clicking, form filling, and screenshot capture.
- Analyzes failed test steps to identify potential causes.
- Generates failure explanations and recommendations.

### 2. UI/UX Agent

Evaluates websites through deterministic browser scans and AI-powered UX exploration.

**Analysis Areas:**

| Area | Evaluation |
|---|---|
| UI Structure | Page structure, headings, landmarks, and layout |
| Visual Analysis | Missing alt text, broken images, small text, and contrast checks |
| Responsiveness | Horizontal overflow and viewport boundary issues |
| Accessibility | Form labels, accessible names, and heading hierarchy |
| Usability | Placeholder links, small interactive targets, and disabled controls |
| UX Evaluation | Navigation clarity, interaction quality, and potential user friction |

**Supported Viewports:**

| Device | Resolution |
|---|---|
| Desktop | 1440 × 900 |
| Tablet | 768 × 1024 |
| Mobile | 390 × 844 |

The agent combines automated checks with AI-driven exploration to produce consolidated findings, severity classifications, screenshots, and recommendations.

### 3. Time Simulation Agent

Simulates the passage of time during website testing through browser clock manipulation.

**Capabilities:**
- Installs a simulated browser clock.
- Advances time by a specified number of milliseconds.
- Retrieves the current simulated timestamp.
- Supports testing of time-dependent website functionality.

### 4. Orchestration Agent

Coordinates multiple testing agents through a unified execution workflow.

**Capabilities:**
- Generates test plans based on selected agents and testing inputs.
- Supports AI-generated and user-defined functionality workflows.
- Executes selected agents in a defined order.
- Maintains shared context containing completed agent results.
- Handles execution failures, retries, and failure propagation.
- Integrates functionality testing, UI/UX analysis, and time simulation.
- Passes consolidated execution results to the Report Agent.

### 5. Report Agent

Consolidates testing results into structured reports.

**Capabilities:**
- Generates executive summaries.
- Consolidates findings and recommendations.
- Classifies findings by severity.
- Summarizes agent execution statistics.
- Identifies website strengths and positive characteristics.
- Produces structured reports for persistence and retrieval.

**Report Persistence:**
- Stores generated orchestration reports in the configured SQL database.
- Retrieves previously generated reports.
- Supports retrieving individual reports using their report IDs.

## Shared AI Service

Aspen uses a shared Gemini LLM service integrated through LangChain.

**Capabilities:**
- Text generation.
- Structured output generation using Pydantic schemas.
- Multimodal requests with screenshots.
- Request timeouts and retry handling.
- Exponential backoff for retryable failures.
- Handling of quota exhaustion and temporary service unavailability.

The shared service provides consistent AI integration and error handling across the testing agents.

## Technology Stack

| Category | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite |
| Backend | Python, FastAPI |
| Database | SQLite, PostgreSQL |
| ORM & Migrations | SQLAlchemy, Alembic |
| Data Validation | Pydantic |
| Authentication | JWT, bcrypt, GitHub OAuth, Google OAuth |
| Browser Automation | Chrome DevTools Protocol (CDP), Chromium |
| AI Integration | Google Gemini API, LangChain |
| Containerization | Docker, Docker Compose |
| Hosting | Render |
| Production Database | Neon PostgreSQL |

## API Endpoints

### Authentication

| Endpoint | Method | Description |
|---|---|---|
| `/api/auth/register` | POST | User registration |
| `/api/auth/login` | POST | User authentication |
| `/api/auth/me` | GET | Retrieve the authenticated user's profile |
| `/api/auth/forgot-password` | POST | Request a password reset |
| `/api/auth/reset-password` | POST | Reset a password |
| `/api/auth/github/login` | GET | Initiate GitHub authentication |
| `/api/auth/github/callback` | GET | Handle GitHub OAuth callback |
| `/api/auth/google` | GET | Initiate Google authentication |
| `/api/auth/google/callback` | GET | Handle Google OAuth callback |

### Testing and Reports

| Endpoint | Method | Description |
|---|---|---|
| `/health` | GET | Health check |
| `/api/tests/run-custom-test` | POST | Run a custom functionality test |
| `/api/tests/run-uiux-test` | POST | Run UI/UX analysis |
| `/api/tests/run-orchestration-test` | POST | Execute a multi-agent testing workflow |
| `/api/tests/reports` | GET | Retrieve saved reports |
| `/api/tests/reports/{report_id}` | GET | Retrieve an individual report |

## Testing and Verification

The implemented agents and orchestration workflow were tested through real browser execution and Gemini integration.

**Testing covered:**
- Gemini-generated functionality test plans.
- Browser navigation, clicking, form filling, and screenshot capture.
- UI/UX analysis across desktop, tablet, and mobile viewports.
- AI-powered website exploration and evaluation.
- Simulated time advancement.
- Multi-agent execution through orchestration.
- Failure detection and AI-generated failure diagnosis.
- Retry and fallback handling.
- Structured report generation and severity classification.
- PostgreSQL report persistence and retrieval.

### UI/UX Agent Testing

Testing was conducted using:
- A controlled HTML page containing deliberately introduced UI/UX issues.
- Wikipedia: https://www.wikipedia.org/
- SauceDemo: https://www.saucedemo.com/

**Controlled Test Results:**

| Metric | Findings |
|---|---:|
| Total findings | 13 |
| High severity | 2 |
| Medium severity | 7 |
| Low severity | 4 |

Testing covered all three viewport configurations, including screenshot generation and browser cleanup.

### Orchestration Testing

An integrated execution was conducted using SauceDemo with the Functionality, Time Simulation, and UI/UX agents.

The execution verified:
- Execution of all three selected agents.
- Functionality workflow execution and screenshot capture.
- Simulated time advancement.
- UI/UX exploration and evaluation.
- Consolidation of agent results.
- Structured report generation.
- Report storage and retrieval through PostgreSQL.

## Deployment

Aspen is deployed as a publicly accessible web application.

### Production Architecture

| Component | Deployment |
|---|---|
| Frontend | Render Static Site |
| Backend | Render Docker Web Service |
| Database | Neon PostgreSQL |
| AI Service | Google Gemini API |

### Live Services

| Service | URL |
|---|---|
| Frontend | https://aspen-lqor.onrender.com |
| Backend API | https://aspen-backend-rucj.onrender.com |
| API Documentation | https://aspen-backend-rucj.onrender.com/docs |
| Health Check | https://aspen-backend-rucj.onrender.com/health |
| GitHub Repository | https://github.com/stuti027/Aspen |

### Free-Tier Hosting Notice

Aspen is currently hosted using free-tier services. Some performance and availability limitations may therefore apply.

- **Render Backend:** Free web services automatically spin down after a period of inactivity. The first request after inactivity may take approximately a minute while the service starts again.
- **Frontend:** The Render static site does not have the same spin-down behaviour. However, backend-dependent functionality may be delayed while the API wakes up.
- **Browser Execution:** Browser-based testing is resource-intensive. The CPU and memory limits of a free instance may affect performance, particularly during heavier or longer test executions.
- **Database:** The production database is hosted on Neon PostgreSQL. Database availability and usage are subject to the applicable Neon plan limits.

Consequently, initial requests may be slower after inactivity, and test execution performance may vary depending on available resources.

## Local Setup

### Prerequisites

- Python 3.10+
- Node.js and npm
- Git
- Google Gemini API key

### 1. Clone the Repository

```bash
git clone https://github.com/stuti027/Aspen.git
cd Aspen
```

### 2. Configure the Backend

Create a `.env` file inside the `backend` directory.

For local development with SQLite:

```dotenv
APP_ENV=development
DATABASE_URL=sqlite:///./aspen.db
FRONTEND_URL=http://localhost:5173
FRONTEND_BASE_URL=http://localhost:5173
GEMINI_API_KEY=your_gemini_api_key
```

`GEMINI_MODEL` defaults to `gemini-3.5-flash-lite`.

Keep API keys, OAuth credentials, and other secrets private. Do not commit `.env` files to the repository.

**Optional Integrations**

GitHub OAuth:

```dotenv
GITHUB_CLIENT_ID=your_github_client_id
GITHUB_CLIENT_SECRET=your_github_client_secret
GITHUB_REDIRECT_URI=http://127.0.0.1:8000/api/auth/github/callback
```

Configure the same callback URL in your GitHub OAuth application:

```text
http://127.0.0.1:8000/api/auth/github/callback
```

Google OAuth:

```dotenv
GOOGLE_CLIENT_ID=your_google_client_id
GOOGLE_CLIENT_SECRET=your_google_client_secret
GOOGLE_REDIRECT_URI=http://127.0.0.1:8000/api/auth/google/callback
```

SMTP configuration for password-reset emails:

```dotenv
SMTP_HOST=your_smtp_host
SMTP_PORT=587
SMTP_USERNAME=your_smtp_username
SMTP_PASSWORD=your_smtp_password
SMTP_FROM=Aspen <no-reply@example.com>
SMTP_USE_TLS=true
```

If SMTP is not configured, password-reset links are logged in the backend terminal.

### 3. Install Backend Dependencies

```bash
cd backend

python -m venv .venv
```

Activate the virtual environment.

**Windows PowerShell:**

```powershell
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
source .venv/bin/activate
```

Install dependencies and apply database migrations:

```bash
pip install -r requirements.txt
alembic upgrade head
```

### 4. Start the Backend

From the `backend` directory:

```bash
uvicorn app.main:app --reload --port 8000
```

Backend: http://127.0.0.1:8000

API Documentation: http://127.0.0.1:8000/docs

### 5. Start the Frontend

Open a separate terminal:

```bash
cd frontend
npm install
npm run dev
```

Frontend: http://localhost:5173

To configure the backend URL explicitly, create `frontend/.env`:

```dotenv
VITE_API_BASE_URL=http://127.0.0.1:8000
```

To create a production frontend build:

```bash
npm run build
```

### 6. PostgreSQL Alternative

For local PostgreSQL development using Docker Compose:

```bash
docker compose up -d db
```

Configure `DATABASE_URL` in `backend/.env` with the corresponding PostgreSQL connection string before running the migrations.

---

**Aspen | AI-Powered Website Testing Platform**