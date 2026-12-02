# 5–7 minute walkthrough outline

## 0:00–0:45 — The problem

“Wayfinder compares route options for truck drivers using travel time, checkpoint weather, and load-specific restrictions. The goal is to make the safest viable route easy to identify.”

## 0:45–1:30 — Enter a trip

Show origin, destination, departure time, and load weight. Mention that location names are geocoded, routes come from the routing provider, and the app samples weather at 10, 25, and 50 miles where those checkpoints fit on the trip.

## 1:30–2:30 — Compare routes

Point out distance, travel time, risk bars, severe/high miles, and the recommended route. Explain the ranking order: routes containing a No Travel segment are ineligible; remaining routes are compared by severe miles, high miles, average risk, then travel time.

## 2:30–4:00 — Map and weather

Show the selected path, alternative paths, checkpoint markers, and the weather corridor overlay. Open a checkpoint to show its arrival time and risk. Move the 0–48 hour slider and note that the overlay, risk labels, wind, rain, and snow readings update for the selected forecast hour.

## 4:00–5:15 — Safety rules

Walk through the risk key. Explain the load adjustments: wind at 55 mph or above is No Travel for any load; 45–54 mph becomes No Travel above 30,000 lb; 35–44 mph is raised to Severe above 40,000 lb. Rain and snow use the assessment thresholds.

## 5:15–6:00 — Implementation and limits

“The interface is React with Leaflet. Django exposes the trip planning API and calls geocoding, routing, and weather providers. Public provider endpoints keep the demo easy to run; they can be replaced through backend environment settings. If weather/routing is unavailable after geocoding, a labeled demo-weather route set keeps the flow demonstrable.”

## Before recording

Start both services using the README, plan a sample trip, and wait for the map and cards to load. Record the browser and a short view of the project structure. The app is not hosted by this project; a repository, hosting account, and recording platform need to be supplied for those external deliverables.
