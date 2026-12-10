"""Service readiness through existing publisher and Discord read adapters."""
from release_delivery import Discord
from release_source import ReleaseError
from publish_platforms import Http, Platforms, environment_credentials


def local_connections(registry):
    values = environment_credentials(gh_cli=True)
    try:
        Discord(registry.portal).check()
        discord = "configured"
    except ReleaseError:
        discord = "unconfigured"
    return values, {"github": "configured" if "github" in values else "unconfigured",
                    "modrinth": "configured" if "modrinth" in values else "unconfigured",
                    "curseforge": "configured" if {"cf_core", "cf_author"} <= values.keys()
                    else "partly_configured" if {"cf_core", "cf_author"} & values.keys() else "unconfigured",
                    "discord": discord}


def connections(registry, service=None, *, adapters=None, bot=None):
    credentials, states = local_connections(registry)
    if service is None:
        return {"services": states}
    state = states[service]
    if state != "configured" and not adapters and not bot:
        return {"service": service, "status": state, "next_action": "configure_connection"}
    api = adapters or Platforms(Http(True), credentials)
    try:
        if service == "github":
            if not api.gh("/user").get("login"):
                raise ValueError
        elif service == "modrinth":
            if not api.mr("/user").get("id"):
                raise ValueError
        elif service == "curseforge":
            pid = next((p.targets["curseforge"] for p in map(registry.resolve, registry.entries)
                        if p.targets.get("curseforge")), None)
            if not pid or api.cf(f"/mods/{pid}").get("id") != pid or not api.authors("/game/versions"):
                raise ValueError
        else:
            selected = next(iter(registry.entries), None)
            if not selected:
                raise ValueError
            adapter = bot or Discord(registry.portal)
            adapter.check()
            adapter.invoke({"project": selected, "version": "0.0.0", "kind": "update",
                            "notes": "Development Center read-only connection check."}, lookup=True)
    except (ReleaseError, OSError, ValueError, KeyError, TypeError):
        return {"service": service, "status": "unavailable", "next_action": "inspect_connection",
                "blockers": [{"code": "connection_unconfirmed", "message": "Could not confirm this read-only connection."}]}
    return {"service": service, "status": "connected", "next_action": "none"}
