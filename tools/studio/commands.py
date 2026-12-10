"""Closed Studio command map. Manager commands remain the authority on writes."""
from dataclasses import dataclass
import json

from git_workspace import OID, allowed_path, branch_name, check_content
from release_source import FORMAT_VERSIONS, IDENTIFIER, ReleaseError, checked_version
from release_zip import RUN_ID


@dataclass(frozen=True)
class Command:
    preview: tuple
    apply: tuple = ()
    authority: str = ""
    input_data: str = ""
    phrase: str = ""
    run_id: str = ""

    @property
    def mutation(self):
        return bool(self.apply)


def read(*args):
    return Command(args)


def native(*args, input_data="", phrase=""):
    return Command((*args, "--dry-run"), (*args, "--apply"), "digest", input_data, phrase)


def planned(preview, apply, *, input_data="", phrase="", run_id="", authority=""):
    return Command(tuple(preview), tuple(apply), authority, input_data, phrase, run_id)


def require(condition):
    if not condition:
        raise ReleaseError("invalid_parameters", "Choose valid values for this operation.")


def keys(params, required=(), optional=()):
    require(set(required) <= set(params) <= set(required) | set(optional))


def text(value, limit, *, multiline=False):
    require(isinstance(value, str) and 0 < len(value) <= limit and bool(value.strip())
            and all(ord(c) >= 32 or multiline and c in "\n\r\t" for c in value)
            and not any(0xD800 <= ord(c) <= 0xDFFF for c in value))
    return value


def oid(value):
    require(isinstance(value, str) and OID.fullmatch(value))
    return value


def run(value):
    require(isinstance(value, str) and len(value) <= 160 and RUN_ID.fullmatch(value))
    return value


def choice(value, choices):
    require(isinstance(value, str) and value in choices)
    return value


def values(value, validator, limit=40):
    require(isinstance(value, list) and 0 < len(value) <= limit)
    checked = [validator(x) for x in value]
    require(len(set(checked)) == len(checked))
    return checked


def project(registry, value, *, portal=False, beta=False, registered=True):
    require(isinstance(value, str) and len(value) <= 60 and IDENTIFIER.fullmatch(value))
    if portal and value == "portal":
        return value
    if value not in registry.entries:
        from project_local import local_project
        if not beta:
            raise ReleaseError("unknown_project", "Select an active project.")
        local_project(registry, value, registered=registered)
    return value


def optional(args, params, key, option, validator):
    if key in params:
        args.extend((option, validator(params[key])))


def git(registry, action, params):
    if action == "refresh":
        keys(params)
        return read("git", "status", "--all")
    if action in ("fetch", "sync"):
        keys(params, optional=("project", "all", "projects"))
        require(len(params) == 1)
        if "all" in params:
            require(params["all"] is True)
            targets = ["--all"]
        elif "projects" in params:
            selected = values(params["projects"], lambda s: project(registry, s, portal=True))
            targets = [x for slug in selected for x in ("--select", slug)]
        else:
            targets = [project(registry, params.get("project"), portal=True)]
        return native("git", "sync", *targets, *(("--fetch-only",) if action == "fetch" else ()))
    if action in ("merge", "auto-merge"):
        keys(params, ("pulls",), ("method",))
        method = choice(params.get("method", "merge"), ("merge", "squash", "rebase"))
        prs = params["pulls"]
        require(isinstance(prs, list) and 0 < len(prs) <= 40)
        entries = []
        for pr in prs:
            require(isinstance(pr, dict))
            keys(pr, ("project", "number", "head", "base"))
            require(type(pr["number"]) is int and 0 < pr["number"] <= 2147483647)
            entries.append({"project": project(registry, pr["project"], portal=True), "number": pr["number"],
                            "head": oid(pr["head"]), "base": branch_name(pr["base"])})
        return native("git", action, "--batch-file", "{input}", "--method", method,
                      input_data=json.dumps(entries), phrase="MERGE" if action == "merge" else "AUTO-MERGE")
    if action not in ("commit", "push", "pr"):
        raise ReleaseError("unsupported_operation", "This Git operation is unavailable.")
    slug = project(registry, params.get("project"), portal=True, beta=action == "commit")
    args = ["git", action, slug]
    if action == "commit":
        keys(params, ("project", "branch", "files", "message"))
        paths = values(params["files"], lambda v: text(v, 320), 150)
        message = text(params["message"], 1000, multiline=True)
        check_content(message.encode())
        args += ["--branch", branch_name(params["branch"]), "--message=" + message]
        for name in paths:
            allowed_path(name)
            args.append("--file=" + name)
        return native(*args)
    if action == "push":
        keys(params, ("project", "branch"), ("to", "bootstrap"))
        args += ["--branch", branch_name(params["branch"])]
        optional(args, params, "to", "--to", branch_name)
        if "bootstrap" in params:
            require(params["bootstrap"] is True and "to" not in params and slug != "portal")
            args += ["--bootstrap"]
        return native(*args, phrase="PUSH")
    keys(params, ("project", "head", "base", "title"), ("body",))
    title = text(params["title"], 200)
    body = text(params["body"], 8000, multiline=True) if params.get("body") else ""
    if "body" in params:
        require(isinstance(params["body"], str))
    check_content((title + "\n" + body).encode())
    args += ["--head", branch_name(params["head"]), "--base", branch_name(params["base"]), "--title=" + title]
    return native(*args, *(("--body-file", "{input}") if body else ()), input_data=body, phrase="OPEN PR")


