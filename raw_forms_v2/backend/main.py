import os, json, base64, uuid
from typing import Optional
import httpx
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    openai_api_key: str = ""
    openai_vision_model: str = "gpt-4.1-mini"
    openai_image_model: str = "gpt-image-2.5-sunburst"
    fashn_api_key: str = ""
    max_upload_mb: int = 12
    enable_ai: bool = False
    model_config = SettingsConfigDict(env_file=os.path.join(os.path.dirname(__file__), ".env"), extra="ignore")

settings = Settings()
app = FastAPI(title="RAW FORMS API", version="2.0.0")
# Frontend and backend share an origin. No cross-origin access by default.
def require_ai():
    if not settings.enable_ai:
        raise HTTPException(503, "AI services are disabled. Enable them only in a controlled deployment.")

async def read_image(file: UploadFile) -> tuple[bytes, str]:
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(400, "Please upload an image file.")
    data = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if not data or len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"Image must be smaller than {settings.max_upload_mb} MB.")
    allowed = {"image/jpeg", "image/png", "image/webp"}
    if file.content_type not in allowed:
        raise HTTPException(415, "Supported formats: JPEG, PNG and WEBP.")
    return data, file.content_type

def data_url(data: bytes, mime: str) -> str:
    return f"data:{mime};base64," + base64.b64encode(data).decode("ascii")

@app.get("/api/health")
async def health():
    return {"status": "ok", "service": "RAW FORMS API", "providers": {
        "openai_vision": bool(settings.enable_ai and settings.openai_api_key),
        "openai_image_edit": bool(settings.enable_ai and settings.openai_api_key),
        "fashn_virtual_tryon": bool(settings.enable_ai and settings.fashn_api_key)
    }}

@app.get("/api/fashn/connection")
async def fashn_connection():
    """Verify the server-side FASHN key and return the account credit balance."""
    require_ai()
    if not settings.fashn_api_key:
        raise HTTPException(503, "FASHN_API_KEY is not configured. Add it to backend/.env and restart the server.")
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.get(
            "https://api.fashn.ai/v1/credits",
            headers={"Authorization": f"Bearer {settings.fashn_api_key}"},
        )
    if r.status_code == 401:
        raise HTTPException(401, "FASHN rejected the API key. Check that it was copied correctly and is active.")
    if r.is_error:
        raise HTTPException(r.status_code if r.status_code < 500 else 502, "FASHN connection check failed.")
    credits = r.json().get("credits", {})
    return {
        "connected": True,
        "provider": "FASHN AI",
        "credits": {
            "total": credits.get("total", 0),
            "subscription": credits.get("subscription", 0),
            "on_demand": credits.get("on_demand", 0),
        },
    }

@app.post("/api/v1/analyze")
async def analyze(
    consent: bool = Form(...),
    audience: str = Form("Explore both"),
    budget: str = Form("Flexible"),
    vibe: str = Form("Minimal & timeless"),
    face: Optional[UploadFile] = File(None),
    side: Optional[UploadFile] = File(None),
    body: Optional[UploadFile] = File(None),
):
    if not consent:
        raise HTTPException(400, "Photo analysis consent is required.")
    require_ai()
    if not settings.openai_api_key:
        raise HTTPException(503, "OpenAI API key is not configured. Add OPENAI_API_KEY to backend/.env.")
    images = []
    for label, upload in (("front face", face), ("side profile", side), ("full body", body)):
        if upload:
            raw, mime = await read_image(upload)
            images.append((label, data_url(raw, mime)))
    if not images:
        raise HTTPException(400, "Upload at least one photograph.")
    prompt = f'''You are RAW FORMS, a careful personal style consultant. Analyse only visible, non-sensitive appearance details from the supplied photos. User preferences: audience={audience}; budget={budget}; style direction={vibe}. Do not infer health, ethnicity, personality, attractiveness, exact body measurements, or identity. Do not infer gender from appearance; use the requested audience only to choose catalog styling. If a feature is unclear, say unknown and lower confidence. Body analysis must be limited to approximate visible clothing-fit/proportion guidance, not weight or health. Return ONLY valid JSON with this shape: {{"face_shape_estimate":{{"value":"...","confidence":"low|medium|high"}},"hair":{{"texture":"...","length":"...","visible_density":"...","confidence":"low|medium|high"}},"colour_guidance":{{"undertone":"uncertain|warm-leaning|cool-leaning|neutral-leaning","palette":["..."],"caveat":"..."}},"fit_guidance":{{"visible_proportions":"...","fit_suggestions":["..."],"confidence":"low|medium|high"}},"style_direction":"...","recommended_hairstyles":[{{"name":"...","why":"..."}}],"outfit_directions":[{{"name":"...","why":"..."}}],"photo_quality_notes":["..."],"limitations":["..."],"summary":"..."}}. Give 3 hairstyle and 3 outfit suggestions. Do not claim certainty from a single photo.'''
    content = [{"type": "text", "text": prompt}]
    for label, url in images:
        content.append({"type": "image_url", "image_url": {"url": url, "detail": "high"}})
    payload = {"model": settings.openai_vision_model, "messages": [{"role": "user", "content": content}], "response_format": {"type": "json_object"}, "temperature": 0.2}
    async with httpx.AsyncClient(timeout=120) as client:
        r = await client.post("https://api.openai.com/v1/chat/completions", headers={"Authorization": f"Bearer {settings.openai_api_key}"}, json=payload)
    if r.is_error:
        raise HTTPException(r.status_code if r.status_code < 500 else 502, "OpenAI analysis failed. Check server configuration.")
    try:
        result = json.loads(r.json()["choices"][0]["message"]["content"])
    except Exception:
        raise HTTPException(502, "AI returned an unreadable analysis. Please try again.")
    return {"analysis_id": str(uuid.uuid4()), "provider": "OpenAI vision", "result": result, "notice": "AI-generated style guidance is an estimate, not a measurement or professional assessment."}

