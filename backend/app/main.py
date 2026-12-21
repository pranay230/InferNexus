import asyncio
import json
import time
from datetime import datetime, timezone
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from jose import JWTError, jwt
from argon2 import PasswordHasher
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .config import settings
from .database import Base, engine, get_db
from .models import User, InferenceEndpoint, Model, Conversation, Message, UsageEvent
from .providers import provider_for
from .schemas import Credentials, EndpointCreate, ModelUpdate, ConversationCreate, ChatRequest

Base.metadata.create_all(bind=engine)
app = FastAPI(title="InferNexus API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=[x.strip() for x in settings.backend_cors_origins.split(",")], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
hasher = PasswordHasher()
ALGORITHM = "HS256"


def token_for(user: User):
    from datetime import timedelta
    return jwt.encode({"sub": str(user.id), "exp": datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_minutes)}, settings.infernexus_secret_key, algorithm=ALGORITHM)


def current_user(token: str, db: Session) -> User:
    try:
        user_id = int(jwt.decode(token, settings.infernexus_secret_key, algorithms=[ALGORITHM])["sub"])
        user = db.get(User, user_id)
    except (JWTError, ValueError, KeyError):
        user = None
    if not user or not user.active:
        raise HTTPException(401, "Invalid or expired session")
    return user


from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
bearer = HTTPBearer(auto_error=False)


def require_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    if not credentials:
        raise HTTPException(401, "Authentication required")
    return current_user(credentials.credentials, db)


def require_admin(user: User = Depends(require_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Administrator access required")
    return user


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/auth/register")
def register(payload: Credentials, db: Session = Depends(get_db)):
    email = str(payload.email).lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "Email already registered")
    user = User(email=email, password_hash=hasher.hash(payload.password), role="admin" if db.scalar(select(func.count(User.id))) == 0 else "user")
    db.add(user); db.commit(); db.refresh(user)
    return {"access_token": token_for(user), "token_type": "bearer", "user": {"id": user.id, "email": user.email, "role": user.role}}


@app.post("/api/auth/login")
def login(payload: Credentials, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == str(payload.email).lower()))
    if not user or not user.active:
        raise HTTPException(401, "Invalid email or password")
    try:
        hasher.verify(user.password_hash, payload.password)
    except Exception:
        raise HTTPException(401, "Invalid email or password")
    return {"access_token": token_for(user), "token_type": "bearer", "user": {"id": user.id, "email": user.email, "role": user.role}}


@app.get("/api/auth/me")
def me(user: User = Depends(require_user)):
    return {"id": user.id, "email": user.email, "role": user.role}