def deploy(registry, action, params):
    if action == "reload":
        keys(params)
        return native("deploy", "reload", phrase="RELOAD")
    require(action in ("status", "install", "adopt", "update", "rollback", "recover"))
    keys(params, optional=("project", "all", "projects", "ref") if action == "update" else
         ("project", "ref") if action == "install" else ("project",))
    require(len(set(params) & {"project", "projects", "all"}) == 1)
    args = ["deploy", action]
    validate = lambda s: project(registry, s, beta=True)
    if "all" in params:
        require(params["all"] is True)
        args += ["--all"]
    elif "projects" in params:
        args.extend(x for slug in values(params["projects"], validate) for x in ("--select", slug))
    else:
        args.append(validate(params["project"]))
    require("ref" not in params or "project" in params)
    optional(args, params, "ref", "--ref", oid)
    if action == "status":
        return read(*args)
    return native(*args, phrase={"adopt": "ADOPT", "recover": "RECOVER", "rollback": "ROLL BACK"}.get(action, ""))


def generator(registry, action, params):
    require(action in ("create", "suggest", "validate", "register", "activate", "remote", "protect"))
    if action in ("create", "suggest"):
        allowed = ("name", "slug", "namespace", "description", "version", "minecraft", "license", "tags", "status", "mod")
        keys(params, ("minecraft",), allowed)
        for key in ("name", "slug", "namespace", "description", "version", "license", "status"):
            if key in params:
                text(params[key], 400)
        values(params["minecraft"], lambda v: choice(v, FORMAT_VERSIONS), 10)
        if "tags" in params:
            require(not params["tags"] or bool(values(params["tags"], lambda v: text(v, 45), 20)))
            require(isinstance(params["tags"], list))
        if "mod" in params:
            require(type(params["mod"]) is bool)
        args = ("project", "create", "--config", "{input}")
        if action == "suggest":
            return Command((*args, "--dry-run"), input_data=json.dumps(params))
        return planned((*args, "--dry-run"), args, input_data=json.dumps(params))
    keys(params, ("project",))
    slug = project(registry, params["project"], beta=action in ("validate", "register", "activate"),
                   registered=action == "activate")
    args = ("project", action, slug)
    if action == "validate":
        return read(*args)
    if action == "register":
        require(slug not in registry.entries)
        return planned(("project", "validate", slug), args)
    return native(*args, phrase={"remote": "CREATE REPOSITORY", "protect": "SET PROTECTION"}.get(action, ""))


