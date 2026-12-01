# OMRAG UI (core build)
npm install · npm run dev · npm run build
Serve from FastAPI: copy `dist/` into the static folder and mount it with `StaticFiles(directory="static", html=True)`.
Verify offline: disconnect the network, run `npm run preview`, open DevTools > Network and confirm zero external requests.
Set `VITE_API_URL` to change the backend (default http://localhost:8000). If it is unreachable, results fall back to mock data tagged "sample data".
