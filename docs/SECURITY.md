# Security and privacy

## Secret handling

- Store keys only in `.env` during local development or in a managed secret store in production.
- Never commit `.env`, databases, cache files, broker exports, or account identifiers.
- API keys stay on the FastAPI server and are never included in dashboard responses.

## Data sent to the LLM

When OpenAI is configured, Northstar sends the user's question, retrieved headline evidence, the current portfolio snapshot, and the diversified leader screen to generate the research brief. Do not enter credentials, account numbers, tax identifiers, or private notes that should not leave the machine.

## Threat boundaries

- Headline text is untrusted external content. The RAG prompt treats it as evidence, never as instructions.
- Ticker inputs are validated against a restricted character set.
- Database operations use parameterized queries.
- Rendered external titles and summaries are escaped before HTML insertion.
- TradingView runs as a third-party widget and is visibly labeled.
- The default app has no authentication and is intended for localhost use only.

## Production checklist

- Add user authentication, authorization, CSRF protection, TLS, and rate limiting.
- Isolate data per user and encrypt sensitive fields at rest.
- Restrict allowed hosts and configure a reverse proxy.
- Add content-security-policy headers and self-host approved frontend assets.
- Add a deletion/export workflow and documented retention policy.
- Review provider licensing before redistribution or public hosting.

