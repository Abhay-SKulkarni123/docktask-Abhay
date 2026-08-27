# SuperDocs — Frontend

The working React (Vite) app for the SuperDocs document-intelligence platform:
a way to create analysis runs, upload documents, walk the pipeline stages, and
review/approve grounded deliverables with a human gate.

This is the **product** frontend. The separate
[`superdocs-portfolio/`](../superdocs-portfolio) directory is the Next.js
case-study portfolio that presents the whole build.

## Stack

- React 19 + Vite
- Plain JSX (no TypeScript), ESLint (flat config)
- No UI library — bespoke dependency-free components

## Run

```bash
npm install
npm run dev      # http://localhost:5173
```

The dev proxy forwards `/api/*` to the backend at `http://127.0.0.1:8000`
(strips the `/api` prefix). Start the backend first — see the root
[README](../README.md).

## Production build

```bash
npm run build    # outputs to dist/
```

## API base

By default the app talks to the same-origin `/api` path. Point it at a live
backend by setting `VITE_API_URL` at build time:

```bash
# Linux/macOS
VITE_API_URL=https://api.yourdomain.com npm run build
```

Then serve the `dist/` folder from any static host. Ensure the backend's
`CORS_ORIGINS` includes the frontend origin.

## What's inside

- `src/views/` — Overview, Documents (upload), Runs (list), RunDetail (core UI)
- `src/components/` — StageStepper, AskPanel
- `src/api.js` — thin fetch wrapper over the backend REST API
- `src/session.js` — sessionStorage filter for current-tab runs

## Checks

```bash
npm run lint
npm run build
```
