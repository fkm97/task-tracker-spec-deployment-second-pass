# Task Tracker — Deployment Specification

**Baseline commit:** `1545765eb842c9020c1d8d75a69d9e2a757d1505` (`main`)  
**Upstream source:** `becloudready/workshops@e0a1e4c5edbe30828ae5305aade1f02860fdb56a` (`workshops/fullstack-aws/projects/Optional_TakeHome_Challenges/01-task-tracker`)

---

## 1. Project Objective and Scope

**Objective:** Deliver a reproducible local deployment of the existing Task Tracker application on the virtual machine, alongside AWS deployment preparation and offline validation, using minimal targeted fixes to the Phase 1 baseline.

**In Scope:**
- Preserving existing Kanban task management functionality and PostgreSQL persistence.
- Adding a minimal local HTTP adapter (Python standard library) to run the existing Lambda handler locally without duplicating business logic.
- Fixing confirmed Phase 1 defects in backend connection lifecycle, input validation/error handling, frontend API error handling, Lambda packaging (`deploy.sh`), Terraform configuration, and documentation.
- Adding minimal automated regression tests using existing tools and standard libraries.
- Offline validation of AWS artifacts (`build-lambda-pkg.py`, `deploy.sh` packaging, `terraform validate`, `npm run build`).

**Out of Scope:** Actual AWS provisioning/deployment, authentication/authorization, network/VPC/TLS redesign, CI/CD pipelines, containerization, and unrelated refactoring (see Section 9).

---

## 2. Existing Architecture

The application consists of three layers preserved unchanged in structure:

