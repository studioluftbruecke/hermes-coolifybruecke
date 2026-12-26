"""A 25-application Coolify whose reads can fail one by one, for the "could not check" behaviour."""

import json
import sys

import test_snapshot as ts

N = 25
GOOD, BAD = "2026-12-01", "2026-12-02"


def row(app, status, day, uuid=None):
    return {"deployment_uuid": uuid or f"d-{app}-{day}", "application_uuid": app, "application_name": app,
            "status": status, "commit": "a" * 40, "created_at": f"{day}T00:00:00.000000Z",
            "finished_at": f"{day}T00:05:00.000000Z"}


class Coolify:
    """`broken` holds the paths (or "mcp", "metrics") that answer 500; `answers` overrides one path's answer."""

    def __init__(self, apps=N, failing=("app-20",)):
        self.apps = {f"app-{i:02d}": "running:healthy" for i in range(apps)}
        self.services = {}
        self.failing = set(failing)
        self.server = {"is_reachable": True, "is_usable": True}
        self.disk = None
        self.broken, self.answers, self.mcp_off = set(), {}, False

    def _deployments(self):
        good = [row(a, "finished", GOOD) for a in self.apps]
        return good, [row(a, "failed", BAD) for a in sorted(self.failing)]

    def _mcp(self, name, args):
        if "mcp rows" in self.broken and name == "list_deployments":
            return {"error": "Server error"}
        if name == "get_server_metrics":
            return {"current": {"disk_used_percent": self.disk}, "series": {}}
        rows = self._deployments()[0 if args["status"] == "finished" else 1]
        return {"data": rows, "_pagination": {"total": len(rows)}}

    def __call__(self, method, url, headers, body, timeout):
        client = sys.modules[ts._plugin().__name__ + ".coolify_client"]

        def answer(status, payload):
            return client.HttpResponse(status, json.dumps(payload).encode())

        failed = answer(500, {"message": "Server Error"})
        if url.endswith("/mcp"):
            call = json.loads(body)["params"]
            if self.mcp_off:
                return answer(404, {"message": "Not found."})
            if "mcp" in self.broken or ("metrics" in self.broken and call["name"] == "get_server_metrics"):
                return failed
            return answer(200, {"result": {"content": [{"text": json.dumps(self._mcp(call["name"], call["arguments"]))}]}})
        path = url.split("/api/v1")[-1].split("?")[0]
        token = headers.get("Authorization", "")[len("Bearer "):]
        if (path, token) in self.answers or path in self.answers:
            return answer(*self.answers.get((path, token), self.answers.get(path)))
        if path in self.broken:
            return failed
        if path.startswith("/deployments/applications/"):
            app = path.rsplit("/", 1)[-1]
            good, bad = self._deployments()
            if "history rows" in self.broken:
                return answer(200, {"message": "ok"})
            return answer(200, {"deployments": [r for r in bad + good if r["application_uuid"] == app]})
        return answer(200, {
            "/servers": [{"uuid": "s1", "name": "main", **self.server,
                          "settings": {"is_metrics_enabled": self.disk is not None}}],
            "/applications": [{"uuid": u, "name": u, "environment_id": 1, "status": s} for u, s in self.apps.items()],
            "/services": [{"uuid": u, "name": u, "environment_id": 1, "status": s} for u, s in self.services.items()],
            "/projects": [{"uuid": "p1", "name": "P"}],
            "/projects/p1": {"environments": [{"id": 1, "name": "staging"}]}, "/version": "4.6.0"}.get(path, []))


def fresh(action="tok", read=None):
    """(settings, secrets, kwargs of one uncached read)."""
    pkg = ts._plugin()
    cache = sys.modules[pkg.__name__ + ".snapshot"].SnapshotCache()
    return ts.settings(), ts.secrets(action, read), {"cache": cache, "cache_file": None}


def tick(coolify, data_dir, **tokens):
    """The lines the alert job delivers after its heading; [] when it stays silent."""
    get_setting, get_secret, kwargs = fresh(**tokens)
    text, facts = ts._plugin().tick_report(get_setting, get_secret, transport=coolify, data_dir=data_dir, **kwargs)
    assert facts["ok"], facts
    return text.splitlines()[1:]


def overview(coolify, **tokens):
    get_setting, get_secret, kwargs = fresh(**tokens)
    return ts._plugin().overview_text(get_setting, get_secret, transport=coolify, data_dir=None, **kwargs)


def served(coolify, **tokens):
    """The body of GET /snapshot."""
    get_setting, get_secret, kwargs = fresh(**tokens)
    status, body = ts._plugin().api_snapshot(get_setting, get_secret, transport=coolify, data_dir=None, **kwargs)
    assert status == 200
    return body
