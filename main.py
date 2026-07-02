from fastapi import FastAPI, Query, HTTPException
import requests
import os

app = FastAPI(
    title="Affise → Singular Cost API",
    version="1.0"
)

AFFISE_API_KEY = os.getenv("AFFISE_API_KEY")

if not AFFISE_API_KEY:
    raise Exception("AFFISE_API_KEY environment variable not set")

HEADERS = {
    "API-Key": AFFISE_API_KEY
}

AFFISE_BASE = "https://api-axponent.affise.com"
OFFER_ID = 3114


@app.get("/cost")
def get_cost(
    start_date: str = Query(...),
    end_date: str = Query(...)
):
    print("New Version of code is running")
    try:

        stats_response = requests.get(
            f"{AFFISE_BASE}/3.0/stats/custom",
            headers=HEADERS,
            params=[
                ("filter[date_from]", start_date),
                ("filter[date_to]", end_date),
                ("filter[offer]", str(OFFER_ID)),
                ("slice[]", "day")
            ],
            timeout=60
        )

        stats_response.raise_for_status()

        stats_json = stats_response.json()

        if stats_json.get("status") != 1:
            raise Exception("Unable to fetch stats from Affise")

        # Hardcoded Offer Metadata
        offer = {
            "title": "Water Sort Puzzle (AOS, IN) - CPE [BB] [GrowBolt]",
            "bundle_id": "com.TapNovaGames.WaterSort"
        }

        result = []

        for row in stats_json.get("stats", []):

            confirmed = row.get("actions", {}).get("confirmed", {})
            traffic = row.get("traffic", {})

            result.append({
                "date": f"{start_date[:7]}-{int(row['slice']['day']):02d}",
                "campaign_id": str(OFFER_ID),
                "campaign_name": offer["title"],
                "site_public_id": offer["bundle_id"],
                "country": "IN",
                "os": "Android",
                "clicks": int(traffic.get("raw", 0)),
                "installs": int(confirmed.get("count", 0)),
                "cost": float(confirmed.get("revenue", 0)),
                "currency": "INR"
            })

        return result

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


@app.get("/")
def home():
    return {
        "status": "success",
        "message": "Affise → Singular Cost API is running"
    }