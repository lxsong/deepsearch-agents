# DeepSearch Agents Frontend (Vue 3)

Vue 3 + TypeScript + Vite + Tailwind CSS + Ant Design Vue frontend for the DeepSearch Agents FastAPI backend.

## Run

```bash
cd frontend-vue
npm install
npm run dev
```

Or from the repository root:

```bash
npm install
npm run dev:vue
```

By default the app talks to `http://localhost:8000` and `ws://localhost:8000`.
Override with `frontend-vue/.env.local`:

```bash
VITE_API_BASE_URL=http://localhost:8000
VITE_WS_BASE_URL=ws://localhost:8000
```

## Backend Contract

- `POST /api/task`
- `POST /api/task/{thread_id}/cancel`
- `POST /api/upload`
- `GET /api/files`
- `GET /api/download`
- `WebSocket /ws/{thread_id}`
