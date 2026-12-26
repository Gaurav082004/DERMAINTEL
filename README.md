# DERMAINTEL

## AI-Assisted Dermatology Monitoring and Lifestyle Recommendation Platform

DERMAINTEL is a web-based, AI-assisted platform that analyzes uploaded
skin images and combines the predicted skin category with environmental
and lifestyle information to estimate a skin-risk score and provide
recommendations. It is an academic prototype, not a medical diagnostic
device.

## Project objectives

-   Classify an uploaded skin image into **Acne, Eczema, Alopecia, or
    Healthy Skin**.
-   Estimate a contextual risk score using the predicted condition and
    environmental/lifestyle inputs.
-   Provide recommendations based on the prediction and context.
-   Use Grad-CAM to visualize image regions that influenced the CNN
    prediction.
-   Separate the web interface, application API, ML inference service,
    and database.

## Key features

-   React-based user interface.
-   Express API for application requests, authentication, communication
    with the ML service, and relevant persistence.
-   Flask inference service using a TensorFlow/Keras CNN.
-   Test-Time Augmentation (TTA) where enabled by the inference
    implementation.
-   MLP-based risk estimation using five contextual factors.
-   Grad-CAM visual explanations.
-   MongoDB persistence according to the configured backend.
-   Production architecture using Vercel, Render, and Azure.

## System architecture

``` text
Browser
  |
  v
React frontend (Vercel in production)
  |
  v
Node.js / Express API (Render in production)
  |                         |
  |                         +--> MongoDB Atlas
  |
  v
Python / Flask ML service (Azure in production)
  |
  +--> Image preprocessing
  +--> CNN classification
  +--> MLP risk estimation
  +--> Risk tier and recommendations
  +--> Grad-CAM explanation
  |
  v
Prediction response returned through Express to React
```

The frontend sends the image and contextual values to Express. Express
forwards the inference request to Flask. Flask performs image
classification, estimates risk, prepares recommendations, and attempts
to generate a Grad-CAM explanation. Express returns the result to the
frontend and persists relevant prediction information according to the
backend implementation.

## Risk estimation

The risk model uses the final predicted condition and these contextual
inputs:

-   Temperature
-   Humidity
-   UV index
-   Air quality (AQI/PM2.5)
-   Stress level

The MLP uses an eight-value input: five contextual values and a
three-value one-hot representation for Acne, Alopecia, and Eczema.
Healthy Skin bypasses the MLP and receives a score of `0` and a `Low`
tier.

Risk tiers:

-   **Low:** score ≤ 33
-   **Medium:** score \> 33 and ≤ 66
-   **High:** score \> 66

The risk score is an engineering estimate for this project and is not
clinically validated. It must not be used as a substitute for advice
from a qualified healthcare professional.

## Technology stack

  Component            Technologies
  -------------------- -----------------------------
  Frontend             React, JavaScript, npm
  Application API      Node.js, Express
  ML API               Python, Flask
  Image classifier     TensorFlow/Keras CNN
  Risk estimator       Multilayer Perceptron (MLP)
  Explainability       Grad-CAM
  Persistence          MongoDB
  Production hosting   S3/CloudFront, EC2/Docker Compose, MongoDB Atlas

Use each service's dependency manifests as the source of truth for exact
package versions.

## Repository layout

The project has used the following service directories. Confirm the
current checkout before running commands:

```text
DERMAINTEL/
├── dermaintel-api/                 # Python / Flask ML inference service
│   ├── __pycache__/                # Generated Python cache (not committed)
│   ├── artifacts/                  # CNN, MLP, and scaler artifacts
│   ├── src/                        # ML support modules
│   ├── venv/                       # Local Python environment (not committed)
│   ├── app.py                      # Flask inference API
│   ├── config.py                   # Service configuration
│   ├── download_models.py          # Model download helper
│   ├── download_models_from_s3.py  # Verified private-S3 artifact startup
│   ├── requirements.txt            # Python dependencies
│   └── runtime.txt                 # Runtime configuration
├── dermaintel-frontend-auth/       # React frontend and authentication UI
├── dermaintel-ml/                  # Training notebooks and ML scripts
├── express-backend/
│   └── backend/                    # Node.js / Express application backend
│       ├── node_modules/            # Installed packages (not committed)
│       ├── src/
│       │   ├── app.js               # Express app and middleware
│       │   ├── auth.js              # Authentication routes/logic
│       │   ├── database.js          # Database connection
│       │   └── server.js            # Backend server entry point
│       ├── .env.example             # Example environment variables
│       ├── package.json             # Node.js dependencies and scripts
│       └── package-lock.json        # Locked dependency versions
├── API_CONTRACT.md                 # API integration documentation
├── README.md                       # Project documentation
└── package-lock.json               # Root-level lockfile, if applicable
```

