# Nearnest frontend

React, TypeScript, Vite, Tailwind CSS, TanStack Query, Zustand, and React Hook Form UI for the Django API.

## Windows development

1. Start the backend and dependencies from the repository root. The Phase 1 database migration notes are in the root [README](../README.md).

   ```powershell
   docker compose up --build -d
   docker compose exec web python manage.py migrate
   ```

2. In a second PowerShell window:

   ```powershell
   cd frontend
   if (!(Test-Path .env)) { Copy-Item .env.example .env }
   npm install
   npm run dev
   ```

3. Open `http://localhost:5173`. The Vite development proxy sends `/api/*` requests to `http://localhost:8000`; no backend CORS change is required.

If Windows Application Control blocks Node native modules, run the frontend in a Linux Node container instead. From the repository root, this mounts the source and keeps dependencies in a Docker volume:

```powershell
$frontend = (Resolve-Path .\frontend).Path
docker run --rm -it `
  -p 127.0.0.1:5173:5173 `
  --mount "type=bind,source=$frontend,target=/app" `
  --mount "type=volume,source=nearnest-frontend-node-modules,target=/app/node_modules" `
  --workdir /app `
  --env VITE_API_PROXY_TARGET=http://host.docker.internal:8000 `
  node:22-bookworm-slim `
  sh -lc "npm ci && npm run dev -- --host 0.0.0.0"
```

Use `VITE_API_BASE_URL` to change the API prefix and `VITE_API_PROXY_TARGET` to change the local proxy target. These are public frontend configuration values, not secrets. Do not put credentials in `VITE_*` variables.

## Checks

```powershell
npm run lint
npm test
npm run build
```

## Implemented API integration

- Email registration, verification and resend
- Login, JWT refresh/rotation and logout
- Password reset request and confirmation
- Account read/update
- Workspace list, create and retrieve

Authentication tokens remain in memory and are cleared on page reload. The backend has no browser cookie session contract, so this avoids persisting bearer or refresh tokens in local storage. Search, listings, booking, and provider operations show an explicit not-yet-available state until their API phases are implemented; the UI does not substitute fixtures for backend inventory.
