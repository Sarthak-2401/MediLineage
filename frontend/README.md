# MediLineage frontend

See the [project README](../README.md) for setup, doctor account creation, and the patient and genetics workflows. Start the modular Flask backend before running the Vite frontend.

```sh
npm ci
npm run dev
npm run lint
npm run build
```

Vite forwards same-origin /api requests to http://127.0.0.1:5000 by default.
