Task Tracker: Capstone Project
==============================

A full-stack serverless task management app built with React, Python Lambda, PostgreSQL, and deployed on AWS.

Architecture
------------

The app is split into two independent flows:


**Architecture Flow view**
```
                        ┌─────────────────────┐
                        │    User's Browser    │
                        └──────────┬──────────┘
                                   │
               ┌───────────────────┴───────────────────┐
               │ Page Load                             │ API Calls
               ▼                                       ▼
      ┌─────────────────┐                  ┌─────────────────────┐
      │   CloudFront    │                  │    API Gateway      │
      │   (CDN / HTTPS) │                  │    (HTTP API)       │
      └────────┬────────┘                  └──────────┬──────────┘
               │                                      │
               ▼                                      ▼
      ┌─────────────────┐                  ┌─────────────────────┐
      │   Amazon S3     │                  │   AWS Lambda        │
      │ (React app      │                  │   (Python handler)  │
      │  static files)  │                  └──────────┬──────────┘
      └─────────────────┘                             │
                                                      ▼
                                           ┌─────────────────────┐
                                           │  PostgreSQL on EC2  │
                                           │   (task data store) │
                                           └─────────────────────┘
```

Tech Stack
----------

| Layer | Technology |
|-------|-----------|
| Frontend | React.js + Material UI + React Responsive |
| Backend | Python (AWS Lambda) |
| Database | PostgreSQL on EC2 |
| Infrastructure | Terraform |
| Hosting | S3 + CloudFront + Lambda + API Gateway |
| Deployment | Shell Script |

Features
--------

- View all tasks in a Kanban board (Todo / In Progress / Done)
- Add a new task with title, description, and priority
- Update task status with one click
- Delete a task
- Responsive: works on mobile and desktop

Project Structure
-----------------

```
task-tracker/
├── frontend/                  ← React app
│   ├── index.html
│   ├── src/
│   │   ├── main.jsx
│   │   ├── App.jsx
│   │   ├── api.js
│   │   └── components/
│   │       ├── TaskBoard.jsx
│   │       ├── TaskCard.jsx
│   │       └── TaskForm.jsx
│   ├── package.json
│   ├── package-lock.json
│   └── vite.config.js
├── backend/                   ← Lambda function & local adapter
│   ├── lambda_function.py
│   ├── local_server.py
│   ├── requirements.txt
│   └── tests/
│       ├── test_lambda_function.py
│       └── test_local_integration.py
├── terraform/                 ← AWS infrastructure
│   ├── .terraform.lock.hcl
│   ├── main.tf
│   ├── variables.tf
│   └── outputs.tf
├── build-lambda-pkg.py        ← Cross-platform Lambda zip builder
├── deploy.sh                  ← Post-Terraform backend/frontend deploy script
├── DEPLOYMENT_SPEC.md         ← Deployment specification
└── .gitignore
```

Local Development
-----------------

### Prerequisites

- Node.js 18+ (`^18 || ^20 || >=22`) and `npm`
- Python 3.12+ and `pip`
- Local PostgreSQL server running with a database created (default `tasktracker`)

### Step 1: Configure PostgreSQL and environment variables

Create a local PostgreSQL role and database (example):

```bash
sudo -u postgres psql -c "CREATE USER tasktracker WITH PASSWORD '<your-local-password>';"
sudo -u postgres psql -c "CREATE DATABASE tasktracker OWNER tasktracker;"
```

Export connection variables in the shell where you run the backend (do not commit credentials):

```bash
export PG_HOST=127.0.0.1
export PG_PORT=5432
export PG_DATABASE=tasktracker
export PG_USER=tasktracker
export PG_PASSWORD='<your-local-password>'
```

### Step 2: Install dependencies and start the local backend

```bash
pip install -r backend/requirements.txt
python3 backend/local_server.py
```

The local HTTP adapter listens on `http://127.0.0.1:8000` (override with `PORT`) and invokes `backend/lambda_function.lambda_handler` directly. The `tasks` table is created automatically on first request.