@app.post("/api/v1/tryon/hair")
async def hair_tryon(image: UploadFile = File(...), style: str = Form(...), consent: bool = Form(...)):
    if not consent:
        raise HTTPException(400, "Try-on consent is required.")
    require_ai()
    if not settings.openai_api_key:
        raise HTTPException(503, "OpenAI API key is not configured.")
    raw, mime = await read_image(image)
    prompt = f"Edit this person's photograph to preview the hairstyle: {style}. Preserve the same person's identity, face, facial features, skin tone, expression, pose, clothing, background and lighting. Change only the hair. Make a photorealistic, natural salon-style preview. Do not beautify, reshape the face, change age, or alter any other attribute."
    files = {"image": (image.filename or "portrait.jpg", raw, mime)}
    data = {"model": settings.openai_image_model, "prompt": prompt, "size": "1024x1024", "quality": "high", "output_format": "png"}
    async with httpx.AsyncClient(timeout=240) as client:
        r = await client.post("https://api.openai.com/v1/images/edits", headers={"Authorization": f"Bearer {settings.openai_api_key}"}, data=data, files=files)
    if r.is_error:
        raise HTTPException(r.status_code if r.status_code < 500 else 502, "Image editing failed. Check server configuration.")
    item = r.json().get("data", [{}])[0]
    if item.get("b64_json"):
        output = "data:image/png;base64," + item["b64_json"]
    elif item.get("url"):
        output = item["url"]
    else:
        raise HTTPException(502, "Image provider returned no preview.")
    return {"status": "completed", "provider": "OpenAI image editing", "output": output, "style": style, "notice": "AI preview only. Actual haircut results vary by hair and styling."}

@app.post("/api/v1/tryon/outfit")
async def outfit_tryon(model_image: UploadFile = File(...), product_image: UploadFile = File(...), style: str = Form(""), consent: bool = Form(...)):
    if not consent:
        raise HTTPException(400, "Try-on consent is required.")
    require_ai()
    if not settings.fashn_api_key:
        raise HTTPException(503, "FASHN_API_KEY is not configured. Add it to backend/.env.")
    person, person_mime = await read_image(model_image)
    garment, garment_mime = await read_image(product_image)
    payload = {"model_name": "tryon-max", "inputs": {"model_image": data_url(person, person_mime), "product_image": data_url(garment, garment_mime), "prompt": style, "resolution": "1k", "generation_mode": "quality", "return_base64": True}}
    async with httpx.AsyncClient(timeout=90) as client:
        r = await client.post("https://api.fashn.ai/v1/run", headers={"Authorization": f"Bearer {settings.fashn_api_key}", "Content-Type": "application/json"}, json=payload)
    if r.is_error:
        raise HTTPException(r.status_code if r.status_code < 500 else 502, "FASHN request failed. Check server configuration.")
    result = r.json()
    if not result.get("id"):
        raise HTTPException(502, "FASHN did not return a prediction ID.")
    return {"status": "processing", "provider": "FASHN Try-On Max", "job_id": result["id"], "notice": "Your outfit preview is being generated."}

@app.get("/api/v1/tryon/outfit/{job_id}")
async def outfit_status(job_id: str):
    require_ai()
    if not settings.fashn_api_key:
        raise HTTPException(503, "FASHN_API_KEY is not configured.")
    async with httpx.AsyncClient(timeout=45) as client:
        r = await client.get(f"https://api.fashn.ai/v1/status/{job_id}", headers={"Authorization": f"Bearer {settings.fashn_api_key}"})
    if r.is_error:
        raise HTTPException(r.status_code if r.status_code < 500 else 502, "FASHN status failed. Check server configuration.")
    result = r.json()
    output = result.get("output") or []
    return {"status": result.get("status"), "output": output[0] if output else None, "error": result.get("error")}

# Serve the existing single-file frontend from this same app.
FRONTEND = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "index.html"))
@app.get("/")
async def frontend():
    return FileResponse(FRONTEND)