The exact contents can vary by branch. Confirm the current structure in
the repository.

## Prerequisites

-   Git
-   Node.js and npm
-   Python
-   MongoDB (local or MongoDB Atlas)
-   Required CNN, MLP, and scaler artifacts, if not included in the
    repository

The model artifacts must match the code that loads them. The application
may not run if required artifacts are absent.

## Local setup

### 1. Clone the repository

``` bash
git clone <REPOSITORY_URL>
cd DERMAINTEL
```

### 2. Install and configure the React frontend

In the current auth-oriented layout, the frontend has been located at
`dermaintel-frontend-auth/dermaintel-frontend`.

``` bash
cd dermaintel-frontend-auth/dermaintel-frontend
npm install
```

Set the frontend API base URL before building or starting Vite. The
frontend reads this build-time variable:

``` env
VITE_API_BASE_URL=http://localhost:5001
```

Run the frontend using the script defined in that directory's
`package.json`, commonly:

``` bash
npm run dev
```

### 3. Configure and run the Express backend

Open a second terminal from the repository root and move into the Express
backend directory:

```bash
cd express-backend/backend
npm i
```

Create a local `.env` file in `express-backend/backend/` and add the
configuration required by the backend. For example, if these names match
the current branch:

```env
PORT=5001
FLASK_URL=http://127.0.0.1:5000
CLIENT_ORIGIN=http://localhost:5173
MONGODB_URI=<YOUR_MONGODB_CONNECTION_STRING>
```

Use your own MongoDB connection string locally. Do not put real passwords
or other secrets in `.env.example`, commit them to Git, or share them in
documentation. Authentication, email, or OAuth-related variables may
also be required; check the backend configuration and `.env.example`.

Start the Express development server from `express-backend/backend/`:

```bash
npm run dev
```

Keep this terminal running while using the application. If `npm run dev`
reports that the script is missing, check the `scripts` section of
`express-backend/backend/package.json` and use the development command
configured there.

### 4. Configure and run the Flask ML service

Open a third terminal. Use the Python version and dependencies specified
by the project.

``` bash
cd dermaintel-api
python -m venv .venv
```

Activate on Windows:

``` bat
.venv\Scripts\activate
```

Install dependencies from the project's requirements file, if present:

``` bash
pip install -r requirements.txt
```

Ensure the required CNN, MLP, and scaler artifacts are available at the
paths expected by the code. Configure any additional required
environment variables after checking `app.py` and the model-loading
modules.

Run the Flask service using the repository's configured entry point. If
`app.py` is the entry point, the command may be:

``` bash
python app.py
```

The known local arrangement is React on port `5173`, Express on port
`5001`, and Flask on port `5000`; verify these values against the
current code.

## Environment configuration

The current source reads these variables:

| Variable | Purpose |
| --- | --- |
| `VITE_API_BASE_URL` | Express API origin embedded in the frontend build |
| `PORT` | Express listen port |
| `FLASK_URL` / `FLASK_PREDICT_PATH` | Flask URL and prediction path used by Express |
| `FLASK_TIMEOUT_MS` | Express-to-Flask request timeout |
| `CLIENT_ORIGIN` | Exact frontend origin allowed by CORS and used for auth redirects |
| `MONGODB_URI` | MongoDB Atlas connection string and session-store configuration |
| `SESSION_SECRET` / `SESSION_MAX_AGE_MS` | Express session signing secret and cookie lifetime |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` / `GOOGLE_CALLBACK_URL` | Google OAuth configuration |
| `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASS` / `EMAIL_FROM` | Email verification and password-reset delivery |
| `AI_API_KEY` / `AI_MODEL`, `GROQ_API_KEY` / `GROQ_MODEL` | Optional Gemini and Groq vision providers |

Keep real values in ignored local `.env` files or a secret manager. Never
put credentials in `VITE_*` variables or frontend bundles.

## API overview

The Express prediction endpoint accepts multipart form data containing
an image and contextual inputs. See [API_CONTRACT.md](API_CONTRACT.md)
for the known request fields, response structure, and integration notes.
Verify route definitions in the current checkout before relying on
endpoint details.

## Deployment overview

The intended AWS deployment split is:

-   **Frontend:** Static Vite build hosted on S3 behind CloudFront.
-   **Express application API and Flask ML service:** Docker Compose on
    one EC2 instance; MongoDB Atlas remains external.
-   **Models:** Mounted from a host artifacts directory. The images do
    not contain model weights; download them from private S3 before
    starting Flask.

### Containerized backend (Docker Compose)

Docker Compose builds Express and Flask as separate images. Flask uses
Gunicorn and is reachable by Express at `http://ml:5000` on the Compose
network. Flask has no published host port. Express is bound to
`127.0.0.1:5001` for local access or a host-installed reverse proxy; it
is not exposed on the EC2 public interface. A future reverse proxy
should expose only ports 80/443 and use a response timeout above 300
seconds.

