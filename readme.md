# AI Personal Assistance

## Current features:
- [x] Safeguard for destructive actions, by asking user confirmation before taking those actions.
- [x] Gmail integration, sending & reply email
- [x] Events/Google Calendar 
  - [x] Create new event
  - [x] Add participants, send the invitation by email
  - [x] Reschedule on conflicting event, etc.
  - [x] Delete/update events.
- [x] Browse the internet
- [x] Document & simple chart handling
- [ ] Coding Agents


Todo:
- [ ] Document generation: Create and export to docx and pdf.
- [ ] Speech to text: Transcribe into text.
- [ ] Automated meeting minutes (_Notulen_): Real-time voice listening and summarize for meetings.
- [ ] Automated Social Media Postings: Automated post to any social media including twitter, facebook, instagram, tiktok, etc. 


## Quickstart

1. Sync the project with `uv`:

```bash
uv sync --dev
```

2. Configure environment:

```bash
cp .env.example .env
```

3. Run locally:

```bash
uv run langgraph dev
```

## Tests and lint

```bash
make test
make integration-tests
make lint
make format
```

Integration tests are skipped unless `ANTHROPIC_API_KEY` is set.

## Reference docs

- LangChain quickstart: https://docs.langchain.com/oss/python/langchain/quickstart
- LangChain deployment: https://docs.langchain.com/oss/python/langchain/deploy
