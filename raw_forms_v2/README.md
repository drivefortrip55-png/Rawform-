# RAW FORMS V2 — AI integration starter

This upgrades the existing RAW FORMS V1 single-file frontend with a FastAPI backend and provider adapters:

- **OpenAI vision (`gpt-4.1-mini`)**: photo-based style analysis returning structured JSON.
- **OpenAI image edits (`gpt-image-2.5-sunburst`)**: hairstyle-only image editing that instructs the model to preserve identity and all non-hair attributes.
- **FASHN Try-On Max**: product-image + person-image virtual outfit try-on, with async job polling.

## 1. Requirements

- Python 3.10+
- An OpenAI API key with API billing enabled and image editing model access
- A FASHN developer account, API key and credits for outfit try-on

## 2. Configure keys

```bash
cd backend
cp .env.example .env
```

Edit `backend/.env` and add your own keys. Set `ENABLE_AI=true` only for private local testing. Do not share `.env`, commit it, or place keys in frontend JavaScript.

## 3. Verify FASHN connection

After adding `FASHN_API_KEY` to `backend/.env` and restarting the server, open:

`http://127.0.0.1:8000/api/fashn/connection`

A successful response confirms the key works and reports the available API credit balance. The key stays on the backend and is never returned to the browser. FASHN requires API credits before an API key can be created.

## 4. Install and run

From the `raw_forms_v2` folder:

```bash
python -m venv .venv
# macOS/Linux
source .venv/bin/activate
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
pip install -r backend/requirements.txt
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. API health: http://127.0.0.1:8000/api/health

## 5. What works after keys are configured

1. Create a profile and upload a front photo and/or full-body photo.
2. Tick the photo-analysis consent checkbox and choose **Analyse my photos**. The backend sends the selected images to OpenAI and renders the returned structured style report.
3. In Try-On choose **Hairstyle**, upload/use a portrait, choose a style and generate. The backend sends the portrait to OpenAI image edits.
4. In Try-On choose **Outfit**, upload a person image and a product/garment image. The backend submits a FASHN Try-On Max job and polls until it completes.

The product catalogue in this prototype remains demo data. Live merchant feeds and affiliate URLs require separate merchant/affiliate approvals and integrations.

## 6. Privacy and production hardening before public launch

- This starter does not save uploaded images or analysis results to a database. Files are processed in memory for the request and then released; provider-side processing/retention is governed by each provider's terms and settings.
- Add authenticated users, rate limits, per-user quotas, abuse controls, request audit metadata without image contents, deletion workflows, encrypted private object storage (if persistence is required), signed URLs, and a documented retention policy.
- Configure exact CORS origins, HTTPS, secret management, reverse proxy upload limits, monitoring and billing alerts. The frontend and API now use the same origin by default.
- Obtain separate explicit consent for analysis and try-on. Do not analyse minors in this MVP. Avoid claims about health, attractiveness, ethnicity, exact body measurements or certainty from photos.
- FASHN Try-On Max needs a person photo and a product/garment reference image. It does not magically infer a purchasable garment from a text label.
- Hairstyle preview uses a general image-editing model, not a hair-specific segmentation model. Test identity preservation and quality across diverse hair textures before release.

## 7. Architecture

`Browser / future Flutter apps -> FastAPI orchestration -> OpenAI vision / OpenAI image edit / FASHN -> structured result or generated image`

The browser never receives provider API keys. Future Flutter clients can call the same `/api/v1/*` endpoints.

## 8. Deployment and safe demo mode

This extracted source preserves the original V2 ZIP in the parent repository.
GitHub Pages is not sufficient for the full app: the frontend calls a same-origin Python API.

From this directory, build and run a container:

```bash
docker build -t rawforms-v2 .
docker run --rm -p 8000:8000 rawforms-v2
```

The frontend is available at http://localhost:8000/ and health at /api/health.
AI requests are disabled by default (`ENABLE_AI=false`) even when provider keys are configured. 
For private/local development only, set `ENABLE_AI=true` alongside your provider credentials in backend/.env or the hosting service's secret environment. Do not deploy paid provider endpoints publicly until authentication, quota/rate limits, job ownership checks and privacy controls are implemented. Do not expose the FASHN credit balance endpoint on a public production deployment.
Provider model IDs and integration schemas need live validation against your actual provider accounts before launch.
No provider calls are made by the smoke tests.

```bash
python -m unittest discover -s tests -v
```
