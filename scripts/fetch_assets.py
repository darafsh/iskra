"""Download the pinned Bootstrap asset once; never contact a CDN from a visitor's browser."""
from base64 import b64encode
from hashlib import sha384
from pathlib import Path
from urllib.request import urlopen

URL = "https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css"
EXPECTED = "QWTKZyjpPEjISv5WaRU9OFeRpok6YctnYmDr5pNlyT2bRjXh0JMhjY6hW+ALEwIH"
with urlopen(URL, timeout=30) as response:
    data = response.read(1_000_000)
if b64encode(sha384(data).digest()).decode() != EXPECTED:
    raise SystemExit("Bootstrap integrity check failed; no file written.")
output = Path(__file__).resolve().parents[1] / "app/static/bootstrap.min.css"
output.parent.mkdir(parents=True, exist_ok=True)
output.write_bytes(data)
print("Saved Bootstrap 5.3.3 to", output)
