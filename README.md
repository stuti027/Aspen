# Aspen
### AI-Powered Website Testing Platform

Aspen is an AI-powered website testing platform that analyzes websites, identifies functionality and UI/UX issues, and generates structured testing reports with supporting evidence.

It combines browser automation, AI-powered test generation, multi-agent execution, responsive UI analysis, and automated report generation to evaluate website quality.

## Development Progress

| Phase | Description | Status |
|---|---|---|
| Phase 1 | Backend Infrastructure | Complete |
| Phase 2 | Browser & Test Execution Infrastructure | Complete |
| Phase 3 | Functionality Agent | Complete |
| Phase 4 | UI/UX Agent | Complete |
| Phase 5 | Time Simulation Agent | Complete |
| Phase 6 | Orchestration Agent | Complete |
| Phase 7 | Report Agent | Complete |
| Phase 8 | Frontend | Complete |

## Tech Stack

- **Backend:** Python, FastAPI
- **Database:** SQLite for local development; PostgreSQL is available through Docker Compose
- **ORM:** SQLAlchemy
- **Migrations:** Alembic
- **Validation:** Pydantic
- **Authentication:** JWT, bcrypt
- **Browser Automation:** Chrome DevTools Protocol (CDP)
- **AI Integration:** Google Gemini API, LangChain
- **Containerization:** Docker Compose

## Implemented Agents

### 1. Functionality Agent

Executes website testing workflows using browser automation and AI-generated test plans.

**Supported actions:**
- Navigate
- Click
- Fill
- Screenshot

**AI capabilities:**
- Generates test workflows based on a testing objective and page context.
- Executes generated workflows through browser automation.
- Analyzes failed test steps to identify likely causes.
- Provides explanations and recommendations for detected failures.

### 2. UI/UX Agent

Analyzes websites across desktop, tablet, and mobile viewports using deterministic browser scans and AI-powered UX exploration.

**Capabilities:**

- **UI Analysis:** Page structure, headings, landmarks, and layout.
- **Visual Analysis:** Missing alt text, broken images, small text, and basic contrast checks.
- **Responsiveness:** Horizontal overflow and viewport boundary detection.
- **Accessibility:** Form labels, accessible names, and heading hierarchy.
- **Usability:** Placeholder links, small interactive targets, and disabled controls.
- **AI-Powered Exploration:** Interacts with permitted website elements to evaluate navigation, clarity, and user friction.
- **UX Evaluation:** Generates consolidated findings, strengths, and recommendations.

**Viewports tested:**

| Device | Resolution |
|---|---|
| Desktop | 1440 × 900 |
| Tablet | 768 × 1024 |
| Mobile | 390 × 844 |

The agent generates severity-classified findings and screenshots for each viewport.

### 3. Time Simulation Agent

Simulates the passage of time during website testing using browser clock manipulation.

**Capabilities:**
- Installs a simulated browser clock.
- Advances time by a specified number of milliseconds.
- Retrieves the current simulated timestamp.
- Supports testing of time-dependent website functionality.

### 4. Orchestration Agent

Coordinates multiple testing agents through a unified execution workflow.

**Capabilities:**
- Creates test plans based on selected agents and testing inputs.
- Executes agents in a defined order.
- Supports AI-generated and user-defined functionality workflows.
- Integrates time simulation with functionality testing.
- Maintains shared context containing completed agent results.
- Handles execution failures and retries.
- Preserves structured failure analysis in the final execution response.
- Passes agent results to the Report Agent for report generation.

### 5. Report Agent

Generates structured testing reports by consolidating results from the executed agents.

**Capabilities:**
- Generates an executive summary of the testing execution.
- Consolidates findings and recommendations.
- Classifies findings by severity.
- Summarizes agent execution statistics.
- Identifies positive website characteristics and strengths.
- Produces structured report data for storage and retrieval.

**Report persistence:**
- Stores generated reports in the configured SQL database (SQLite for the local setup below; PostgreSQL can be used as an alternative).
- Supports retrieving a list of previously generated reports.
- Supports retrieving an individual report using its report ID.

