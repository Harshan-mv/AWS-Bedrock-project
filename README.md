# ci-log-analyzer

A small, beginner-friendly web app that analyzes failed CI/CD logs (Jenkins or GitHub Actions) using Amazon Bedrock and returns the likely root cause, suggested fix, and confidence level.

## Architecture (3 lines)

1. A plain HTML/CSS/JS page (or a CI job using `curl`) sends a failed log to `POST /api/analyze` on a Flask server.
2. `app.py` validates the request and calls `analyze_log()` in `analyzer.py` (kept standalone so it can later move into AWS Lambda).
3. `analyzer.py` trims the log, calls Amazon Bedrock's Converse API with `boto3`, and returns structured JSON (`cause`, `fix`, `confidence`).

## Prerequisites

- Python 3.11+
- An AWS account with Amazon Bedrock access enabled for your chosen model
- AWS credentials available via the default credential chain (for example `aws configure`, `aws sso login`, or an IAM role)
- Docker (optional, for running as a container)

## Set Up AWS Credentials Locally

Do **not** put AWS keys in code, `.env`, or Docker images. Configure them using the AWS CLI:

```bash
aws configure
# or, if using IAM Identity Center (SSO):
aws sso login
```

Verify your identity with:

```bash
aws sts get-caller-identity
```

## Run Locally

```bash
cd ci-log-analyzer
python -m venv .venv

# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

Copy `.env.example` to `.env` and fill in your values (never hardcode a model ID in code):

```bash
copy .env.example .env   # Windows
# cp .env.example .env   # macOS / Linux
```

Set:

```env
AWS_REGION=us-east-1
BEDROCK_MODEL_ID=<your-enabled-bedrock-model-id>
PORT=5000
```

Start the app:

```bash
python app.py
```

Open `http://127.0.0.1:5000` in your browser. Health check is available at `http://127.0.0.1:5000/health`.

## Run Tests

Tests mock `boto3` and make no real AWS calls:

```bash
pip install pytest
pytest
```

## Build and Run with Docker

Pass environment variables at runtime (do **not** bake AWS keys into the image):

```bash
docker build -t ci-log-analyzer .

docker run --rm -p 5000:5000 \
  -e AWS_REGION=us-east-1 \
  -e BEDROCK_MODEL_ID=<your-enabled-bedrock-model-id> \
  -e PORT=5000 \
  ci-log-analyzer
```

For local Docker testing with AWS CLI credentials, prefer temporary credentials (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN` passed via `-e` at runtime) or run on EC2/ECS/Lambda with an IAM role.

## Call from CI with `curl`

```bash
curl -X POST http://127.0.0.1:5000/api/analyze \
  -H "Content-Type: application/json" \
  -d '{"log": "ModuleNotFoundError: No module named pytest"}'
```

## Next Steps

- Provision IAM roles, networking, and compute with **Terraform**
- Add a **CI/CD pipeline** (GitHub Actions) to run `pytest`, build the Docker image, and push it to ECR
- Deploy to **EC2/ECS** or reuse `analyzer.py` inside **AWS Lambda**
- Send application logs, latency, and token metrics to **CloudWatch** monitoring
