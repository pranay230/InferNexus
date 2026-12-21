# InferNexus product vision

## Product in one sentence

InferNexus is a self-hosted control plane and inference gateway that lets an organization run, govern, and use AI models from one private platform, regardless of which supported runtime hosts them.

## Why this product exists

Teams adopting AI face a split between model infrastructure and the people who need models. Runtime operators install and maintain inference services; administrators decide which models are safe and useful; developers integrate different APIs; employees need a reliable place to use approved models. Direct connections create duplicated credentials and provider-specific code, while hosted services can conflict with privacy, network, or cost requirements.

InferNexus brings these workflows together. It keeps provider endpoints behind a controlled gateway, gives administrators a clear approval surface, and gives users a persistent workspace. The platform should make private AI infrastructure understandable and usable without requiring each team to become an expert in every inference runtime.

## Product principles

1. **Private by default.** Prompts and model traffic flow from the client through the InferNexus backend to administrator-configured providers. The browser never calls a provider directly. Self-hosting and restricted-network operation are first-class deployment modes.
2. **One gateway, multiple runtimes.** A stable internal provider contract hides runtime-specific discovery and inference details. Provider support is explicit and capability-aware; never imply an adapter works until it is implemented and verified.
3. **Approval before access.** Newly discovered models are unavailable to regular users until an administrator approves them. Authorization is enforced by the API, not only by the interface.
4. **Useful operation over decorative metrics.** Endpoint health, request outcomes, latency, and usage should help an operator answer what is available, what is failing, and who is using the platform. Estimated values must be labeled as estimates.
5. **Progressive complexity.** A small trusted team should be able to start with one host and one runtime. Organizations can add providers, access controls, APIs, retrieval, and orchestration as real needs emerge.
6. **Open and portable.** Use documented HTTP APIs, PostgreSQL-backed state, containers, and replaceable adapters. Avoid coupling the product to one model vendor or requiring a managed cloud control plane.

## Users and jobs to be done

### Platform administrator

- Connect an inference runtime and understand whether it is reachable.
- Discover available models, inspect their metadata, and approve or disable access.
- Manage accounts and, as the product matures, teams, roles, and identity-provider integration.
- Monitor availability, failures, latency, and consumption without exposing provider credentials.

### Runtime operator

- Know which endpoints and models are registered and which are currently available.
- Diagnose provider connectivity and inference failures from actionable status and logs.
- Eventually deploy and manage inference workloads, GPU placement, and capacity from the same platform.

### AI workspace user

- Sign in and see only models enabled for their access.
- Start, revisit, and delete conversations; select a model; receive streamed responses; and understand failures.
- Trust that conversation data is private to the user or team scope defined by the deployment.

### Application developer (later milestone)

- Integrate approved models through a documented OpenAI-compatible API and scoped keys.
- Use stable model identifiers, quotas, and usage records without learning each provider's API.

## Product experience

The initial user path is: an administrator starts the stack, creates the first admin account, registers an Ollama endpoint, discovers models, approves a model, and invites or enables users. A user signs in, chooses an approved available model, chats with streamed output, and returns to saved conversations. The administrator can inspect endpoint and request summaries.

The interface should make the current state legible: no endpoints, discovery in progress, no models found, approval required, endpoint unavailable, request running, request stopped, and request failed are distinct states with useful next actions. Roadmap areas should be visibly identified as unavailable until they work end to end.

## Scope and roadmap

The roadmap is ordered by user value and dependency. Each phase is a coherent product outcome; later phases must preserve the gateway and adapter boundaries established earlier.

### Foundation: trustworthy single-organization platform

This is the current product baseline and should be finished to a dependable standard before broadening scope:

- Local account registration and login, secure password storage, expiring sessions, and server-side admin/user access checks.
- Admin-managed inference endpoints, starting with working Ollama discovery and inference.
- Model catalog with metadata, availability, and explicit approval controls.
- User-owned persistent conversations and streamed chat through the backend gateway.
- Basic operational summary with clear provenance for measured and estimated token counts.
- Local Docker Compose deployment with PostgreSQL and a clear onboarding and troubleshooting path.

Foundation completion means a clean install can complete the onboarding journey, a user cannot access unapproved models or another user's conversations, failures are understandable, and persisted data behaves predictably across restarts.

### Phase 2: integrations and retrieval

- A documented OpenAI-compatible inference API with scoped API keys, revocation, quotas, and usage attribution.
- Additional provider adapters, initially vLLM and SGLang, with explicit feature/capability reporting.
- Document upload, parsing, embeddings, retrieval, and source references in chat, with access checks carried through every stage.
- Usage filters and exports useful for administrators and API-key owners.

### Phase 3: organization governance

- Organization/team boundaries and granular role-based access control.
- OIDC/SSO integration, invitations, account lifecycle controls, and audit events for administrative actions.
- Administratively managed agents and tools with explicit permissions and observable execution.
- Structured tracing and metrics integrations for diagnosis.

