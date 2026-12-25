import json
import os
from datetime import datetime, timezone

import gspread
import requests

API_VERSION = "v27.0"
BASE_URL = f"https://graph.facebook.com/{API_VERSION}"


def get_insight_value(insights_obj: dict, metric_name: str) -> int:
    """Extract the latest metric value from Meta's insights payload."""
    data = insights_obj.get("data", []) if insights_obj else []
    for item in data:
        if item.get("name") == metric_name:
            values = item.get("values", [])
            if values:
                return values[-1].get("value", 0)
    return 0


def fetch_meta_metrics(page_id: str, ig_account_id: str, access_token: str) -> list:
    """Fetch Facebook Page and optional Instagram Business metrics."""
    # 1. Facebook Page metrics
    fb_params = {
        "fields": "followers_count,insights.metric(page_views_total,page_post_engagements).period(days_28)",
        "access_token": access_token,
    }
    fb_resp = requests.get(f"{BASE_URL}/{page_id}", params=fb_params, timeout=30)
    fb_resp.raise_for_status()
    fb_data = fb_resp.json()

    fb_followers = fb_data.get("followers_count", 0)
    fb_views = get_insight_value(fb_data.get("insights"), "page_views_total")
    fb_engagement = get_insight_value(fb_data.get("insights"), "page_post_engagements")

    # 2. Instagram Business metrics (optional)
    ig_followers = ""
    ig_media_count = ""

    if ig_account_id:
        ig_params = {
            "fields": "followers_count,media_count",
            "access_token": access_token,
        }
        ig_resp = requests.get(f"{BASE_URL}/{ig_account_id}", params=ig_params, timeout=30)
        ig_resp.raise_for_status()
        ig_data = ig_resp.json()

        ig_followers = ig_data.get("followers_count", 0)
        ig_media_count = ig_data.get("media_count", 0)

    today_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return [today_utc, fb_followers, fb_views, fb_engagement, ig_followers, ig_media_count]


def append_to_sheet(row: list) -> None:
    """Authenticate via Service Account JSON and append a row to Google Sheets."""
    creds_dict = json.loads(os.environ["GCP_SERVICE_ACCOUNT_JSON"])
    sheet_id = os.environ["GOOGLE_SHEET_ID"]
    worksheet_name = os.environ.get("WORKSHEET_NAME", "Sheet1")

    gc = gspread.service_account_from_dict(creds_dict)
    worksheet = gc.open_by_key(sheet_id).worksheet(worksheet_name)

    # Add headers on first run
    if not worksheet.get_all_values():
        worksheet.append_row([
            "Date (UTC)",
            "FB Followers",
            "FB Page Views (28d)",
            "FB Engagement (28d)",
            "IG Followers",
            "IG Media Count",
        ])

    worksheet.append_row(row, value_input_option="USER_ENTERED")
    print(f"Appended row: {row}")


def main() -> None:
    page_id = os.environ["FB_PAGE_ID"]
    ig_account_id = os.environ.get("IG_ACCOUNT_ID", "")
    access_token = os.environ["META_ACCESS_TOKEN"]

    row = fetch_meta_metrics(page_id, ig_account_id, access_token)
    append_to_sheet(row)


if __name__ == "__main__":
    main()