1. **Frontend (`frontend/`)**: React 18 SPA built with Vite 6, Material UI v5, and `react-responsive`. Renders a 3-column Kanban board (`Todo`, `In Progress`, `Done`) and communicates with the backend via `fetch` (`frontend/src/api.js`) using `VITE_API_URL` (empty string in local dev, relying on Vite's `/tasks` proxy to `http://localhost:8000` in `frontend/vite.config.js`).
2. **Backend (`backend/`)**: Single Python 3.12 AWS Lambda handler (`backend/lambda_function.py`) expecting API Gateway HTTP API v2 (`payload_format_version = "2.0"`) events (`requestContext.http.method`, `rawPath`, `body`). Exposes `GET /tasks`, `POST /tasks`, `PUT /tasks/{id}`, `DELETE /tasks/{id}`, and `OPTIONS`.
3. **Database**: External PostgreSQL instance accessed via pure-Python `pg8000.native` using `PG_HOST`, `PG_PORT`, `PG_DATABASE`, `PG_USER`, and `PG_PASSWORD`. Auto-creates the `tasks` table (`id`, `title`, `description`, `priority`, `status`, `created_at`) on first request.
4. **AWS Infrastructure & Packaging (`terraform/`, `build-lambda-pkg.py`, `deploy.sh`)**: Terraform provisions a private S3 bucket, CloudFront distribution with OAC, Lambda function (`python3.12`), and API Gateway HTTP API v2.

---

## 3. Environment and Dependency Requirements

| Component | Requirement | Source |
|---|---|---|
| **Node.js & npm** | Node.js `^18 \|\| ^20 \|\| >=22` and `npm` | `frontend/package-lock.json` (`vite 6.4.3`) |
| **Frontend packages** | `react ^18.3.1`, `react-dom ^18.3.1`, `@mui/material ^5.15.18`, `@mui/icons-material ^5.15.18`, `@emotion/react ^11.11.4`, `@emotion/styled ^11.11.5`, `react-responsive ^10.0.0`; dev: `vite ^6.4.3`, `@vitejs/plugin-react ^4.3.1` | `frontend/package.json` |
| **Python & Backend** | Python 3.12+, `pip`, `pg8000==1.31.2` | `backend/requirements.txt`, `terraform/main.tf` |
| **PostgreSQL** | Local or reachable PostgreSQL server with pre-created database (default `tasktracker`) and user credentials supplied via environment variables (`PG_HOST`, `PG_PORT`, `PG_DATABASE`, `PG_USER`, `PG_PASSWORD`) — no hardcoded credentials | `backend/lambda_function.py` |
| **AWS / IaC Tools (Offline Prep)** | Terraform CLI (`hashicorp/aws 5.100.0`, `hashicorp/random 3.9.0`), `zip` CLI (for `deploy.sh`), AWS CLI (required only when deploying to AWS) | `terraform/.terraform.lock.hcl`, `deploy.sh` |

---

## 4. Functional Requirements (FR)

| ID | Type | Phase 1 Ref | Requirement | Expected Outcome | Verification Method |
|---|---|---|---|---|---|
| **FR-01** | Existing | Baseline architecture | Retrieve all tasks via `GET /tasks`, ordered by `id`, and render them in the Kanban board columns (`todo`, `in-progress`, `done`). | HTTP `200` with `{"tasks": [...]}`; UI renders each task in its matching column with accurate column counts. | `curl` `GET /tasks` + browser/UI inspection or automated API test. |
| **FR-02** | Existing | Baseline architecture | Create a task via `POST /tasks` with `title` (required, non-empty), optional `description` (default `""`), and optional `priority` (default `"medium"`). | HTTP `201` with `{"task": {id, title, description, priority, status: "todo", created_at}}`; new card appears in `Todo`. | `curl` `POST /tasks` + UI form submission check. |
| **FR-03** | Existing | Baseline architecture | Partially or fully update a task's allowed fields (any non-empty subset of `title`, `description`, `priority`, `status`) via `PUT /tasks/{id}` and transition statuses in the UI (`todo <-> in-progress <-> done`). | HTTP `200` with `{"updated": "<id>"}` updating only the provided fields; UI moves card to target column. Non-existent or non-integer `{id}` returns HTTP `404`. | `curl` `PUT /tasks/{id}` (partial update, full update, invalid ID) + UI menu transition check. |
| **FR-04** | Existing | Baseline architecture | Delete a task via `DELETE /tasks/{id}` and from the UI card menu. | HTTP `200` with `{"deleted": "<id>"}`; card is removed from UI. Non-existent or non-integer `{id}` returns HTTP `404`. | `curl` `DELETE /tasks/{id}` (valid + invalid ID) + UI delete check. |
| **FR-05** | Existing | Baseline architecture | Handle CORS preflight (`OPTIONS`) and unknown routes. | `OPTIONS` returns HTTP `200` with CORS headers; unmatched routes return HTTP `404` with JSON error. | `curl -X OPTIONS` and `curl /unknown` assertions. |
| **FR-06** | Existing | Baseline architecture | Persist tasks in PostgreSQL and auto-create the `tasks` table on first invocation if absent. | Tasks survive backend restart and browser reload; `tasks` table is created automatically on a fresh database. | Restart local backend, reload `GET /tasks`, and verify persisted rows in PostgreSQL. |

---

## 5. Deployment Requirements (DR)

| ID | Type | Phase 1 Ref | Requirement | Expected Outcome | Verification Method |
|---|---|---|---|---|---|
| **DR-01** | Required Fix | Local readiness (DB prerequisite) | Provide a reproducible local PostgreSQL setup documented in `README.md` using environment variables (`PG_HOST`, `PG_PORT`, `PG_DATABASE`, `PG_USER`, `PG_PASSWORD`) without hardcoding secrets in tracked files. | Local PostgreSQL accepts connections from the backend using env vars; no credentials appear in git-tracked files. | Connect via backend with exported env vars; `git grep` confirms no hardcoded passwords. |
| **DR-02** | Required Fix | Confirmed: No local backend server (`frontend/vite.config.js:6-10`) | Add a minimal local HTTP adapter using Python's standard library (`http.server`) that listens on `localhost:8000` (configurable via `PORT`), converts HTTP requests to API Gateway HTTP API v2 payloads, and invokes `backend/lambda_function.lambda_handler` directly. | Frontend Vite proxy (`/tasks` -> `http://localhost:8000`) communicates end-to-end with `lambda_handler` without duplicating business logic or adding third-party frameworks. | Start adapter on port `8000`, run `GET`/`POST`/`PUT`/`DELETE` through both `:8000` and Vite dev server (`:5173`). |
| **DR-03** | Existing | Local readiness (Frontend) | Run the React frontend locally via `npm install` and `npm run dev`, and build production static assets via `npm run build`. | Vite dev server serves the app and proxies `/tasks` to the local adapter; `npm run build` outputs `frontend/dist/` with zero errors. | Run `npm install`, `npm run build`, and verify live UI against local backend on `npm run dev`. |
| **DR-04** | Required Fix | Confirmed: Broken Lambda zip & secondary `deploy.sh` bugs (`deploy.sh:21-67`) | Fix `deploy.sh`: (a) make executable (`0755`), (b) remove stale `backend/lambda.zip` and zip from inside `$BUILD_DIR` so `lambda_function.py` is at archive root, (c) ensure frontend dependencies exist before `npm run build` (e.g., `npm ci` / `npm install` when `node_modules` is absent), (d) remove duplicate `https://` prefix on line 67. Verify `build-lambda-pkg.py` also produces a valid root-level `backend/lambda.zip`. | Both `build-lambda-pkg.py` and `deploy.sh` packaging logic produce `backend/lambda.zip` with `lambda_function.py` and `pg8000/` at archive root; `deploy.sh` passes `bash -n` and has execute bit set. | Run `python3 build-lambda-pkg.py`, inspect `unzip -l backend/lambda.zip` for top-level `lambda_function.py` and `pg8000/`; verify `deploy.sh` with `bash -n`, `test -x deploy.sh`, and isolated zip-step check. |
| **DR-05** | Required Fix | Confirmed: Terraform Lambda & CloudFront defects (`terraform/main.tf:62-142`) | Fix essential confirmed Terraform defects in `terraform/main.tf`: (a) add `source_code_hash = filebase64sha256("${path.module}/../backend/lambda.zip")` on `aws_lambda_function.api`, (b) add CloudFront `custom_error_response` for `403 -> 200 /index.html` (for private S3 + OAC SPA routing). | Terraform configuration is syntactically and semantically valid offline and resolves the functional Lambda and SPA routing IaC defects without altering AWS architecture. | Run `terraform fmt -check`, `terraform init -backend=false`, and `terraform validate` in `terraform/`. |
| **DR-06** | Required Fix | Confirmed: Documentation inconsistencies (`README.md`, `build-lambda-pkg.py:2-8`, `terraform/main.tf:120`) | Update `README.md` and inline script comments: remove contradictory manual Lambda env-var instructions (note Terraform manages them), add reproducible local deployment instructions, document `deploy.sh` usage and `lambda_function_name` output, fix `build.py` -> `build-lambda-pkg.py` references, update Project Structure and 8-char suffix example. | Documentation matches the actual files, commands, outputs, and local/AWS workflows. | Manual diff review against repo files and dry-run execution of documented local commands. |

---

## 6. Code Quality Requirements (QR)

| ID | Type | Phase 1 Ref | Requirement | Expected Outcome | Verification Method |
|---|---|---|---|---|---|
| **QR-01** | Required Fix | Confirmed: DB connection leak (`backend/lambda_function.py:62-86`) | Close the `pg8000.native.Connection` in a `finally` block on every `lambda_handler` invocation (both success and error paths). | No PostgreSQL connections remain leaked after requests complete or fail. | Unit test asserting `conn.close()` is called on success and exception paths; check `pg_stat_activity` after local requests. |
| **QR-02** | Required Fix | Confirmed: Frontend error handling gaps (`frontend/src/api.js`, `App.jsx`, `TaskForm.jsx`) | (a) Check `res.ok` in `frontend/src/api.js` and throw an `Error` with server error detail on non-2xx responses; (b) wrap `handleStatusChange` and `handleDelete` in `try/catch` in `App.jsx`, updating UI state only on success and surfacing errors via `Alert`; (c) clear `error` state on successful requests; (d) reset `TaskForm` fields only after `onSubmit` succeeds (keep input on failure). | Failed API calls display an error alert, do not corrupt local UI state, and preserve unsaved form input; subsequent successful calls clear stale error alerts. | Frontend build (`npm run build`) + local negative-path test (stop backend or trigger 400/404 and verify UI behavior). |
| **QR-03** | Required Fix | Confirmed: Weak input validation & path matching (`backend/lambda_function.py:70-123`) | (a) Return HTTP `400` on invalid JSON body or non-string/blank `title` (on create, and on update when `title` is provided); (b) preserve partial updates on `PUT /tasks/{id}` (validate only fields present in the request body; return `400` if no valid fields are supplied); (c) validate provided `priority` in `{"low", "medium", "high"}` and provided `status` in `{"todo", "in-progress", "done"}`, returning HTTP `400` on invalid values; (d) match `/tasks/{id}` strictly (single path segment after `/tasks/`, rejecting nested paths like `/tasks/foo/123` with `404`); (e) remove unused `timezone` import. | Invalid payloads and malformed routes are rejected deterministically with `400`/`404` while partial task updates continue to work without requiring omitted fields. | Automated `unittest` cases covering partial `PUT` updates, invalid JSON, null/blank title, invalid priority/status, and nested `/tasks/foo/123` paths. |
| **QR-04** | Required Fix | Confirmed: Raw error leakage & import-time env coupling (`backend/lambda_function.py:7-11,84-86`) | (a) Return a generic JSON error (`{"error": "Internal server error"}`) on unexpected HTTP `500` exceptions while logging full details server-side; (b) read `PG_*` environment variables lazily in `get_connection()` rather than at module import time so `lambda_function` can be imported cleanly in tests. | Unhandled exceptions do not expose internal DB/host/SQL details to clients; importing `lambda_function` without `PG_*` set succeeds. | Unit test simulating DB exception (asserts generic 500 body) and importing `lambda_function` with `PG_*` unset. |

---

## 7. Testing Requirements (TR)

| ID | Type | Phase 1 Ref | Requirement | Expected Outcome | Verification Method |
|---|---|---|---|---|---|
| **TR-01** | Required Fix | Confirmed: No automated tests | Add a Python `unittest` suite (standard library only, no new dependencies) testing `backend/lambda_function.py` with mocked DB connections: CRUD happy paths, `OPTIONS`/404 routing, strict `/tasks/{id}` matching, input validation (400s), generic 500 error response, and `conn.close()` cleanup on success and error. | All unit tests pass via `python3 -m unittest discover`. | Run `python3 -m unittest discover -s backend/tests -v` (or chosen test path) and confirm exit code `0`. |
| **TR-02** | Required Fix | Confirmed: No automated tests | Run an end-to-end local integration verification against a live local PostgreSQL instance and the local HTTP adapter covering `GET`, `POST`, `PUT`, `DELETE`, invalid input (`400`), missing task (`404`), and persistence across adapter restart. | All HTTP status codes, JSON payloads, and DB persistence checks pass with zero leaked connections. | Automated Python/shell smoke script or `unittest` integration run against `http://localhost:8000` and PostgreSQL. |
| **TR-03** | Required Fix | Confirmed: No automated tests / build validation | Verify frontend build (`npm run build`), Lambda packaging (`python3 build-lambda-pkg.py` + zip layout check), `deploy.sh` syntax (`bash -n`), and Terraform offline validation (`terraform fmt -check`, `terraform init -backend=false`, `terraform validate`). | All build, packaging, syntax, and IaC checks succeed with exit code `0`. | Execute each command and confirm exit code `0` and expected artifacts. |

---

## 8. Acceptance Criteria

### Locally Verifiable Acceptance Criteria (Required for Implementation & Validation Sign-Off — Phases 4–5)

| ID | Covers | Criterion |
|---|---|---|
| **AC-L01** | DR-01, DR-02, DR-03 | Local PostgreSQL, local HTTP adapter (`:8000`), and Vite frontend (`:5173`) start cleanly using environment variables with zero hardcoded credentials. |
| **AC-L02** | FR-01..FR-06, TR-02 | End-to-end local integration verification against live PostgreSQL and the HTTP adapter passes for `GET`, `POST`, partial/full `PUT`, `DELETE`, `400`/`404` cases, and persistence across backend restart (with zero leaked DB connections); creating, viewing, moving (`todo` -> `in-progress` -> `done`), and deleting tasks work in the browser. |
| **AC-L03** | QR-01, QR-03, QR-04, TR-01 | `python3 -m unittest` passes all backend unit tests, confirming connection cleanup, strict route/input validation, and sanitized 500 responses. |
| **AC-L04** | QR-02 | Simulated API failures in the UI display an error alert, keep task state consistent with the backend, retain `TaskForm` input on failure, and clear the alert on next success. |
| **AC-L05** | DR-03, DR-04, TR-03 | `npm run build` succeeds; `python3 build-lambda-pkg.py` produces `backend/lambda.zip` with `lambda_function.py` and `pg8000/` at archive root; `deploy.sh` is executable, passes `bash -n`, and its zip command produces a root-level archive. |
| **AC-L06** | DR-05, TR-03 | `terraform fmt -check`, `terraform init -backend=false`, and `terraform validate` pass with zero errors. |
| **AC-L07** | DR-06 | `README.md` accurately documents local setup, AWS setup, `deploy.sh`, and project structure with no contradictory instructions or stale `build.py` references. |

### AWS-Access-Required Acceptance Criteria (Deferred — Requires Live AWS Account)

| ID | Covers | Criterion |
|---|---|---|
| **AC-A01** | DR-05 | `terraform apply` provisions S3, CloudFront (with OAC and 403/404 SPA fallback), Lambda (`python3.12`), and API Gateway HTTP API v2 against a reachable PostgreSQL instance and valid `lambda_role_arn`. |
| **AC-A02** | DR-04 | `./deploy.sh backend` updates the live Lambda function and `GET /tasks` succeeds without `ImportModuleError`; `./deploy.sh frontend` syncs `dist/` to S3 and invalidates CloudFront. |
| **AC-A03** | FR-01..FR-06, DR-05 | Opening `cloudfront_url` loads the SPA over HTTPS, deep-link refreshes return `200 /index.html`, and full task CRUD persists to the remote PostgreSQL instance. |

---

## 9. Explicit Exclusions

The following items are **explicitly deferred** and must not be implemented in this workflow (Phases 4–6):

- **Actual AWS resource provisioning** (`terraform apply`, S3 uploads, CloudFront invalidations, live Lambda updates).
- **Authentication and authorization redesign** (Cognito, JWT, API keys, user accounts).
- **Network and security architecture changes** (VPC/subnet/NAT placement for Lambda, PostgreSQL TLS/`ssl_context` provisioning, Secrets Manager/KMS integration, CORS origin lock-down beyond current config).
- **CI/CD pipelines** (GitHub Actions workflows, automated deployment runners).
- **Containerization** (Dockerfiles, Docker Compose).
- **Unnecessary AWS infrastructure changes & unrelated refactoring** (S3 `force_destroy`, removing unused `aws_s3_bucket_website_configuration`, remote Terraform state backend, replacing CloudFront `forwarded_values` with managed cache policies, adding `random_id` suffix to Lambda/API Gateway names, framework migrations, new task features, or DB migration frameworks/locks for concurrent cold-start `CREATE TABLE`).
