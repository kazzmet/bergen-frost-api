import os
import urllib.request
import urllib.parse
import json
import base64
import ssl
from http.server import BaseHTTPRequestHandler, HTTPServer

# Henter Client ID trygt fra Render sine innstillinger
CLIENT_ID = os.environ.get("FROST_CLIENT_ID", "")
ssl_context = ssl._create_unverified_context()

def hent_stasjon(station_id):
    elements = "air_temperature,wind_speed,max(wind_speed_of_gust PT1H),relative_humidity,sum(precipitation_amount PT1H)"
    params = urllib.parse.urlencode({
        "sources": station_id,
        "referencetime": "latest",
        "elements": elements
    })
    domain = ".".join(["frost", "met", "no"])
    url = f"https://{domain}/observations/v0.jsonld?{params}"

    auth_str = base64.b64encode(f"{CLIENT_ID}:".encode("utf-8")).decode("utf-8")
    req = urllib.request.Request(url, headers={
        "Authorization": f"Basic {auth_str}",
        "User-Agent": "MinBergenVaerApp/1.0"
    })

    with urllib.request.urlopen(req, context=ssl_context) as response:
        data = json.loads(response.read().decode("utf-8"))
        vals = {}
        latest_time = ""
        for entry in data.get("data", []):
            if entry["referenceTime"] > latest_time:
                latest_time = entry["referenceTime"]
            for item in entry.get("observations", []):
                vals[item["elementId"]] = item["value"]

        return {
            "time": latest_time,
            "temp": vals.get("air_temperature"),
            "wind": vals.get("wind_speed"),
            "gust": vals.get("max(wind_speed_of_gust PT1H)"),
            "rain": vals.get("sum(precipitation_amount PT1H)"),
            "humidity": vals.get("relative_humidity")
        }

class FrostHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(parsed.query)
        station_id = query.get("station", ["SN50500"])[0]

        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()

        try:
            result = hent_stasjon(station_id)
            self.wfile.write(json.dumps(result).encode("utf-8"))
        except Exception as e:
            self.wfile.write(json.dumps({"error": str(e)}).encode("utf-8"))

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    server = HTTPServer(("0.0.0.0", port), FrostHandler)
    print(f"Frost-server kjører på port {port}")
    server.serve_forever()