Compose first runs a one-shot `model-download` service. It retrieves a
manifest and model files from private S3, verifies each SHA-256 checksum,
and writes the files to `dermaintel-api/artifacts/`. Flask mounts this
directory read-only and starts only after the downloader succeeds; Express
starts only after Flask's model health check succeeds. The health endpoint
is available only after required artifact validation and model imports
succeed; the CNN warm-up remains best-effort, as in the existing Flask
application. The artifacts are excluded from both the Docker image and Git.

The required files are `skin_model_final_v3_TTA.keras`, `mlp_model.keras`,
and `feature_scaler.pkl`. `mlp_model.weights.h5` is an optional fourth
file used only if loading `mlp_model.keras` fails. Place `manifest.json`
and the files at the configured S3 prefix. Its format is:

```json
{
  "artifacts": {
    "skin_model_final_v3_TTA.keras": "<64-character SHA-256 hex digest>",
    "mlp_model.keras": "<64-character SHA-256 hex digest>",
    "feature_scaler.pkl": "<64-character SHA-256 hex digest>",
    "mlp_model.weights.h5": "<64-character SHA-256 hex digest>"
  }
}
```

Generate each manifest value from the exact file being uploaded; for
example, on Windows:

```powershell
Get-FileHash .\dermaintel-api\artifacts\skin_model_final_v3_TTA.keras -Algorithm SHA256
```

The weights-only file may be omitted; if present in the manifest, it is
downloaded and verified too. Configure `MODEL_ARTIFACTS_S3_BUCKET`,
`MODEL_ARTIFACTS_S3_PREFIX`, and `AWS_DEFAULT_REGION` in `.env`. The
downloader uses boto3's default credential chain and does not accept
AWS access keys through Compose.

The host artifact directory must exist and be writable by the downloader's
UID (`10001`). On a clean EC2 checkout, create it with:

```bash
sudo install -d -o 10001 -g 10001 -m 0755 dermaintel-api/artifacts
```

For a local Windows checkout, create the directory before Compose if it
is not already present:

```powershell
New-Item -ItemType Directory -Force .\dermaintel-api\artifacts
```

Attach an instance profile allowing `s3:GetObject` for the manifest and
artifact objects under the configured prefix. If the bucket uses a
customer-managed KMS key, also grant `kms:Decrypt`. Ensure the container
can reach IMDSv2 (typically requiring an instance metadata response hop
limit of at least 2 for bridge networking). Do not place AWS credentials
in `.env`.

From the repository root, create and edit a local environment file. Do
not commit it:

```powershell
Copy-Item .env.example .env
```

Set real values in `.env` for `MODEL_ARTIFACTS_S3_BUCKET`,
`MODEL_ARTIFACTS_S3_PREFIX`, `AWS_DEFAULT_REGION`, `MONGODB_URI`, `SESSION_SECRET`,
`CLIENT_ORIGIN`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and
`GOOGLE_CALLBACK_URL` (register that exact callback URL in Google
Cloud). Set `NODE_ENV=production` for HTTPS deployment. For local HTTP
testing, use `NODE_ENV=development`, `CLIENT_ORIGIN=http://localhost:5173`,
and `GOOGLE_CALLBACK_URL=http://localhost:5001/api/auth/google/callback`.
Configure `AI_API_KEY`/`AI_MODEL` and/or
`GROQ_API_KEY`/`GROQ_MODEL` as needed. SMTP variables are required for
email verification and password-reset delivery.

Build and start the services:

```powershell
docker compose --env-file .env build
docker compose --env-file .env up -d
docker compose --env-file .env ps
docker compose --env-file .env logs -f model-download ml express
```

Stop the stack with:

```powershell
docker compose --env-file .env down
```

Timeouts are configured as Gunicorn 280 seconds, Express-to-Flask 260
seconds, React 300 seconds, and a future reverse-proxy response timeout
of at least 330 seconds. The
Gunicorn worker timeout intentionally exceeds Express's upstream timeout
so Gunicorn does not kill a worker first.

### Build the static frontend

Build the frontend separately for S3/CloudFront. Vite embeds the API URL
in the generated files, so use the production HTTPS API origin for the
AWS build:

```powershell
Push-Location .\dermaintel-frontend-auth\dermaintel-frontend
npm ci
$env:VITE_API_BASE_URL = "https://api.example.com"
npm run build
Pop-Location
```

Upload the resulting `dist/` directory to the private frontend S3 bucket
and serve it through CloudFront. `VITE_API_BASE_URL` is public frontend
configuration, not a place for secrets.

## Documentation maintenance

Keep this README aligned with the checked-out branch. Confirm route
names, package scripts, Python dependencies, environment variables, and
artifact paths against the actual source before treating these
instructions as definitive.