## Shared AI Service

Aspen uses a shared Gemini LLM service through LangChain.

**Capabilities:**
- Text generation.
- Structured output generation using Pydantic schemas.
- Multimodal requests with screenshots.
- Request timeouts and retry handling.
- Exponential backoff for retryable failures.
- Graceful handling of quota exhaustion and temporary service unavailability.

The shared service provides consistent LLM integration and error handling across the implemented agents.

## API Endpoints

| Endpoint | Method | Description |
|---|---|---|
| `/health` | GET | Health check |
| `/api/auth/register` | POST | User registration |
| `/api/auth/login` | POST | User authentication |
| `/api/tests/run-custom-test` | POST | Functionality testing |
| `/api/tests/run-uiux-test` | POST | UI/UX analysis |
| `/tests/run-orchestration-test` | POST | Multi-agent orchestration |
| `/tests/reports` | GET | Retrieve saved reports |
| `/tests/reports/{report_id}` | GET | Retrieve an individual report |

Swagger documentation: `http://127.0.0.1:8000/docs`

## Testing and Verification

The implemented agents and orchestration workflow have been tested using real browser execution and Gemini integration.

**Integration testing covered:**
- Gemini-generated functionality test plans.
- Browser navigation, clicking, form filling, and screenshot capture.
- UI/UX analysis across all three viewport configurations.
- AI-powered website exploration and evaluation.
- Simulated time advancement.
- Multi-agent execution through orchestration.
- Failure detection and AI-generated failure diagnosis.
- Propagation of structured failure analysis through orchestration.
- Gemini retry and fallback behaviour.
- Report generation and severity classification.
- Report persistence in PostgreSQL.
- Report listing and individual report retrieval.

### UI/UX Agent Testing

Testing was conducted using:
- A controlled HTML page containing deliberately introduced UI/UX issues.
- Wikipedia (`https://www.wikipedia.org/`).
- SauceDemo (`https://www.saucedemo.com/`).

**Controlled test results:**

| Metric | Count |
|---|---:|
| Total findings | 13 |
| High | 2 |
| Medium | 7 |
| Low | 4 |

Testing covered all three viewport configurations. Screenshot generation and browser cleanup were also verified.

### Orchestration and Report Testing

An integrated execution was conducted using SauceDemo with the Functionality, Time Simulation, and UI/UX agents.

The execution verified:
- Successful execution of all three selected agents.
- Functionality workflow execution and screenshot capture.
- Simulated time advancement.
- UI/UX exploration and evaluation.
- Consolidation of agent results.
- Generation of a structured report.
- Storage and retrieval of the generated report from PostgreSQL.

## Local Setup and Execution

Aspen runs as two local services:

- **Backend:** FastAPI and SQLite at `http://127.0.0.1:8000`.
- **Frontend:** React and Vite at `http://localhost:5173`.

The instructions below use Windows PowerShell. Install Python 3.10 or newer,
Node.js with npm, and Git before starting.

### 1. Clone the repository

```powershell
git clone <repository-url>
cd Aspen
```

### 2. Create and configure `backend/.env`

Copy the example file from the repository root only if you do not already have
a local `.env` file:

```powershell
if (-not (Test-Path backend\.env)) {
    Copy-Item backend\.env.example backend\.env
}
```

Edit `backend/.env` with a text editor. For the local SQLite setup, set:

```dotenv
APP_ENV=development
DATABASE_URL=sqlite:///./aspen.db
FRONTEND_URL=http://localhost:5173
FRONTEND_BASE_URL=http://localhost:5173
```

The database URL is relative to the backend working directory. Running the
backend commands below from `backend/` creates/uses `backend/aspen.db`; SQLite
does not require a separate database server. Keep `.env` and all credentials
private. The development `SECRET_KEY` default is not suitable for deployment.

#### GitHub OAuth (optional)

