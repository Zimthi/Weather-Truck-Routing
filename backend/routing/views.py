import math
from datetime import datetime, timedelta, timezone

import requests
from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST
from django.views.decorators.csrf import csrf_exempt
import json

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "WeatherTruckRouter/1.0 (assessment demo)"})
LEVELS = {"Low": 0, "Moderate": 1, "High": 2, "Severe": 3, "No Travel": 4}


def health(_request):
    return JsonResponse({"ok": True, "service": "weather-truck-routing"})


def geocode(place):
    try:
        response = SESSION.get(
            getattr(settings, "GEOCODING_FALLBACK_URL", "https://geocoding-api.open-meteo.com/v1/search"),
            params={"name": place, "count": 1, "language": "en", "format": "json"},
            timeout=12,
        )
        response.raise_for_status()
        results = response.json().get("results") or []
        if results:
            found = results[0]
            label = ", ".join(part for part in (found.get("name"), found.get("admin1"), found.get("country")) if part)
            return {"lat": float(found["latitude"]), "lon": float(found["longitude"]), "label": label or place}
    except (requests.RequestException, ValueError, TypeError, KeyError, IndexError):
        pass

    response = SESSION.get(settings.GEOCODING_URL, params={"q": place, "format": "jsonv2", "limit": 1}, timeout=12)
    response.raise_for_status()
    found = response.json()
    if not found:
        raise ValueError(f"Could not find location: {place}")
    return {"lat": float(found[0]["lat"]), "lon": float(found[0]["lon"]), "label": found[0].get("display_name", place)}


def route_options(origin, destination):
    coords = f"{origin['lon']},{origin['lat']};{destination['lon']},{destination['lat']}"
    response = SESSION.get(f"{settings.ROUTING_URL}/{coords}", params={"overview": "full", "geometries": "geojson", "steps": "false", "alternatives": "3"}, timeout=20)
    response.raise_for_status()
    routes = response.json().get("routes", [])[:3]
    if not routes:
        raise ValueError("The routing service returned no routes")
    return routes


def interpolate_line(coords, target_distance):
    walked = 0.0
    for i in range(1, len(coords)):
        a, b = coords[i - 1], coords[i]
        segment = haversine(a[1], a[0], b[1], b[0])
        if walked + segment >= target_distance:
            frac = (target_distance - walked) / max(segment, 1e-9)
            return [a[0] + (b[0] - a[0]) * frac, a[1] + (b[1] - a[1]) * frac]
        walked += segment
    return coords[-1]


def haversine(lat1, lon1, lat2, lon2):
    radius = 3958.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return radius * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def forecast(point, departure, forecast_hours):
    params = {
        "latitude": point[1], "longitude": point[0], "hourly": "precipitation,rain,snowfall,wind_speed_10m",
        "wind_speed_unit": "mph", "precipitation_unit": "inch", "snowfall_unit": "inch", "temperature_unit": "fahrenheit",
        "forecast_days": 7, "timezone": "UTC",
    }
    response = SESSION.get(settings.WEATHER_URL, params=params, timeout=15)
    response.raise_for_status()
    data = response.json()["hourly"]
    times = [datetime.fromisoformat(t).replace(tzinfo=timezone.utc) for t in data["time"]]
    arrival = departure + timedelta(hours=forecast_hours)
    series = []
    for offset in range(49):
        target = arrival + timedelta(hours=offset)
        idx = min(range(len(times)), key=lambda i: abs((times[i] - target).total_seconds()))
        wx = {"wind": float(data["wind_speed_10m"][idx] or 0), "rain": float(data["rain"][idx] or data["precipitation"][idx] or 0), "snow": float(data["snowfall"][idx] or 0), "time": times[idx].isoformat()}
        series.append(wx)
    return series


def classify(wx, load_lb):
    wind, rain, snow = wx["wind"], wx["rain"], wx["snow"]
    bands = ["Low"]
    if wind >= 55 or (45 <= wind < 55 and load_lb > 30000):
        return "No Travel"
    if 45 <= wind < 55:
        bands.append("Severe")
    elif 35 <= wind < 45:
        bands.append("High")
        if load_lb > 40000:
            bands.append("Severe")
    elif 25 <= wind < 35:
        bands.append("Moderate")
    bands.append("No Travel" if rain > 1.0 else "Severe" if rain >= .5 else "High" if rain >= .25 else "Moderate" if rain >= .1 else "Low")
    bands.append("No Travel" if snow > 3.0 else "Severe" if snow >= 2.0 else "High" if snow >= 1.0 else "Moderate" if snow >= .5 else "Low")
    return max(bands, key=lambda x: LEVELS[x])


