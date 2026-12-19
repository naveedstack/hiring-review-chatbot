# Frontend: resume review web app

The Next.js web app for the resume review chatbot. Setup, environment variables and how to run it
together with the API are in the [root README](../README.md).

```bash
npm ci
npm run dev          # http://localhost:3000, expects the API at http://127.0.0.1:8000
```

- The browser calls the FastAPI backend directly. There are no Next.js API routes and no
  server-side data fetching. Change the API address with `NEXT_PUBLIC_API_URL` in `.env.local`
  (see `.env.local.example`).
- The app only displays what the API returns. It computes no rating, point, gate, total or rank.
- Checks: `npx tsc --noEmit`, `npm run lint`, `npm run build`.
- [FRONTEND_PLAN.md](FRONTEND_PLAN.md) has the build phases and the end-to-end results.
- [AGENTS.md](AGENTS.md): this Next.js version differs from older ones; read the bundled docs in
  `node_modules/next/dist/docs/` before changing Next-specific code.