### Phase 4: managed inference operations

- Optional lifecycle management for supported inference deployments.
- GPU inventory and utilization, resource-aware placement, capacity controls, and deployment health.
- Kubernetes and multi-cluster operation, plus packaging for air-gapped environments.

## Out of scope for the foundation

Do not make the initial product depend on Kubernetes, cloud orchestration, GPU scheduling, billing, multi-tenant isolation, autonomous agents, or a vector database. Do not present estimated token counts as billing-grade usage. Do not expose raw provider endpoints or secrets to browser clients. Do not claim support for a runtime based only on a placeholder interface or navigation item.

## Core domain and boundaries

- **Identity and access:** users, roles, sessions, and later organization/team membership. Enforce access at API and data-query boundaries.
- **Endpoint registry:** provider type, base URL, enabled state, health observations, and discovery activity. Provider URLs are privileged configuration and require careful network policy in deployed environments.
- **Model catalog:** provider model identifier, display metadata, capabilities, observed availability, and approval state. A model is usable only when its endpoint is enabled and healthy enough for the relevant operation and access is approved.
- **Inference gateway:** resolves a public platform model identifier to an approved model and provider adapter, validates request options, forwards streaming responses, handles cancellation and errors, and records outcomes.
- **Conversation workspace:** user/team-scoped conversations, messages, selected model, and lifecycle. Persist the user's prompt and successful or failed request state consistently; do not leave misleading partial assistant responses after failure.
- **Usage and operations:** request outcome, latency, and provider-reported usage when available. Store usage provenance so estimates and provider values are distinguishable.
- **Web client:** consumes the platform API only. It must not own authorization decisions or provider-specific logic.

Keep the current modular monolith unless operational evidence requires splitting services. PostgreSQL is the source of truth for platform state. Use schema migrations before evolving production schemas; avoid relying on automatic table creation for upgrades. Redis, queues, object storage, and vector databases are introduced only with a concrete feature that needs them.

## Quality and security requirements

- Every API endpoint documents authentication, authorization, input limits, and error behavior.
- Passwords are hashed with a suitable password hashing algorithm; secrets are configuration-only and never committed.
- Provider requests have bounded timeouts and cancellation behavior. Provider errors are sanitized for users and useful in server logs.
- Restrict endpoint configuration and discovery to administrators. Validate schemes and apply deployment-level egress controls to reduce server-side request forgery risk.
- Scope conversation, document, key, and usage queries to the authorized owner or organization.
- Treat streaming as a lifecycle: success, provider failure, client disconnect, and cancellation each release resources and persist a coherent request outcome.
- Use database migrations, health/readiness checks, structured logs, and reproducible container builds as the product approaches production use.
- Provide accessible, responsive interfaces with loading, empty, error, and success states; preserve keyboard operation and readable contrast.
- Do not log prompt or response bodies by default. Make retention and deletion behavior explicit.

## Success measures

Measure product outcomes rather than feature count:

- A new administrator can reach a first successful chat without manual database edits.
- A user can only see and use models permitted by server-side policy.
- Users can return to conversations and see accurate request states after refresh or provider failure.
- Administrators can identify endpoint and model availability and understand request failure rates and latency.
- Adding a provider does not require provider-specific changes in the frontend or conversation domain.
- Deployments can upgrade schemas safely and recover platform state from documented backups.

Instrument exact numeric targets only after collecting a baseline from real deployments.

## Implementation guide for AI coding agents

When continuing work in this repository:

1. Read this vision, `README.md`, `docs/architecture.md`, and `docs/onboarding.md` before changing product behavior.
2. Inspect the current implementation and tests; treat code as the source of truth for what exists and these docs as the intended direction. Update docs when behavior or contracts change.
3. Complete user journeys vertically across backend, persistence, API, and frontend. A feature is incomplete if it is only a screen, endpoint stub, or adapter placeholder.
4. Preserve the provider adapter boundary and keep provider calls in the backend. Add explicit capability and failure behavior for every adapter.
5. Enforce access control in backend queries and routes; add coverage for both allowed and denied cases for security-sensitive changes.
6. Keep API contracts and frontend types aligned. Make loading, empty, error, cancellation, and success states explicit.
7. Prefer small, reviewable changes. Avoid adding infrastructure dependencies until a shipped feature requires them.
8. Update onboarding, architecture, environment examples, and this roadmap when setup steps, data models, API contracts, or product scope change.
9. Before calling a feature done, verify the end-to-end path and relevant regressions, and report the exact checks run and any remaining limitations.

## Decisions to revisit with evidence

- Whether the product's first supported deployment remains a trusted single organization or moves to organization isolation earlier.
- Which provider capabilities and model metadata can be represented consistently across Ollama, vLLM, and SGLang.
- Whether InferNexus should manage inference deployments or remain a control plane for externally operated runtimes.
- The appropriate data retention, backup, and deletion defaults for conversations and uploaded content.
- Which operational integrations provide enough value to justify their setup and maintenance cost.
