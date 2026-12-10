"use strict";
const $ = (selector) => document.querySelector(selector);
const app = $("#view");
const names = {
  dashboard:"Dashboard", projects:"Projects", git:"Git Manager", deploy:"Deploy Manager",
  release:"Release Manager", new:"New Project", activity:"Activity", settings:"Settings"
};
let csrf, filters = {kind:"all", search:""}, activeReview;
let generation = 0;

function element(tag, css, value) {
  const result = document.createElement(tag);
  if (css) result.className = css;
  if (value !== undefined && value !== null) result.textContent = value;
  return result;
}
function append(parent, ...children) {
  for (const child of children) if (child) parent.append(child);
  return parent;
}
function link(text, href, css) {
  const node = element("a", css, text);
  node.href = href;
  if (href.startsWith("https://")) {
    node.target = "_blank";
    node.rel = "noopener noreferrer";
  }
  return node;
}
function button(text, action, css) {
  const node = element("button", css, text);
  node.type = "button";
  node.addEventListener("click", () => action(node));
  return node;
}
function words(value) {
  if (typeof value !== "string") return "Unknown";
  return value.replaceAll("_", " ").replace(/^./, c => c.toUpperCase());
}
const good = new Set(["equal","passed","verified","completed","managed","clean","running_server","active"]);
const warn = new Set(["behind","ahead","pending","pending_moderation","unmanaged","unknown","not_tested","awaiting_approval","dirty"]);
const bad = new Set(["failed","blocked","diverged","recovery_required","unavailable","uncertain"]);
function badge(value, label) {
  const tone = good.has(value) ? "good" : warn.has(value) ? "warn" : bad.has(value) ? "bad" : "";
  return append(element("span", "label " + tone), element("i", "dot " + tone), element("span", "", label || words(value)));
}
function time(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? "—" : new Intl.DateTimeFormat(undefined, {
    month:"short", day:"numeric", hour:"2-digit", minute:"2-digit"
  }).format(date);
}
function intro(title, text, actions) {
  return append(element("section", "intro"), append(element("div"), element("h1", "", title), text && element("p", "", text)), actions);
}
function panel(title, subtitle, content, foot) {
  return append(element("section", "panel"),
    append(element("header", "panel-head"), append(element("div"), element("h2", "", title), subtitle && element("p", "", subtitle))),
    content, foot && element("footer", "panel-foot", foot));
}
function table(headers, rows, scroll = false) {
  const head = element("tr");
  for (const h of headers) head.append(element("th", "", h));
  const body = element("tbody");
  for (const row of rows) {
    const tr = element("tr");
    for (const cell of row) tr.append(append(element("td"), cell instanceof Node ? cell : element("span", "", cell)));
    body.append(tr);
  }
  return append(element("div", "table-frame" + (scroll ? " scroll-body" : "")),
    append(element("table"), append(element("thead"), head), body));
}
function statusRows(entries) {
  const box = element("div", "panel-body line-items");
  for (const [label, value] of entries) box.append(append(element("div", "line-item"),
    element("span", "", label), value instanceof Node ? value : element("strong", "", value ?? "Unknown")));
  return box;
}
function note(text, css = "panel-body muted") { return element("p", css, text); }
function metric(label, value, sub, icon) {
  return append(element("article", "metric"), append(element("div", "metric-head"),
    element("span", "", label), element("span", "metric-icon", icon)), element("strong", "", value ?? "—"),
    element("small", "", sub));
}
function blockerText(entries) {
  return (entries || []).map(item => item.message || words(item.code)).filter(Boolean).join(" · ");
}
function gitBadge(info) {
  if (!info || info.status === "blocked" || info.status === "unavailable") return badge("unavailable", "Unavailable");
  if (info.status === "no_local_checkout") return badge(info.status, "No Git checkout");
  if (info.clean === false) return badge("dirty", info.relationship && info.relationship !== "equal" ?
    "Local changes · " + words(info.relationship) : "Local changes");
  return badge(info.relationship, info.relationship === "equal" ? "Up to date" : undefined);
}
async function request(path, body) {
  const opts = {credentials:"same-origin"};
  if (body) {
    opts.method = "POST";
    opts.headers = {"Content-Type":"application/json"};
    if (csrf) opts.headers["X-Studio-CSRF"] = csrf;
    opts.body = JSON.stringify(body);
  }
  const response = await fetch(path, opts);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error?.message || "Studio could not complete the request.");
  return data;
}
async function waitJob(started, output) {
  let job;
  for (let i = 0; i < 370; i++) {
    job = await request("/api/jobs/" + started.id);
    if (!["queued","running"].includes(job.state)) return job;
    if (output) output.textContent = words(job.state) + "…";
    await new Promise(resolve => setTimeout(resolve, 550));
  }
  throw new Error("The job is still running. Review its state in Activity.");
}
async function run(name, parameters, control, output) {
  control.disabled = true;
  output.textContent = "Queued…";
  try {
    const job = await waitJob(await request("/api/jobs", {operation:name, parameters}), output);
    updateOutput(output, job);
    if (job.state === "awaiting_approval") presentReview(job, output);
    return job;
  } catch (error) {
    output.textContent = error.message;
  } finally {
    control.disabled = false;
  }
}
function presentReview(job, output) {
  const dialog = $("#review");
  activeReview = {reference:job.output.review, output, operation:job.operation};
  const phrase = job.output.confirmation_phrase || "";
  const field = $("#review-code");
  field.required = Boolean(phrase);
  field.hidden = !phrase;
  $("#review-label").hidden = !phrase;
  $("#review-label").textContent = phrase ? "Type " + phrase + " to confirm" : "";
  $("#review-info").textContent = "Review " + job.output.review_reference + " expires in five minutes.";
  $("#review-scope").textContent = JSON.stringify(job.output.scope ? {scope:job.output.scope, plan:job.output.result} : job.output.result, null, 2);
  $("#review-code").value = "";
  if (!dialog.open) dialog.showModal();
}
$("#review-cancel").addEventListener("click", () => $("#review").close());
$("#review-form").addEventListener("submit", async event => {
  event.preventDefault();
  if (!event.isTrusted || !activeReview) return;
  const {reference, output, operation} = activeReview;
  activeReview = null;
  const code = $("#review-code").value;
  $("#review").close();
  try {
    const job = await waitJob(await request("/api/confirm", {review:reference, code}), output);
    updateOutput(output, job);
    if (job.state === "completed" && operation === "project.create") {
      location.hash = "#projects/beta-" + job.output.result.project;
    } else if (job.state === "completed" && operation === "project.activate") {
      location.hash = "#projects/" + job.output.result.project;
    } else if (job.state === "completed" && operation === "project.register") {
      render();
    }
  } catch (error) { output.textContent = error.message; }
});