def make_demo_route(origin, destination, index, departure, load_lb):
    # Visible fallback makes the interface usable when an external provider is unreachable.
    a, b = [origin["lon"], origin["lat"]], [destination["lon"], destination["lat"]]
    offset = (index - 1) * .035
    mid = [(a[0] + b[0]) / 2 + offset, (a[1] + b[1]) / 2 + offset]
    coords = [a, mid, b]
    distance = haversine(a[1], a[0], b[1], b[0]) * (1.18 + index * .1)
    duration = distance / (52 - index * 2) * 3600
    route = {"distance": distance * 1609.34, "duration": duration, "geometry": {"coordinates": coords}}
    return score_route(route, index, departure, load_lb, demo=True)


def score_route(route, index, departure, load_lb, demo=False):
    coords = route["geometry"]["coordinates"]
    distance_mi = route["distance"] / 1609.34
    duration_hr = route["duration"] / 3600
    checkpoints = []
    for miles in (10, 25, 50):
        if miles >= distance_mi:
            continue
        point = interpolate_line(coords, miles * 1609.34)
        eta = departure + timedelta(hours=duration_hr * miles / distance_mi)
        if demo:
            series = [{"wind": 12 + index * 8 + miles / 20 + max(0, math.sin((h + index * 7) / 8)) * 13, "rain": .02 * index + (0.18 if (h + index * 3) % 19 < 4 else 0), "snow": 0, "time": (eta + timedelta(hours=h)).isoformat()} for h in range(49)]
            wx = series[0]
        else:
            series = forecast(point, departure, duration_hr * miles / distance_mi)
            wx = series[0]
        for sample in series:
            sample["risk"] = classify(sample, load_lb)
        checkpoints.append({"miles": miles, "coordinates": point, "eta": eta.isoformat(), "weather": wx, "forecast": series, "risk": classify(wx, load_lb)})
    levels = [LEVELS[c["risk"]] for c in checkpoints]
    severe_miles = sum(1 for x in levels if x >= LEVELS["Severe"]) * 15
    high_miles = sum(1 for x in levels if x == LEVELS["High"]) * 15
    average = sum(levels) / len(levels) if levels else 0
    forbidden = any(x == LEVELS["No Travel"] for x in levels)
    return {"id": f"route-{index+1}", "name": f"Route {index+1}", "distanceMiles": round(distance_mi, 1), "durationHours": round(duration_hr, 1), "geometry": coords, "checkpoints": checkpoints, "summary": {"severeMiles": severe_miles, "highMiles": high_miles, "averageRisk": round(average, 2), "noTravel": forbidden}, "demoWeather": demo}


@csrf_exempt
@require_POST
def plan_trip(request):
    try:
        body = json.loads(request.body or "{}")
        origin_text, destination_text = body.get("origin", "").strip(), body.get("destination", "").strip()
        load_lb = float(body.get("loadWeight", 0))
        departure = datetime.fromisoformat(body.get("departure", "").replace("Z", "+00:00"))
        if not origin_text or not destination_text or not 0 <= load_lb <= 200000:
            return JsonResponse({"error": "Enter origin, destination, and a load from 0 to 200,000 lb."}, status=400)
        if departure.tzinfo is None:
            departure = departure.replace(tzinfo=timezone.utc)
        origin, destination = geocode(origin_text), geocode(destination_text)
        try:
            raw_routes = route_options(origin, destination)
            routes = [score_route(route, i, departure, load_lb) for i, route in enumerate(raw_routes)]
        except (requests.RequestException, KeyError, ValueError):
            routes = [make_demo_route(origin, destination, i, departure, load_lb) for i in range(3)]
        routes.sort(key=lambda r: (r["summary"]["noTravel"], r["summary"]["severeMiles"], r["summary"]["highMiles"], r["summary"]["averageRisk"], r["durationHours"]))
        recommended = next((r["id"] for r in routes if not r["summary"]["noTravel"]), None)
        return JsonResponse({"origin": origin, "destination": destination, "routes": routes, "recommendedRouteId": recommended, "departure": departure.isoformat()})
    except requests.RequestException as exc:
        return JsonResponse({"error": f"A map/geocoding service could not be reached: {exc}"}, status=502)
    except (ValueError, TypeError, KeyError) as exc:
        return JsonResponse({"error": str(exc) or "Invalid trip details."}, status=400)