Create a GitHub OAuth App in GitHub Developer Settings and register these exact
values:

| GitHub OAuth App field | Local value |
|---|---|
| Homepage URL | `http://localhost:5173` |
| Authorization callback URL | `http://127.0.0.1:8000/api/auth/github/callback` |

Put the app's credentials in `backend/.env`:

```dotenv
GITHUB_CLIENT_ID=your_github_client_id
GITHUB_CLIENT_SECRET=your_github_client_secret
GITHUB_REDIRECT_URI=http://127.0.0.1:8000/api/auth/github/callback
FRONTEND_URL=http://localhost:5173
FRONTEND_BASE_URL=http://localhost:5173
```

`FRONTEND_URL` is used for login and password-reset redirects;
`FRONTEND_BASE_URL` configures the allowed frontend origin. Keep both aligned.
For deployment, register the deployed callback URL and use the matching HTTPS
frontend origins.

#### Password reset email (optional)

Configure these settings to send reset links through an SMTP provider:

```dotenv
SMTP_HOST=your_smtp_host
SMTP_PORT=587
SMTP_USERNAME=your_smtp_username
SMTP_PASSWORD=your_smtp_password
SMTP_FROM=Aspen <no-reply@example.com>
SMTP_USE_TLS=true
```

`SMTP_FROM_EMAIL` is also supported as a fallback sender address when
`SMTP_FROM` is empty. If `SMTP_HOST` is left empty, Aspen logs the password-reset
link in the backend terminal instead of sending email. Treat that link as a
secret: it contains a reset token. Tokens expire after
`PASSWORD_RESET_EXPIRE_MINUTES` (30 minutes by default) and can only be used
once.

#### Gemini and other optional integrations

Set `GEMINI_API_KEY` in `backend/.env` to enable Gemini-powered test planning and
analysis. `GEMINI_MODEL` defaults to `gemini-3.5-flash-lite`. Google sign-in is
optional; configure `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and
`GOOGLE_REDIRECT_URI` if you enable it. The redirect URI defaults to
`http://127.0.0.1:8000/api/auth/google/callback`. The current application
settings use `GEMINI_API_KEY`; `GOOGLE_API_KEY` in the example file is not a
substitute for it.

### 3. Install backend dependencies and migrate the database

In PowerShell from the repository root:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
alembic upgrade head
```

If PowerShell prevents virtual-environment activation, follow your machine's
Python execution-policy guidance or run the environment's Python directly.
Alembic applies the schema migrations to the configured database.

### 4. Start the backend

Keep the virtual environment active and run this from `backend/`:

```powershell
uvicorn app.main:app --reload --port 8000
```

The API is at `http://127.0.0.1:8000`; interactive API documentation is at
`http://127.0.0.1:8000/docs`.

### 5. Install and start the frontend

Open a second PowerShell terminal at the repository root:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. In development, the frontend defaults to the API
at `http://127.0.0.1:8000`. To override it, create `frontend/.env` and set
`VITE_API_BASE_URL=http://127.0.0.1:8000`. The production bundle can be checked
with `npm run build`.

### 6. Quick verification

1. With both services running, open `http://127.0.0.1:8000/docs` and confirm
   the API documentation loads.
2. Open `http://localhost:5173`, create an account with email and password,
   then sign in with those credentials.
3. Use **Forgot password**. With SMTP configured, check the recipient inbox.
   Without SMTP, find the reset link in the backend terminal and open it before
   it expires; then set a new password and sign in again.
4. If GitHub OAuth is configured, use the GitHub sign-in option and confirm
   GitHub returns to the local Aspen frontend.
5. From the frontend, submit a test run against a website you are authorized
   to test. Gemini-powered planning and analysis require `GEMINI_API_KEY`.
   Test runs and saved targets are stored in the browser's local storage.

To use PostgreSQL instead of SQLite, start the optional Compose database with
`docker compose up -d db` and set `DATABASE_URL` to a matching PostgreSQL
connection string in `backend/.env`.
