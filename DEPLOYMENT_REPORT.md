# Task Tracker — Deployment Report

## 1. Project Objective and Deployment Scope

**Objective:** Deliver a reproducible local deployment of the existing Task Tracker application on the virtual machine, alongside offline AWS deployment preparation and validation, strictly following `DEPLOYMENT_SPEC.md`.

- **Completed (Local Deployment & Offline Prep):** Reproducible local PostgreSQL + Python HTTP adapter + React/Vite execution, targeted backend/frontend code quality fixes, stdlib automated unit and integration tests, Lambda zip packaging fixes, offline Terraform validation, and updated documentation.
- **Deferred (Live AWS Deployment):** Actual AWS resource provisioning (`terraform apply`), S3 uploads, CloudFront invalidations, live Lambda updates, authentication/authorization, network/VPC/TLS changes, CI/CD, and containerization.

---

## 2. Baseline and Implementation Commit References

| Milestone | Branch | Commit Hash |
|---|---|---|
| **Upstream source** (`becloudready/workshops@master`, `workshops/fullstack-aws/projects/Optional_TakeHome_Challenges/01-task-tracker`) | `master` | `e0a1e4c5edbe30828ae5305aade1f02860fdb56a` |
| **Phase 1 baseline** (`Initial baseline: Original Task Tracker application`) | `main` | `1545765eb842c9020c1d8d75a69d9e2a757d1505` |
| **Phase 2–3 approved specification** (`Add deployment specification (DEPLOYMENT_SPEC.md)`) | `main` | `51e71eb375143190b2a0eb71ea075e0f11122762` |
| **Phase 4 implementation** (`Implement local deployment, code quality fixes, tests, and AWS offline prep`) | `devin/1797492382-local-deployment` | `670dc0fed1b02ac1facbe07400c6b9526ae231d5` |

---

## 3. Summary of Changes Mapped to Specification Requirements

| Requirement IDs | Affected Files | Change Summary |
|---|---|---|
| `DR-01`, `DR-02` | `backend/local_server.py` | Added minimal Python stdlib `http.server` adapter listening on `127.0.0.1:${PORT:-8000}`, translating HTTP requests to API Gateway HTTP API v2 (`2.0`) events and invoking `lambda_handler` directly. |
| `QR-01`, `QR-03`, `QR-04` (`FR-01`–`FR-06`) | `backend/lambda_function.py`, `backend/requirements.txt` | Added `try/finally` `conn.close()`, lazy `PG_*` env-var reads, strict `/tasks/{id}` single-segment routing, JSON/title/enum validation preserving partial `PUT` updates, generic `500` error responses, removed unused `timezone` import, and pinned `scramp<1.5.0`. |
| `QR-02` | `frontend/src/api.js`, `frontend/src/App.jsx`, `frontend/src/components/TaskForm.jsx` | Checked `res.ok` and threw server errors in `api.js`; wrapped `handleStatusChange`/`handleDelete` in `try/catch` without mutating UI state on failure; cleared `error` on success; reset `TaskForm` inputs only after `onSubmit` succeeds. |
| `TR-01`, `TR-02` | `backend/tests/test_lambda_function.py`, `backend/tests/test_local_integration.py` | Added Python stdlib `unittest` suite (9 mocked unit tests + live PostgreSQL/HTTP adapter integration test). |
| `DR-04`, `DR-05`, `DR-06` | `deploy.sh`, `build-lambda-pkg.py`, `terraform/main.tf`, `README.md` | Made `deploy.sh` executable (`0755`), fixed zip archive root and stale zip removal, added `npm ci` guard, fixed double `https://`; added `source_code_hash` on `aws_lambda_function.api`; fixed `build.py` references; updated `README.md` with local setup, test commands, `deploy.sh`, and accurate outputs/structure. |

---

## 4. Acceptance Criteria Results

### Locally Verifiable Acceptance Criteria
| ID | Status | Supporting Evidence |
|---|---|---|
| **AC-L01** | **PASS** | Clean-checkout setup from `README.md` (`venv` + `pip install -r backend/requirements.txt`, `npm install`) started local PostgreSQL 14, `backend/local_server.py` (`:8000`), and Vite (`:5173`) using `PG_*` env vars; `git grep` confirmed zero hardcoded credentials. |
| **AC-L02** | **PASS** | Live PostgreSQL integration test (`TR-02`) passed (CRUD, partial `PUT`, `400`/`404`, persistence across adapter restart, `0` leaked connections); Chrome verification confirmed create, `todo -> in-progress` move, full page reload persistence, and delete. |
| **AC-L03** | **PASS** | 9/9 unit tests in `backend/tests/test_lambda_function.py` passed (`0.007s`) in a clean virtualenv without `PG_*` set, covering `conn.close()` on success/error, strict routing, partial `PUT` validation, and sanitized `500` responses. |
| **AC-L04** | **PASS** | Verified in Chrome with backend stopped: status update displayed `Failed to update task: Request failed (500)` without moving the card; create displayed `Failed to create task: Request failed (500)` while retaining `"Unsaved Task"` in `TaskForm`; restarting backend and retrying succeeded and cleared the alert. |
| **AC-L05** | **PASS** | Clean-checkout `npm run build` passed (`1.55s`); `python3 build-lambda-pkg.py` created `backend/lambda.zip` (607 KB) with root-level `lambda_function.py`, `pg8000/`, and `scramp/`; `deploy.sh` is `0755`, passed `bash -n`, and its zip step produced a root-level archive. |
| **AC-L06** | **PASS** | `terraform fmt -check`, `terraform init -backend=false`, and `terraform validate` passed (`Success! The configuration is valid.`) in a clean checkout. |
| **AC-L07** | **PASS** | `README.md` matches actual repository files, local setup commands, `deploy.sh` usage, Terraform outputs (`lambda_function_name`, 8-char suffix), and Terraform-managed Lambda env vars; no stale `build.py` references remain. |