### Step 3: Install dependencies and start the frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/tasks` requests to `http://localhost:8000`.

### Running Tests

```bash
# Unit tests (no database required)
python3 -m unittest discover -s backend/tests -v

# Unit + live local PostgreSQL integration tests (requires PG_* env vars)
RUN_INTEGRATION_TESTS=1 python3 -m unittest discover -s backend/tests -v
```

AWS Deployment
--------------

Prerequisites
-------------

- Node.js 18+
- Python 3.12+
- Terraform installed
- AWS CLI configured (`aws configure`)
- PostgreSQL running on EC2 (from Lab: Lambda PostgreSQL EC2)

Step 1: Build the Lambda package
--------------------------------

Run once before deploying. Works on Windows, Mac, and Linux: only requires Python.

```bash
python3 build-lambda-pkg.py
```

This creates `backend/lambda.zip` with all dependencies bundled.

Step 2: Deploy infrastructure
-----------------------------

```bash
cd terraform
terraform init
terraform apply
```

Terraform will prompt for `student_name`, `postgres_host`, `postgres_user`, `postgres_password`, `created_date` (dd-mmm-yyyy, e.g. `12-Jul-2026`), and `lambda_role_arn`. Get `lambda_role_arn` from your instructor: it's the shared Lambda execution role for your cohort; you don't create your own IAM role. `postgres_port` (default `5432`) and `postgres_db` (default `tasktracker`) have defaults you can override if needed.

Copy the outputs: you will need them in the next steps:

```
api_url                    = "https://abc123.execute-api.us-east-1.amazonaws.com"
cloudfront_url             = "https://xyz.cloudfront.net"
s3_bucket                  = "student-john-smith-task-tracker-a1b2c3d4"
lambda_function_name       = "student-john-smith-task-tracker-api"
cloudfront_distribution_id = "E2TEUK2S7IPHG"
```

Step 3: Build and deploy frontend
---------------------------------

The frontend must be built with the API URL so it knows where to send requests.

**Mac / Linux:**
```bash
cd ../frontend
npm install
VITE_API_URL=<your-api_url> npm run build
aws s3 sync dist/ s3://<your-s3_bucket>/ --delete
aws cloudfront create-invalidation \
  --distribution-id <your-cloudfront_distribution_id> \
  --paths "/*"
```

**Windows (Command Prompt):**
```cmd
cd ..\frontend
npm install
set VITE_API_URL=<your-api_url>
npm run build
aws s3 sync dist/ s3://<your-s3_bucket>/ --delete
aws cloudfront create-invalidation --distribution-id <your-cloudfront_distribution_id> --paths "/*"
```

Replace all `<your-...>` values with the outputs from Step 2.

### Subsequent Updates with `deploy.sh`

After `terraform apply` has completed, you can redeploy the backend, frontend, or both with:

```bash
./deploy.sh [backend|frontend|all]
```

Step 4: Open the app
--------------------

1. Open the `cloudfront_url` from Terraform outputs in your browser
2. Wait ~30 seconds for the CloudFront invalidation to complete
3. Hard refresh: **Ctrl+Shift+R** (Windows) or **Cmd+Shift+R** (Mac)

You should see the Task Tracker Kanban board.

Environment Variables (Lambda)
------------------------------

Terraform automatically configures the following environment variables on the Lambda function from your Terraform variables (`postgres_host`, `postgres_port`, `postgres_db`, `postgres_user`, `postgres_password`):

| Key | Value |
|-----|-------|
| `PG_HOST` | EC2 public IP (or RDS endpoint) |
| `PG_PORT` | `5432` |
| `PG_DATABASE` | `tasktracker` |
| `PG_USER` | PostgreSQL username |
| `PG_PASSWORD` | PostgreSQL password |

The Lambda creates the `tasks` table automatically on first invocation if it doesn't already exist.
