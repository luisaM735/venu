# Frontend

React (Vite) mobile web client.

```bash
npm install
npm run dev     # http://localhost:5173 — /api is proxied to the backend on :8000
npm test        # Vitest + Testing Library
npm run build   # production build in dist/
```

| File | Role |
|---|---|
| `src/api.js` | Calls the Gateway (`/api/identify`, `/api/feedback`) |
| `src/App.jsx` | Chooses the screen from the backend's `outcome` |
| `src/components/ResultCard.jsx` | Result: label, photo area, description + origin, disclaimer, sources, Accept/Reject |
| `src/components/ClarifyPanel.jsx` | Retry screen with tries left and best guess |
| `src/components/FallbackPanel.jsx` | "Ask your server" |
| `src/components/ConfirmedPanel.jsx` | After Accept |