### AWS-Access-Required Acceptance Criteria
| ID | Status | Notes |
|---|---|---|
| **AC-A01** | **DEFERRED** | Requires live AWS account, reachable PostgreSQL host, and `lambda_role_arn` for `terraform apply`. |
| **AC-A02** | **DEFERRED** | Requires provisioned AWS Lambda, S3 bucket, and CloudFront distribution for `./deploy.sh`. |
| **AC-A03** | **DEFERRED** | Requires live `cloudfront_url` and remote PostgreSQL instance. |

---

## 5. Automated Testing and Independent Review Results

- **Unit Tests (`TR-01`)**: `python3 -m unittest discover -s backend/tests -v` — **9/9 PASS** (`0.007s` in clean virtualenv without `PG_*` env vars; integration test cleanly skipped when `RUN_INTEGRATION_TESTS` is unset).
- **Live PostgreSQL Integration Test (`TR-02`)**: `RUN_INTEGRATION_TESTS=1 python3 -m unittest discover -s backend/tests -v` — **10/10 PASS** (`1.320s`), verifying CRUD, partial `PUT`, `400`/`404`, persistence across server restart, and `0` idle leaked connections in `pg_stat_activity`.
- **Offline Build, Packaging & IaC Checks (`TR-03`)**: `npm run build` (**PASS**), `python3 build-lambda-pkg.py` + `unzip -l` root-level check (**PASS**), `bash -n deploy.sh` + `test -x deploy.sh` (**PASS**), `terraform fmt -check` + `terraform init -backend=false` + `terraform validate` (**PASS**).
- **Independent Phase 5 Review**: **APPROVED** — All seven local acceptance criteria (`AC-L01`–`AC-L07`) independently verified from a clean checkout with **0 confirmed defects** and no regressions.

---

## 6. Approved Deviations and Justifications

1. **Deferred CloudFront `403 -> 200 /index.html` error response (`DR-05(b)`)**: Intentionally skipped in `terraform/main.tf` per Phase 4/5 direction to keep Terraform edits strictly limited to `source_code_hash` and the `build-lambda-pkg.py` comment.
2. **Transitive dependency pin (`scramp<1.5.0`) in `backend/requirements.txt`**: Added because `pg8000==1.31.2` does not cap `scramp`, and `scramp 1.5.0` removed `make_channel_binding`, breaking PostgreSQL authentication both locally and in `backend/lambda.zip`.

---

## 7. Outstanding AWS Deployment Requirements and Limitations

Before running live AWS deployment (`AC-A01`–`AC-A03`), the following external prerequisites and known limitations remain:

- **External prerequisites**: Configured AWS CLI credentials/permissions; a running PostgreSQL instance (EC2 or RDS) reachable from Lambda on port `5432` with the target database pre-created; a pre-created IAM Lambda execution role ARN (`lambda_role_arn`); required Terraform variables (`student_name`, `postgres_host`, `postgres_user`, `postgres_password`, `created_date`, `lambda_role_arn`).
- **Known deferred limitations**:
  - CloudFront maps only `404` (not `403`) to `/index.html`; deep-link refreshes on private S3 + OAC without `s3:ListBucket` may return `403`.
  - S3 bucket lacks `force_destroy`, so the bucket must be emptied before `terraform destroy`.
  - No API authentication/authorization, wildcard CORS (`*`), no Lambda VPC placement or PostgreSQL TLS (`ssl_context`), plaintext DB password in local `terraform.tfstate`/Lambda env vars, and local-only Terraform state.

---

## 8. Final Local Deployment Readiness Assessment

**Local Deployment Status: READY (Verified & Approved).**  
The Task Tracker application builds, runs, persists data to PostgreSQL, handles errors safely in both backend and frontend, and passes all unit, integration, browser, packaging, and offline Terraform checks from a clean checkout. Live AWS deployment remains **DEFERRED** pending AWS account access and external prerequisites.
