"""Direct local project descriptor resolution for registered development packs."""

import re

from deploy_store import safe
from release_source import IDENTIFIER, Project, ReleaseError, json_data


MANIFEST = ".ketket-project.json"
NAMESPACE = re.compile(r"[a-z0-9_.-]{1,63}")
DEVICE_NAME = re.compile(r"con|prn|aux|nul|com[1-9]|lpt[1-9]")
RESERVED = {"portal", "minecraft", "ketkets", "archives", "versions", "upload", "node_modules"}


def checked_slug(value):
    if (not isinstance(value, str) or len(value) > 60 or not IDENTIFIER.fullmatch(value)
            or value in RESERVED or DEVICE_NAME.fullmatch(value)):
        raise ReleaseError("invalid_project_slug", "Use a safe, unique lowercase slug.")
    return value


def valid_namespace(value):
    return (isinstance(value, str) and NAMESPACE.fullmatch(value) and value not in RESERVED
            and not value.endswith(".") and not DEVICE_NAME.fullmatch(value.split(".", 1)[0]))


def beta_root(registry):
    return safe(registry.portal.parent.parent / "Beta Projects")


def identity(registry, slug):
    checked_slug(slug)
    org = registry.data.get("organization")
    prefix = registry.data.get("repository_prefix", "datapack-")
    if (not isinstance(org, str) or not IDENTIFIER.fullmatch(org.casefold()) or not isinstance(prefix, str)
            or not IDENTIFIER.fullmatch(prefix + slug) or len(prefix + slug) > 100):
        raise ReleaseError("invalid_registry", "The registry organization and repository prefix must be valid.")
    return org, prefix + slug


def beta_path(registry, slug):
    return safe(beta_root(registry) / identity(registry, slug)[1])


def manifest(path):
    file = safe(path / MANIFEST)
    if not file.is_file():
        raise ReleaseError("local_project_missing", "Select a project created by Project Generator.")
    data = json_data(file.read_bytes(), "local project descriptor", "invalid_project_descriptor")
    if (not isinstance(data, dict) or data.get("schema_version") != 1
            or not valid_namespace(data.get("namespace")) or type(data.get("registered")) is not bool
            or data.get("status") not in ("development", "beta")):
        raise ReleaseError("invalid_project_descriptor", "The local project descriptor is invalid.")
    checked_slug(data.get("slug"))
    return data


def local_project(registry, slug, *, registered=True, path=None):
    organization, repository = identity(registry, slug)
    root = beta_path(registry, slug) if path is None else safe(path)
    data = manifest(root)
    if data["slug"] != slug or data.get("repository") != repository or data.get("organization") != organization:
        raise ReleaseError("project_identity_changed", "The local descriptor does not identify this project.")
    if registered and not data["registered"]:
        raise ReleaseError("project_not_registered", "Register this development project before using local managers.")
    if not isinstance(data.get("name"), str) or not data["name"]:
        raise ReleaseError("invalid_project_descriptor", "The local project name is missing.")
    return Project(slug, data["name"], repository, organization, root, data["namespace"], slug,
                   (), {}, {}, {}, local_development=True)


def deployment_project(registry, slug):
    if slug in registry.entries:
        return registry.resolve(slug)
    return local_project(registry, slug)