@app.get("/api/endpoints")
def list_endpoints(user: User = Depends(require_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(InferenceEndpoint).order_by(InferenceEndpoint.id)).all()
    return [{"id": x.id, "name": x.name, "provider": x.provider, **({"base_url": x.base_url} if user.role == "admin" else {}), "status": x.status, "enabled": x.enabled} for x in rows]


@app.post("/api/endpoints")
def create_endpoint(payload: EndpointCreate, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    if payload.provider != "ollama":
        raise HTTPException(400, "Only Ollama endpoint registration is available in this MVP")
    endpoint = InferenceEndpoint(name=payload.name, provider=payload.provider, base_url=payload.base_url.rstrip("/"))
    db.add(endpoint); db.commit(); db.refresh(endpoint)
    return {"id": endpoint.id, "name": endpoint.name, "provider": endpoint.provider, "base_url": endpoint.base_url, "status": endpoint.status}


@app.post("/api/endpoints/{endpoint_id}/discover")
async def discover(endpoint_id: int, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    endpoint = db.get(InferenceEndpoint, endpoint_id)
    if not endpoint:
        raise HTTPException(404, "Endpoint not found")
    try:
        found = await provider_for(endpoint.provider, endpoint.base_url).discover()
    except Exception as exc:
        endpoint.status = "unavailable"; endpoint.last_checked_at = datetime.now(timezone.utc); db.commit()
        for row in db.scalars(select(Model).where(Model.endpoint_id == endpoint.id)).all():
            row.available = False
        db.commit()
        raise HTTPException(502, f"Provider discovery failed: {str(exc)[:200]}")
    endpoint.status = "healthy"; endpoint.last_checked_at = datetime.now(timezone.utc)
    discovered_names = set()
    for item in found:
        name = item.get("name") or item.get("model")
        if not name: continue
        discovered_names.add(name)
        row = db.scalar(select(Model).where(Model.endpoint_id == endpoint.id, Model.provider_model_id == name))
        details = item.get("details") or {}
        if row is None:
            row = Model(endpoint_id=endpoint.id, provider_model_id=name, display_name=name, parameter_size=details.get("parameter_size"), quantization=details.get("quantization_level"), architecture=details.get("family"), available=True)
            db.add(row)
        else: row.available = True
    for row in db.scalars(select(Model).where(Model.endpoint_id == endpoint.id)).all():
        if row.provider_model_id not in discovered_names:
            row.available = False
    db.commit()
    return {"endpoint_id": endpoint.id, "status": endpoint.status, "discovered": len(found)}


@app.get("/api/models")
def list_models(_: User = Depends(require_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Model).join(InferenceEndpoint).where(Model.approved.is_(True), Model.available.is_(True), InferenceEndpoint.enabled.is_(True))).all()
    return [{"id": x.id, "name": x.display_name, "provider_model_id": x.provider_model_id, "provider": x.endpoint.provider, "endpoint_id": x.endpoint_id, "architecture": x.architecture, "parameter_size": x.parameter_size, "quantization": x.quantization, "context_length": x.context_length} for x in rows]


@app.patch("/api/models/{model_id}")
def update_model(model_id: int, payload: ModelUpdate, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    model = db.get(Model, model_id)
    if not model: raise HTTPException(404, "Model not found")
    model.approved = payload.approved; db.commit()
    return {"id": model.id, "approved": model.approved}


@app.get("/api/admin/models")
def admin_models(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(Model).order_by(Model.id.desc())).all()
    return [{"id": x.id, "name": x.display_name, "provider_model_id": x.provider_model_id, "endpoint_id": x.endpoint_id, "approved": x.approved, "available": x.available} for x in rows]


@app.get("/api/conversations")
def conversations(user: User = Depends(require_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Conversation).where(Conversation.user_id == user.id).order_by(Conversation.updated_at.desc())).all()
    return [{"id": x.id, "title": x.title, "model_id": x.model_id, "updated_at": x.updated_at.isoformat()} for x in rows]


@app.post("/api/conversations")
def create_conversation(payload: ConversationCreate, user: User = Depends(require_user), db: Session = Depends(get_db)):
    if payload.model_id and not db.scalar(select(Model).join(InferenceEndpoint).where(Model.id == payload.model_id, Model.approved.is_(True), Model.available.is_(True), InferenceEndpoint.enabled.is_(True))):
        raise HTTPException(404, "Approved, available model not found")
    conversation = Conversation(user_id=user.id, title=payload.title[:255], model_id=payload.model_id)
    db.add(conversation); db.commit(); db.refresh(conversation)
    return {"id": conversation.id, "title": conversation.title, "model_id": conversation.model_id, "messages": []}


def owned_conversation(conversation_id: int, user: User, db: Session):
    row = db.scalar(select(Conversation).where(Conversation.id == conversation_id, Conversation.user_id == user.id))
    if not row: raise HTTPException(404, "Conversation not found")
    return row


@app.get("/api/conversations/{conversation_id}")
def get_conversation(conversation_id: int, user: User = Depends(require_user), db: Session = Depends(get_db)):
    row = owned_conversation(conversation_id, user, db)
    return {"id": row.id, "title": row.title, "model_id": row.model_id, "messages": [{"id": m.id, "role": m.role, "content": m.content, "status": m.status, "created_at": m.created_at.isoformat()} for m in row.messages]}


@app.delete("/api/conversations/{conversation_id}")
def delete_conversation(conversation_id: int, user: User = Depends(require_user), db: Session = Depends(get_db)):
    row = owned_conversation(conversation_id, user, db); db.delete(row); db.commit(); return {"deleted": True}


@app.post("/api/conversations/{conversation_id}/messages/stream")
async def stream_chat(conversation_id: int, payload: ChatRequest, user: User = Depends(require_user), db: Session = Depends(get_db)):
    conversation = owned_conversation(conversation_id, user, db)
    model = db.scalar(select(Model).join(InferenceEndpoint).where(Model.id == payload.model_id, Model.approved.is_(True), Model.available.is_(True), InferenceEndpoint.enabled.is_(True)))
    if not model: raise HTTPException(404, "Approved, available model not found")
    endpoint = model.endpoint
    prompt = Message(conversation_id=conversation.id, role="user", content=payload.content, model_id=model.id)
    db.add(prompt)
    conversation.model_id = model.id
    if conversation.title == "New conversation": conversation.title = payload.content[:70]
    db.commit()
    history = [{"role": m.role, "content": m.content} for m in conversation.messages if m.role in ("user", "assistant")]
    if payload.system_prompt:
        history.insert(0, {"role": "system", "content": payload.system_prompt})
    started = time.perf_counter()

    async def events():
        chunks = []
        try:
            adapter = provider_for(endpoint.provider, endpoint.base_url)
            async for chunk in adapter.stream_chat(model.provider_model_id, history, {"temperature": payload.temperature, "top_p": payload.top_p, "num_predict": payload.max_tokens}):
                chunks.append(chunk)
                yield f"data: {json.dumps({'type':'delta','content':chunk}, ensure_ascii=False)}\n\n"
            content = "".join(chunks)
            latency = int((time.perf_counter() - started) * 1000)
            in_tokens, out_tokens = max(1, len(payload.content.split())), max(1, len(content.split()))
            answer = Message(conversation_id=conversation.id, role="assistant", content=content, model_id=model.id, input_tokens=in_tokens, output_tokens=out_tokens, latency_ms=latency)
            db.add(answer); db.flush()
            db.add(UsageEvent(user_id=user.id, model_id=model.id, message_id=answer.id, input_tokens=in_tokens, output_tokens=out_tokens, latency_ms=latency, success=True))
            db.commit()
            yield f"data: {json.dumps({'type':'done','message_id':answer.id,'usage':{'input_tokens':in_tokens,'output_tokens':out_tokens,'latency_ms':latency}})}\n\n"
        except asyncio.CancelledError:
            prompt.status = "cancelled"
            db.add(UsageEvent(user_id=user.id, model_id=model.id, input_tokens=0, output_tokens=0, latency_ms=int((time.perf_counter()-started)*1000), success=False))
            db.commit()
            raise
        except Exception as exc:
            prompt.status = "failed"
            db.add(UsageEvent(user_id=user.id, model_id=model.id, input_tokens=0, output_tokens=0, latency_ms=int((time.perf_counter()-started)*1000), success=False)); db.commit()
            yield f"event: error\ndata: {json.dumps({'message':str(exc)[:300]})}\n\n"
    return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control":"no-cache", "X-Accel-Buffering":"no"})


@app.get("/api/dashboard/summary")
def dashboard(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    total = db.scalar(select(func.count(UsageEvent.id))) or 0
    tokens = (db.scalar(select(func.sum(UsageEvent.input_tokens + UsageEvent.output_tokens))) or 0)
    avg_latency = db.scalar(select(func.avg(UsageEvent.latency_ms)).where(UsageEvent.success.is_(True))) or 0
    failures = db.scalar(select(func.count(UsageEvent.id)).where(UsageEvent.success.is_(False))) or 0
    models = db.scalar(select(func.count(Model.id))) or 0
    approved = db.scalar(select(func.count(Model.id)).join(InferenceEndpoint).where(Model.approved.is_(True), Model.available.is_(True), InferenceEndpoint.enabled.is_(True))) or 0
    endpoints = db.scalars(select(InferenceEndpoint)).all()
    return {"registered_models": models, "approved_models": approved, "endpoints": [{"id": x.id, "name": x.name, "provider": x.provider, "status": x.status} for x in endpoints], "requests": total, "tokens": tokens, "token_usage_note": "Token counts are estimates from whitespace-delimited words until provider-reported usage is available.", "average_latency_ms": round(avg_latency, 1), "success_rate": round((total-failures)/total*100, 1) if total else 100.0, "failures": failures}
