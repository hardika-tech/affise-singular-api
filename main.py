from fastapi import FastAPI, Query, HTTPException
import requests
import os

app = FastAPI(
    title="Affise → Singular Cost API",
    version="4.0"
)

AFFISE_API_KEY = os.getenv("AFFISE_API_KEY")

if not AFFISE_API_KEY:
    raise Exception("AFFISE_API_KEY environment variable not set")

HEADERS = {
    "API-Key": AFFISE_API_KEY
}

AFFISE_BASE = "https://api-axponent.affise.com"

SINGULAR_CATEGORY_ID = "6a47a1179ca84e0229a638c4"

OFFERS_CACHE = None


def get_all_offers():

    global OFFERS_CACHE

    if OFFERS_CACHE is not None:
        return OFFERS_CACHE

    all_offers = []
    page = 1

    while True:

        response = requests.get(
            f"{AFFISE_BASE}/3.0/offers",
            headers=HEADERS,
            params={"page": page},
            timeout=180
        )

        response.raise_for_status()

        data = response.json()

        offers = data.get("offers", [])

        if not offers:
            break

        all_offers.extend(offers)

        page += 1

    OFFERS_CACHE = all_offers

    return all_offers


def get_singular_offers():

    offers = get_all_offers()

    singular_offers = []

    for offer in offers:

        categories = offer.get("categories", [])

        if SINGULAR_CATEGORY_ID in categories:

            singular_offers.append(offer)

    return singular_offers


@app.get("/")
def home():

    return {
        "status": "success",
        "message": "Affise → Singular Cost API is running"
    }


@app.get("/find-category")
def find_category():

    offers = get_singular_offers()

    result = []

    for offer in offers:

        result.append({
            "offer_id": offer.get("id"),
            "title": offer.get("title"),
            "bundle_id": offer.get("bundle_id"),
            "categories": offer.get("categories", [])
        })

    return {
        "category_id": SINGULAR_CATEGORY_ID,
        "total_matches": len(result),
        "offers": result
    }


@app.get("/offers")
def offers():

    offers = get_singular_offers()

    result = []

    for offer in offers:

        result.append({
            "offer_id": str(offer.get("id")),
            "campaign_name": offer.get("title"),
            "bundle_id": offer.get("bundle_id")
        })

    return result


@app.get("/cost")
def get_cost(
    start_date: str = Query(...),
    end_date: str = Query(...),
    offer_id: str | None = Query(None),
    bundle_id: str | None = Query(None)
):

    try:

        if not offer_id and not bundle_id:
            raise HTTPException(
                status_code=400,
                detail="Pass either offer_id or bundle_id"
            )

        singular_offers = get_singular_offers()

        selected_offer = None

        if offer_id:

            for offer in singular_offers:

                if str(offer.get("id")) == str(offer_id):
                    selected_offer = offer
                    break

        elif bundle_id:

            for offer in singular_offers:

                if offer.get("bundle_id") == bundle_id:
                    selected_offer = offer
                    break

        if not selected_offer:
            raise HTTPException(
                status_code=404,
                detail="Offer not found in Singular category"
            )

        offer_id = str(selected_offer.get("id"))

        payment = {}

        if selected_offer.get("payments"):
            payment = selected_offer["payments"][0]

        country = None
        os_name = None
        currency = "USD"

        if payment.get("countries"):
            country = payment["countries"][0]

        if payment.get("os"):
            os_name = payment["os"][0]

        if payment.get("currency"):
            currency = payment["currency"].upper()

        stats_response = requests.get(
            f"{AFFISE_BASE}/3.0/stats/custom",
            headers=HEADERS,
            params=[
                ("filter[date_from]", start_date),
                ("filter[date_to]", end_date),
                ("filter[offer]", offer_id),
                ("slice[]", "day")
            ],
            timeout=120
        )

        stats_response.raise_for_status()

        stats_json = stats_response.json()
        

        if stats_json.get("status") != 1:
            raise Exception(f"Affise Stats Error: {stats_json}")

        result = []

        for row in stats_json.get("stats", []):

            confirmed = row.get("actions", {}).get("confirmed", {})
            traffic = row.get("traffic", {})

            

            result.append({
                "date": f"{start_date[:7]}-{int(row['slice']['day']):02d}",
                "campaign_id": offer_id,
                "campaign_name": selected_offer.get("title"),
                "site_public_id": selected_offer.get("bundle_id"),
                "country": country,
                "os": os_name,
                "clicks": int(traffic.get("raw", 0)),
                "installs": int(confirmed.get("count", 0)),
                "cost": round(float(confirmed.get("charge", 0)),4),
                "currency": currency
            })

        return result

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )