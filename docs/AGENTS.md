# Documentation Guide

## Audience and ownership

- `platform-architecture.md`: maintainers and security reviewers; components, lifecycle, and trust boundaries.
- `frontend.md`: front-end behavior, DOM/API contracts, accessibility, and extension steps.
- `image-lifecycle.md`: Runtime/Platform image contents, build/push workflow, upstream Harness upgrades, and rollback.
- `linux-deployment.md`: authoritative Linux/WSL2 setup, validation, deployment, and troubleshooting workflow.
- `implementation-status.md`: dated implementation handoff; completed work, observed host connectivity, remaining deployment work, and acceptance criteria.
- Root `README.md`: operators and developers performing setup, deployment, and common tasks.

## Rules for future agents

- Describe the behavior that exists, not aspirational features.
- Update diagrams and boundaries when data flow, credentials, networks, persistence, or orchestration changes.
- Use examples with placeholder domains and secrets only.
- Link to source files rather than duplicating large implementation excerpts.
- Clearly distinguish enforced controls from labels or UI hints.
- Record known single-node limitations instead of silently implying multi-tenant production readiness.
