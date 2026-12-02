# Weather-aware truck routing

A React + Django assessment implementation. The React app provides trip entry, three route choices, weather sampling at 10/25/50-mile checkpoints, load-aware risk classification, route ranking, a Leaflet map with risk-colored checkpoints and a weather corridor heat overlay, and a 0–48 hour forecast slider.

## Run locally

Requirements: Python 3.10+, Node.js 18+.

In PowerShell, start the backend in one terminal:

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py runserver
```

Start the frontend in a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the Vite URL shown in the terminal. The UI runs in demo weather mode if the routing or forecast providers are unavailable after geocoding succeeds.

## Providers

The API uses OpenStreetMap Nominatim for geocoding, OSRM public routing for three route alternatives, and Open-Meteo for forecasts. These public endpoints are suitable for development and assessment demos, not production service guarantees. Set provider URLs in `.env` to replace them. No API key is required by default.

## Risk and ranking

Each checkpoint's base level is assigned from the assessment's wind, rain, and snow bands; the highest applicable condition wins. Load overrides are applied to wind: any load at wind >=55 mph is No Travel; load >30,000 lb at 45–54 mph is No Travel; load >40,000 lb at 35–44 mph is raised to Severe. Routes are ranked lexicographically by severe miles, high miles, average risk score, then travel time. Any No Travel checkpoint makes the route ineligible for recommendation.

For a production deployment, use a routing provider with a documented alternatives API, a geocoding service with an appropriate usage policy, authenticated weather service as needed, and configure allowed origins and rate limits.

## Quick hosting on Render

This project can be deployed as a Render web service for the API and a Render static site for the React UI. Push the project folder to a GitHub repository, then create both services from that repository:

**Django web service**

- Root Directory: `backend`
- Build Command: `pip install -r requirements.txt`
- Start Command: `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT`
- Environment: `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY` (generate a secret), `DJANGO_ALLOWED_HOSTS=<your-api>.onrender.com`, `FRONTEND_ORIGIN=https://<your-site>.onrender.com`

**React static site**

- Root Directory: `frontend`
- Build Command: `npm install && npm run build`
- Publish Directory: `dist`
- Add a Rewrite rule: Source `/api/*`, Destination `https://<your-api>.onrender.com/api/*`. Use the API service's actual URL.

Create the backend service first so you know its URL. Create the static site next, then update `FRONTEND_ORIGIN` on the backend with the static site's URL and redeploy. Verify `https://<your-api>.onrender.com/api/health`, then open the static site's URL and plan a trip. Render's free web service sleeps after 15 minutes without traffic, so the first request after a quiet period may take around a minute to wake up.