function dashboard(data) {
  const out = element("output");
  const remote = data.remote;
  const refresh = button("↻  Check GitHub", async control => {
    const job = await run("git.refresh", {}, control, out);
    if (job && location.hash === "#dashboard") render();
  });
  const deploy = data.deployment;
  const updates = data.git_states.behind + data.git_states.diverged;
  const metrics = append(element("div", "summary"),
    metric("Active projects", data.active, "Publication registry", "▤"),
    metric("Local beta projects", data.beta, "Development workspace", "◇"),
    metric("Repositories behind", updates, "Compared with cached Git refs", "⑂"),
    metric("Pending release jobs", data.release_error ? null : data.pending_releases, "Local release records", "△"));
  const repositories = data.repositories.map(row => [
    row.project === "portal" ? "Portal" : link(row.project, "#projects/" + row.project), row.branch || "—",
    gitBadge(row), typeof row.behind === "number" ? row.behind : "—"
  ]);
  const remoteBody = remote.at ? append(element("div", "panel-body line-items"),
    append(element("div", "line-item"), element("span", "", "Open pull requests"), element("strong", "", remote.pulls.length)),
    ...remote.pulls.map(pr => append(element("div", "line-item"),
      append(element("div", "event-main"), link("#" + pr.number + " " + pr.title, pr.url),
        element("span", "", pr.project + (pr.blockers.length ? " · " + words(pr.blockers[0].code) : ""))), badge(pr.state))))
    : note("Check GitHub to load open pull requests and verification results.");
  const releaseRows = data.releases.map(row => {
    const states = [badge(row.verification, "ZIP " + words(row.verification).toLowerCase()),
      ...(row.publications || []).map(p => badge(p.status, words(p.platform) + " ? " + words(p.status))),
      ...(row.runtime || []).map(state => badge(state, "Runtime ? " + words(state)))];
    const notes = blockerText([...(row.blockers || []), ...(row.publications || []).flatMap(p => p.blockers || [])]);
    return [row.project || row.id, row.version || "—", append(element("div", "platforms"), ...states),
      append(element("div", "event-main"), element("span", "", words(row.next_action)), notes && element("span", "", notes))];
  });
  const recent = activityRows(data.activity);
  return append(element("div"),
    intro("Dashboard", "Local project health, deployments and release work.", append(element("div", "actions"), out, refresh)),
    metrics,
    append(element("div", "filters manager-tabs"),
      link("Review Git changes", "#git"), link("Inspect test installs", "#deploy"),
      link("Prepare a release", "#release"), link("Create a project", "#new")),
    append(element("div", "grid"),
      append(element("div", "stack"),
        panel("Repositories", "Local worktrees and tracking refs", repositories.length ?
          table(["Repository", "Branch", "Git status", "Behind"], repositories, true) :
          note(data.git_error?.message || "No repository state is available.")),
        panel("Release queue", "Latest local release records", releaseRows.length ?
          table(["Project", "Version", "Evidence", "Next action"], releaseRows, true) :
          note(data.release_error?.message || "No local release records."))),
      append(element("div", "stack"),
        panel("Test server", "Deployment Manager snapshot", statusRows([
          ["Server", badge(deploy.running === null ? "unknown" : deploy.running ? "running_server" : "stopped",
            deploy.running === null ? "Unknown" : deploy.running ? "Running" : "Stopped")],
          ["Managed installations", deploy.managed], ["Unmanaged installations", deploy.unmanaged],
          ["Blocked targets", deploy.blocked]]), deploy.error?.message),
        panel("Pull requests", remote.at ? "Last checked " + time(remote.at) : "GitHub status has not been checked", remoteBody,
          remote.at && remote.coverage < remote.total ? "Partial snapshot · " + remote.coverage + "/" + remote.total + " repositories checked." : null),
        panel("Recent activity", null, recent))));
}
function activityRows(rows) {
  return rows.length ? append(element("div", "panel-body line-items"), ...rows.slice(0, 8).map(row =>
    append(element("div", "line-item"), append(element("div", "event-main"),
      element("strong", "", words(row.operation)),
      element("span", "", [row.project, words(row.state)].filter(Boolean).join(" · "))),
    element("span", "when", time(row.at))))) : note("No activity has been recorded.");
}
function avatar(project) {
  const icon = element("span", "avatar", project.name.slice(0, 2).toUpperCase());
  if (project.icon) {
    const img = element("img");
    img.src = project.icon;
    img.alt = "";
    img.addEventListener("error", () => img.remove(), {once:true});
    icon.replaceChildren(img);
  }
  return icon;
}
function platforms(project) {
  return append(element("div", "platforms"), ...["GitHub","Modrinth","CurseForge"].map(p => project.platforms[p] ?
    link(project.platforms[p].includes("curseforge.com/minecraft/search?") ? "CurseForge ?" : p, project.platforms[p]) : element("span", "muted", p + " unconfigured")));
}
function projectList(projects) {
  const content = element("div");
  const search = element("input");
  search.type = "search";
  search.placeholder = "Find a project…";
  search.setAttribute("aria-label", "Find a project");
  search.value = filters.search;
  const choices = ["all", "active", "beta"].map(kind => button(words(kind), () => {
    filters.kind = kind;
    update();
  }));
  const box = append(element("div"), intro("Projects", "Active releases and local development packs."),
    append(element("div", "filters"), ...choices, search), content);
  function update() {
    choices.forEach((choice, i) => choice.setAttribute("aria-pressed", String(["all","active","beta"][i] === filters.kind)));
    const selected = projects.filter(p => (filters.kind === "all" || (filters.kind === "active") === p.active)
      && [p.name,p.slug,p.namespace].some(v => v?.toLowerCase().includes(filters.search.trim().toLowerCase())));
    const rows = selected.map(p => {
      const title = link("", "#projects/" + p.id, "namecell");
      append(title, avatar(p), append(element("span", "", p.name), p.slug && element("small", "", p.slug)));
      return [title, badge(p.status), element("span", "mono", p.namespace || "Unknown"), p.version || "—",
        p.minecraft.join(", ") || "Unknown", gitBadge(p.git), badge(p.deployment), words(p.mod), platforms(p)];
    });
    content.replaceChildren(panel("Project catalog", selected.length + " of " + projects.length + " projects", rows.length ?
      table(["Project","Status","Namespace","Version","Minecraft","Git","Deploy","Mod","Platforms"], rows) :
      note("No projects match this filter.")));
  }
  search.addEventListener("input", () => {filters.search = search.value;update();});
  update();
  return box;
}
function detail(project) {
  const result = element("output", "muted");
  const actions = append(element("div", "actions"), link("← All projects", "#projects"));
  if (project.slug && (project.active || project.registered)) {
    actions.append(button("Validate", control => run("project.validate", {project:project.slug}, control, result)));
  }
  if (project.registered && !project.active) {
    actions.append(button("Review activation", control => run("project.activate", {project:project.slug}, control, result), "primary"));
  }
  const fields = [
    ["Slug", project.slug || "Unregistered"], ["Namespace", project.namespace || "Unknown"],
    ["Product version", project.version || "Unknown"], ["Minecraft", project.minecraft.join(", ") || "Unknown"],
    ["Git", gitBadge(project.git)], ["Deployment", badge(project.deployment)], ["Mod distribution", words(project.mod)], ["Platforms", platforms(project)]
  ];
  const dl = element("dl", "detail-list");
  for (const [label,value] of fields) append(dl, element("dt", "", label), value instanceof Node ? append(element("dd"), value) : element("dd", "", value));
  return append(element("div"), intro(project.name, words(project.status), actions),
    append(element("div", "grid"),
      panel("Project details", null, append(element("div", "panel-body"), dl,
        project.metadata_error && note(project.metadata_error.message || "Metadata could not be read.", "errors"),
        project.deployment_blockers?.length && note(blockerText(project.deployment_blockers), "errors"), result)),
      panel("Manager tools", null, statusRows([
        ["Repository", link("Git Manager", "#git/" + (project.slug || ""))],
        ["Test installation", link("Deploy Manager", "#deploy/" + (project.slug || ""))],
        ["Release files", link("Release Manager", "#release/" + (project.slug || ""))],
        ["Project lifecycle", link("Project Generator", "#new/" + (project.slug || ""))]]))));
}
async function render() {
  const version = ++generation;
  const [key,id] = location.hash.slice(1).split("/");
  const view = Object.hasOwn(names,key) ? key : "dashboard";
  $("#section").textContent = names[view];
  for (const item of document.querySelectorAll("nav a")) {
    if (["git","deploy","release","new"].includes(item.dataset.view)) {
      const context = id?.startsWith("beta-") ? id.slice(5) : id;
      item.href = "#" + item.dataset.view + (context && !context.startsWith("legacy-") ? "/" + context : "");
    }
    if (item.dataset.view === view) item.setAttribute("aria-current","page");
    else item.removeAttribute("aria-current");
  }
  app.setAttribute("aria-busy","true");
  app.replaceChildren(note("Reading local workspace…", "state"));
  try {
    let content;
    if (view === "projects") {
      const data = await request("/api/projects");
      if (id) {
        const project = data.projects.find(p => p.id === id);
        content = project ? detail(project) : note("Project not found.");
      } else content = projectList(data.projects);
    } else if (view === "dashboard") content = dashboard(await request("/api/dashboard"));
    else content = await managerView(view, id);
    if (version === generation) app.replaceChildren(content);
  } catch (error) {
    if (version === generation) app.replaceChildren(intro(names[view]), note(error.message, "errors"));
  } finally {
    if (version === generation) app.setAttribute("aria-busy","false");
  }
}
function changeTheme() {
  const theme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = theme;
  localStorage.setItem("ketket-theme", theme);
  $("#theme span").textContent = theme === "dark" ? "Light mode" : "Dark mode";
}
$("#theme").addEventListener("click", changeTheme);
const savedTheme = localStorage.getItem("ketket-theme");
if (savedTheme === "light") changeTheme();

async function boot() {
  try {
    const launch = new URLSearchParams(location.hash.slice(1)).get("launch");
    if (launch) history.replaceState(null, "", "#dashboard");
    csrf = (await request("/api/session", launch ? {launch} : undefined)).csrf;
    const brand = element("img");
    brand.src = "/brand.png";
    brand.alt = "";
    brand.addEventListener("load", () => $(".brand").replaceChildren(brand), {once:true});
    addEventListener("hashchange", render);
    render();
  } catch (error) {
    app.setAttribute("aria-busy","false");
    app.replaceChildren(intro("Development Center"), note(error.message, "errors"));
  }
}
boot();
