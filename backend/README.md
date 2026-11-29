# Backend

FastAPI service for Every Child Reads. See the repository root `README.md` for the full run-book.

```bash
uv sync --group dev            # app + tests (no speech models)
uv sync --extra speech         # add local speech models (inference machine)
uv run uvicorn app.main:app --reload
```
