import requests
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

import config


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type(requests.RequestException),
    reraise=False,
)
def _tika_extract_http(file_bytes, timeout=60):
    endpoint = f"{config.TIKA_URL}/tika"
    headers = {"Accept": "text/plain"}
    response = requests.put(endpoint, data=file_bytes, headers=headers, timeout=timeout)
    response.raise_for_status()
    text = response.text.strip()
    return text or None


def extract_text(file_bytes, timeout=60):
    """
    Sends raw document bytes to the self-hosted Tika server with tenacity retries and returns plain text.
    """
    try:
        return _tika_extract_http(file_bytes, timeout=timeout)
    except Exception as error:
        print(f"  [Tika] extraction failed after retries: {error}")
        return None
