# Frontend

React 19 PWA (Vite, Tailwind 4, shadcn/ui, i18n te/en) for Every Child Reads.
See the repository root `README.md` for setup and the Demo Day run-book.

```bash
npm ci
npm run dev        # http://localhost:5173, proxies /api to the backend on :8000
npm run build      # dist/ is served by FastAPI from the same origin
npm run typecheck && npm run lint && npm test
npm run e2e        # Playwright, needs a running backend (fake profile) + backend/tests/fixtures/*.wav
```
