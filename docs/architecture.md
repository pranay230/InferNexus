# InferNexus architecture

## Architecture decisions

The MVP is a modular monolith: Next.js owns the user experience; FastAPI owns authentication, authorization, model registry, provider adapters, chat orchestration, persistence, and usage accounting. PostgreSQL is the source of truth. Inference calls always pass through the backend gateway, which resolves an approved model and invokes its provider adapter. This keeps provider details out of the frontend and allows Ollama, vLLM, and SGLang adapters to evolve independently. Redis, Qdrant, object storage, workers, LiteLLM, Langfuse, Prometheus, and Grafana enter in later phases when their modules are implemented.

```mermaid
flowchart LR
  Browser[Next.js workspace and console] -->|Bearer session token| API[FastAPI modular API]
  API --> Auth[Auth and access policy]
  API --> Registry[Model registry and endpoint records]
  API --> Chat[Chat orchestration and usage]
  Chat --> Adapter[Inference adapter interface]
  Adapter --> Ollama[Ollama]
  Adapter --> VLLM[vLLM / SGLang OpenAI-compatible API]
  API --> PG[(PostgreSQL)]
```

## Repository structure

```text
backend/app/          FastAPI app, configuration, database, domain modules
backend/tests/        Critical API and adapter workflow tests
frontend/src/app/     Next.js routes and workspace UI
frontend/src/lib/     API client and shared types
docs/                 Architecture and roadmap
docker-compose.yml    Local PostgreSQL, Ollama, API and frontend
```

## MVP entities

- **User**: email, password hash, role (`admin` or `user`), active flag.
- **InferenceEndpoint**: name, provider (`ollama`), base URL, enabled flag, health and discovery timestamps.
- **Model**: provider model identifier, display name, endpoint, architecture/capability metadata, context and parameter metadata, approval flag, observed availability.
- **Conversation**: owner, title, selected model and timestamps.
- **Message**: conversation, role, content, model, input/output token counts, latency and status.
- **UsageEvent**: user, model, message, token counts, latency, success and timestamp. This is the basis for operational summaries.

Relationships: endpoint 1:N model; user 1:N conversation and usage event; conversation 1:N messages; model 1:N messages and usage events. PostgreSQL foreign keys enforce ownership relationships; API queries scope conversations to the authenticated user.

## API contracts

All routes are under `/api`. Except registration and login, requests require `Authorization: Bearer <token>`.

| Method and path | Purpose |
|---|---|
| `POST /auth/register` | Create a local account; first account receives admin role |
| `POST /auth/login` | Return bearer token and user profile |
| `GET /auth/me` | Return current identity |
| `GET,POST /endpoints` | List endpoints; admin registers provider endpoint |
| `POST /endpoints/{id}/discover` | Query provider and upsert discovered models |
| `GET /models` | List models visible to current user |
| `PATCH /models/{id}` | Admin approves or hides a model |
| `GET,POST /conversations` | List or create user conversations |
| `GET,DELETE /conversations/{id}` | Read or delete an owned conversation |
| `POST /conversations/{id}/messages/stream` | Persist prompt, stream provider response as SSE, persist completion and usage |
| `GET /dashboard/summary` | Endpoint/model status and request/token/latency/success counts from PostgreSQL |

Endpoint URLs are returned only to administrators; regular users receive endpoint names, providers, and status. Endpoint registration accepts HTTP(S) URLs without embedded credentials. Discovery updates the availability of previously registered models as well as newly found models.

Streaming returns `text/event-stream` records: `data: {"type":"delta","content":"..."}`, then `data: {"type":"done","message_id":"...","usage":{...}}`; errors use `event: error` with a JSON `data` payload. Failed and cancelled prompts retain their status in conversation history. Current token counts are whitespace-based estimates, not billing-grade values.

## Module dependencies

1. Configuration, database, auth, and user model underpin all routes.
2. Endpoint registry depends on auth and provider adapters; discovery writes model records.
3. Chat depends on approved model records, provider adapters, conversation persistence, and usage accounting.
4. Dashboard reads registry and usage data.
5. Frontend consumes these API contracts and never contacts inference endpoints directly.
6. RAG later depends on document/object storage, embedding adapters, Qdrant, and chat prompt augmentation. Gateway keys and quotas later wrap the same inference routing layer.

## Implementation roadmap

- **Phase 1 (MVP)**: local auth, endpoint/model registry, Ollama and OpenAI-compatible vLLM/SGLang discovery, approval, streaming chat, persistence, usage and basic dashboard. Runtime deployment controls come next.
- **Phase 2**: Qdrant-backed ingestion/retrieval, configurable embeddings, OpenAI-compatible API keys, quotas and usage reports.
- **Phase 3**: organizations/teams, granular RBAC, agents and tools, audit trail, Langfuse and Prometheus/Grafana integration.
- **Phase 4**: Kubernetes deployments, GPU-aware placement, autoscaling, multi-cluster and air-gapped packaging.

## Security and operations

Passwords use Argon2 hashing; tokens are signed with an environment-provided secret and have an expiry. Admin-only endpoint registration and model approval are enforced server-side. Conversation access is owner-scoped. Provider URLs are administrator-controlled and should be limited to trusted internal networks in deployed environments. Validate and restrict outbound provider network access to reduce server-side request forgery risk. Do not use this initial local-account implementation as a substitute for an organization identity provider in a multi-tenant production deployment. Set a unique secret, terminate TLS at a trusted proxy, and restrict outbound provider network access.