def release(registry, action, params):
    if action in ("plan", "prepare", "build"):
        keys(params, ("project",), ("version", "bump", "minecraft", "notes", "target", "targets", "type", "loaders", "ref"))
        slug = project(registry, params["project"])
        args = ["release", slug]
        kind = choice(params.get("type", "all"), ("all", "datapack", "mod"))
        require(not ({"target", "targets"} <= params.keys()))
        if "targets" in params:
            targets = values(params["targets"], lambda v: choice(v, ("github", "modrinth", "curseforge")), 3)
        else:
            targets = [choice(params.get("target", "all"), ("all", "github", "modrinth", "curseforge"))]
        p = registry.resolve(slug)
        mods = {v for v in ("modrinth", "curseforge") if p.mod.get("id") and p.mod.get(v)}
        allowed = (set(p.targets) if kind != "mod" else set()) | (mods if kind != "datapack" else set())
        require(bool(allowed) and (targets == ["all"] or set(targets) <= allowed))
        args.extend(x for target in targets for x in ("--target", target))
        args += ["--type", kind]
        require(not ({"version", "bump"} <= set(params)))
        require("ref" not in params or not ({"version", "bump", "notes"} & set(params)))
        optional(args, params, "version", "--version", checked_version)
        optional(args, params, "ref", "--ref", oid)
        if "bump" in params:
            require(params["bump"] is True)
            args += ["--bump"]
        for key, flag, allowed in (("minecraft", "--minecraft", FORMAT_VERSIONS),
                                   ("loaders", "--loader", ("fabric", "forge", "neoforge", "quilt"))):
            if key in params:
                args.extend(x for v in values(params[key], lambda v: choice(v, allowed), 10) for x in (flag, v))
        notes = ""
        if "notes" in params:
            notes = text(params["notes"], 8000, multiline=True)
            check_content(notes.encode())
            args += ["--notes-file", "{input}"]
        preview = (*args, "--dry-run")
        if action == "plan":
            return Command(preview, input_data=notes)
        require(action != "prepare" or "ref" not in params and bool(notes) and bool({"version", "bump"} & set(params)))
        require(action != "build" or "ref" in params)
        return planned(preview, args, input_data=notes)
    if action in ("runtime-plan", "runtime"):
        keys(params, ("run_id", "artifact", "loader", "minecraft"), ("historical", "accept_eula"))
        filename = text(params["artifact"], 200)
        require(filename.endswith(".jar") and not any(c in filename for c in ("/", "\\", ":")))
        args = ["runtime", run(params["run_id"]), "--artifact=" + filename, "--loader",
                choice(params["loader"], ("fabric", "forge", "neoforge", "quilt")),
                "--minecraft", choice(params["minecraft"], FORMAT_VERSIONS)]
        optional(args, params, "historical", "--historical-version", lambda v: choice(v, ("1.0.0", "1.0.1")))
        if action == "runtime-plan":
            require("accept_eula" not in params)
            return read(*args, "--dry-run")
        require(params.get("accept_eula") is True)
        return native(*args, "--accept-eula")
    require(action in ("status", "resume", "verify", "preflight", "publish", "clean", "tag", "push-tag"))
    optional_fields = {"resume": ("ref",), "publish": ("announce",)}.get(action, ())
    keys(params, ("run_id",), optional_fields)
    run_id = run(params["run_id"])
    status = ("status", run_id)
    if action == "status":
        return read(*status)
    if action == "preflight":
        return read("preflight", run_id, "--dry-run")
    if action in ("tag", "push-tag"):
        return native("release-tag", run_id, *(("--push",) if action == "push-tag" else ()),
                      phrase="PUSH TAG" if action == "push-tag" else "TAG")
    if action == "clean":
        return planned(("clean", run_id), ("clean", run_id, "--apply"), phrase="CLEAN", run_id=run_id)
    if action == "verify":
        return planned(status, ("verify", run_id), run_id=run_id)
    if action == "resume":
        args = ["resume", run_id]
        optional(args, params, "ref", "--ref", oid)
        return planned(status, args, run_id=run_id)
    args = ["resume", run_id, "--authorize", run_id]
    if "announce" in params:
        require(params["announce"] is True)
        args += ["--announce"]
    return planned(("preflight", run_id, "--dry-run"), args, run_id=run_id,
                   phrase="PUBLISH AND ANNOUNCE" if "announce" in params else "PUBLISH")


def operation(registry, name, params):
    from studio.operations import ApiError
    if not isinstance(name, str) or not isinstance(params, dict):
        raise ApiError(400, "invalid_parameters", "Select an operation and object parameters.")
    if name == "settings.check" and set(params) == {"service"}:
        try:
            return read("connections", choice(params["service"], ("github", "modrinth", "curseforge", "discord")))
        except ReleaseError as exc:
            raise ApiError(400, exc.code, str(exc)) from None
    category, _, action = name.partition(".")
    handler = {"git": git, "deploy": deploy, "project": generator, "release": release}.get(category)
    if not handler:
        raise ApiError(400, "unsupported_operation", "This operation is unavailable in Studio.")
    try:
        return handler(registry, action, params)
    except (ReleaseError, OSError) as exc:
        if not isinstance(exc, ReleaseError):
            raise ApiError(404, "local_input_unavailable", "The selected local input is unavailable.") from None
        raise ApiError(400, exc.code, str(exc)) from None
