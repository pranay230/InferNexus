# InferNexus onboarding

This guide takes a new administrator from an empty local installation to the first streamed chat. The MVP is designed for a trusted single organization environment; its first registered account becomes the administrator.

## 1. Start the platform

Install Docker Desktop with Compose support. From the repository root, copy `.env.example` to `.env`, replace the database password and `INFERNEXUS_SECRET_KEY`, then run:

```powershell
Copy-Item .env.example .env
docker compose up --build
```

The web application is at http://localhost:3000 and the FastAPI OpenAPI page is at http://localhost:8000/docs. PostgreSQL and Ollama data are kept in named Docker volumes.

## 2. Prepare a local Ollama model

Ollama runs as a separate service in Compose. In another terminal, pull a modest model to get started:

```powershell
docker compose exec ollama ollama pull qwen2.5:3b
```

The download can take time and requires disk space. You can choose another model that fits your machine. The Ollama endpoint must be reachable from the API container.

## 3. Create the administrator account

Open the web app and choose **Create account**. The first account created in a fresh database gets the admin role. Register only the intended administrator first. Later accounts receive the user role. The current MVP does not include invitations, password reset, OIDC, or user management screens.

## 4. Register and approve a model

Open **ModelHub**, choose a provider, enter an endpoint name and base URL, then click **Connect & discover**. Use `http://ollama:11434` for the Ollama service in the supplied Compose network. For Ollama on the host, `http://host.docker.internal:11434` is commonly reachable from Docker Desktop; on Linux, configure host gateway networking as needed. vLLM and SGLang connect through their OpenAI-compatible API; enter the runtime's HTTP base URL (the UI's default port is only a suggestion) and make sure the API container can reach it. These adapters currently target unauthenticated local runtimes.

Discovered models appear in the model list. Click **Enable for users** to approve one. Only approved and available models appear in the workspace selector.

## 5. Send a prompt

Open **AI Workspace**, select the approved model, and start a conversation. Enter a prompt and press Enter to stream the answer; Shift+Enter adds a line. Use the square button to stop an active stream. Conversations and completed messages are stored in PostgreSQL and scoped to their owner.

## 6. Monitor usage

Admins can open **Overview** to see model counts, request count, input plus output token totals, average successful request latency, success rate, and endpoint status. Ollama does not return token usage in the current stream path, so the MVP estimates token counts from whitespace-delimited words. These figures are suitable for basic activity visibility, not billing.

## Troubleshooting

- **Discovery failed**: confirm the endpoint URL is reachable from the API container and Ollama is listening on port 11434. Use `docker compose logs api ollama` for details.
- **No models listed**: pull at least one model in Ollama, run discovery again, then approve it as an admin.
- **Chat reports provider failure**: check that the model is still available and endpoint is healthy; inspect API logs.
- **Login or database issue**: check `docker compose ps` and `docker compose logs db api`. Data persists in `postgres_data` across container restarts.

## API access

The browser stores a short-lived bearer token and calls FastAPI. For endpoint registration, discovery, and model approval, use the signed-in admin session. The API schema at `/docs` shows request and response details. The OpenAI-compatible API and API key management are planned for Phase 2.

## Current MVP limits

The implementation has Ollama endpoint discovery and streaming chat. vLLM and SGLang adapters, deployment lifecycle controls, GPU metrics, RAG, agents, API keys, SSO, multi-tenancy, audit logs, and production database migrations are later work. The other navigation modules are labeled roadmap areas and do not simulate features.
