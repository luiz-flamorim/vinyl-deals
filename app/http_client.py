"""One polite HTTP client shared by every source: one request at a time per shop."""
import json
import ssl
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

MAX_BYTES = 15_000_000


class SourceError(Exception):
    """A message that is safe to show to the user."""


class BlockedError(SourceError):
    """The shop refused access. The source stays off until the app restarts."""


class NotFound(SourceError):
    pass


def ssl_context():
    context = ssl.create_default_context()
    if not context.cert_store_stats()["x509_ca"] and Path("/etc/ssl/cert.pem").exists():
        context.load_verify_locations("/etc/ssl/cert.pem")
    return context


class HttpClient:
    def __init__(self, settings, opener=None, sleep=time.sleep, clock=time.monotonic):
        self.settings = settings
        self.sleep, self.clock = sleep, clock
        context = ssl_context()
        self.open = opener or (lambda request, timeout: urllib.request.urlopen(request, timeout=timeout, context=context))
        self.guard = threading.Lock()
        self.hosts = {}

    def get(self, url, patient=False):
        """patient=True waits out a 'slow down' reply. Otherwise it fails quickly."""
        host = urlsplit(url).hostname
        with self.guard:
            state = self.hosts.setdefault(host, {"lock": threading.Lock(), "next": 0, "blocked": False})
        settings = {**self.settings, **self.settings.get("hosts", {}).get(host, {})}
        with state["lock"]:
            pause = settings["firstRetrySeconds"]
            for attempt in range(1, settings["maxTries"] + 1):
                if state["blocked"]:
                    raise BlockedError("This shop refused access, so the app has stopped asking it.")
                if not patient and state["next"] - self.clock() > 10:
                    raise SourceError("The shop asked us to slow down. Try again in a minute.")
                self.sleep(max(0, state["next"] - self.clock()))
                state["next"] = self.clock() + settings["secondsBetweenRequests"]
                try:
                    request = urllib.request.Request(url, headers={"User-Agent": settings["userAgent"]})
                    with self.open(request, settings["timeoutSeconds"]) as reply:
                        body = reply.read(MAX_BYTES + 1)
                        if len(body) > MAX_BYTES:
                            raise SourceError("The shop sent too much data.")
                        return body, reply.headers
                except urllib.error.HTTPError as error:
                    if error.code in (401, 403):
                        state["blocked"] = True
                        raise BlockedError("This shop refused access, so the app has stopped asking it.")
                    if error.code in (404, 410):
                        raise NotFound("The shop no longer lists this.")
                    if error.code != 429 and error.code < 500:
                        raise SourceError("The shop replied with error {}.".format(error.code))
                    retry = error.headers.get("Retry-After", "") if error.headers else ""
                    wait = max(int(retry) if retry.isdigit() else 0, pause)
                    state["next"] = self.clock() + wait
                    pause *= 2
                    if not patient:
                        raise SourceError("The shop is busy. Try again in a minute.")
                except (urllib.error.URLError, OSError):
                    if not patient or attempt == settings["maxTries"]:
                        raise SourceError("Could not reach the shop. Check the internet connection.")
            raise SourceError("The shop is still busy. Try again later.")

    def get_json(self, url, patient=False):
        body, _ = self.get(url, patient)
        try:
            return json.loads(body)
        except ValueError:
            raise SourceError("The shop's reply was not in the expected format.")
