"use strict";

function updateOutput(output, job) {
  const data = job.output || {};
  const value = data.result || {};
  const errors = [data.error, ...(value.blockers || [])].filter(Boolean);
  const seen = new Set();
  const summary = append(element("div"), badge(job.state),
    value.next_action && element("span", "muted", " · " + words(value.next_action)));
  for (const problem of errors) {
    if (seen.has(problem.code)) continue;
    seen.add(problem.code);
    summary.append(element("div", "errors", [problem.code, problem.message].filter(Boolean).join(" · ")));
  }
  if (Object.keys(value).length && job.state !== "awaiting_approval") {
    summary.append(append(element("details"), element("summary", "", "Operation result"),
      element("pre", "", JSON.stringify(value, null, 2))));
  } else if (job.state === "awaiting_approval") {
    summary.append(button("Open review", () => presentReview(job, output)));
  }
  output.replaceChildren(summary);
}

function input(id, placeholder = "", type = "text", value = "") {
  const control = element("input");
  control.id = id;
  control.type = type;
  control.placeholder = placeholder;
  control.value = value;
  return control;
}
function labeled(label, control, wide = false) {
  const field = element("label", wide ? "wide" : "");
  if (control.id) field.htmlFor = control.id;
  return append(field, element("span", "", label), control);
}
function select(id, items, selected = "") {
  const control = element("select");
  control.id = id;
  for (const entry of items) {
    const [value, label, disabled] = Array.isArray(entry) ? entry : [entry, entry];
    const option = element("option", "", label);
    option.value = value;
    option.disabled = Boolean(disabled);
    control.append(option);
  }
  if ([...control.options].some(o => o.value === selected && !o.disabled)) control.value = selected;
  return control;
}
function textarea(id, placeholder) {
  const node = element("textarea");
  node.id = id; node.placeholder = placeholder;
  return node;
}
function check(value, description, checked = false) {
  const node = input("", "", "checkbox", value);
  node.checked = checked;
  return append(element("label", "check"), node, element("span", "", description));
}
function checks(title, values, chosen = []) {
  return append(element("fieldset", "wide"), element("legend", "", title),
    ...values.map(v => check(v, v, chosen.includes(v))));
}
const checked = parent => [...parent.querySelectorAll("input[type=checkbox]:checked")].map(input => input.value);
function feedback() {
  const node = element("output", "manager-output");
  node.setAttribute("aria-live", "polite");
  return node;
}
function commandButton(title, name, get, output, after, css = "") {
  return button(title, async control => {
    const params = get();
    if (!params) { output.textContent = "Complete the required selections."; return; }
    const job = await run(name, params, control, output);
    if (job && after) await after(job);
  }, css);
}
function projectPicker(data, context, route, {beta = false, portal = false} = {}) {
  const options = data.projects.filter(p => p.active || beta && p.slug);
  if (portal) options.unshift({slug:"portal", name:"Portal"});
  const picker = select(route + "-project", [["", "Select a project"], ...options.map(p => [p.slug,p.name])], context);
  picker.addEventListener("change", () => { location.hash = "#" + route + (picker.value ? "/" + picker.value : ""); });
  return picker;
}
function managerTable(title, headers, rows, empty, subtitle) {
  return panel(title, subtitle, rows.length ? table(headers, rows, true) : note(empty));
}
function managerLink(name, href) { return link(name, href); }
function searchable(section, label) {
  const rows = [...section.querySelectorAll("tbody tr")];
  if (!rows.length) return section;
  const inputBox = input("", label, "search");
  inputBox.setAttribute("aria-label", label);
  const result = element("output", "muted", rows.length + " rows");
  inputBox.addEventListener("input", () => {
    const query = inputBox.value.trim().toLowerCase();
    for (const row of rows) row.hidden = !row.textContent.toLowerCase().includes(query);
    const count = rows.filter(row => !row.hidden).length;
    result.textContent = count ? (count + " of " + rows.length) : "No matches";
  });
  const filters = append(element("div", "manager-toolbar panel-body"), inputBox, result);
  section.querySelector(".panel-head").after(filters);
  return section;
}


async function gitView(data, slug) {
  const grid = element("div", "manager-layout"), viewOutput = feedback();
  const picker = projectPicker(data, slug, "git", {beta:true,portal:true});
  const repoSelection = element("div"), pullSelection = element("div");
  const repositories = data.rows.map(row => {
    const project = data.projects.find(p => p.slug === row.project);
    const selectRow = check(row.project, "", row.project === picker.value);
    selectRow.firstChild.setAttribute("aria-label", "Select " + row.project);
    const projectLink = link("", "#git/" + row.project, "namecell");
    append(projectLink, project && avatar(project), element("span", "", project?.name || "Portal"));
    return [selectRow, projectLink, row.branch || "—", gitBadge(row),
      (row.ahead ?? "—") + " / " + (row.behind ?? "—"), row.change_count, blockerText(row.blockers) || "—"];
  });
  repoSelection.append(searchable(managerTable("Repositories", ["Select","Repository","Branch","Status","Ahead / behind","Changed paths","Blockers"],
    repositories, "No local repositories could be read."), "Filter repositories"));
  const pullRows = data.remote.flatMap(entry => entry.pull_requests.map(pr => ({...pr, project:entry.project})));
  pullSelection.append(managerTable("Pull requests", ["Select","Project","Pull request","Base","Verification","Eligibility","Blockers"],
    pullRows.map((pr,i) => {
      const checkPull = check(String(i), "");
      checkPull.firstChild.setAttribute("aria-label", "Select PR " + pr.number);
      const state = pr.ci.failed.length ? "failed" : pr.ci.pending.length ? "pending" : pr.ci.checks.length ? "passed" : "unknown";
      return [checkPull, pr.project, "#" + pr.number + " " + pr.title, pr.base_branch, badge(state),
        badge(pr.can_merge ? "passed" : "blocked", pr.can_merge ? "Ready" : pr.auto_merge ? "Auto-merge enabled" : "Review required"),
        blockerText(pr.blockers) || "—"];
    }), data.remote_at ? "No open pull requests in the last snapshot." : "Check GitHub to load open pull requests.",
      data.remote_at && "Checked " + time(data.remote_at)));
  const ready = onlyReady => checked(pullSelection).map(i => pullRows[Number(i)]).filter(pr => !onlyReady || pr.can_merge)
    .map(({project,number,head,base_branch}) => ({project,number,head,base:base_branch}));
  const picks = () => checked(repoSelection);
  const toolbar = append(element("div", "manager-toolbar"), labeled("Repository",picker),
    commandButton("Refresh GitHub", "git.refresh", () => ({}), viewOutput, job => {
      if (job.output?.result?.repositories && location.hash.startsWith("#git")) render();
    }),
    commandButton("Fetch selected", "git.fetch", () => picks().length && {projects:picks()}, viewOutput),
    commandButton("Sync selected", "git.sync", () => picks().length && {projects:picks()}, viewOutput),
    commandButton("Sync all", "git.sync", () => ({all:true}), viewOutput));
  const pullActions = append(element("div", "manager-toolbar"),
    commandButton("Merge selected ready PRs", "git.merge", () => ready(true).length && {pulls:ready(true)}, viewOutput),
    commandButton("Auto-merge selected", "git.auto-merge", () => ready(false).length && {pulls:ready(false)}, viewOutput));
  append(grid, intro("Git Manager", "Review local changes, branches and GitHub pull requests."),
    toolbar, viewOutput, repoSelection, pullSelection, pullActions);
  if (!picker.value) return grid;
  let repo;
  try { repo = await request("/api/refs/" + picker.value); }
  catch (error) {
    grid.append(panel("Repository actions", null, note(error.message)));
    return grid;
  }
  const files = append(element("div", "file-list"), ...repo.files.map(path => check(path,path)));
  const message = textarea("commit-message", "Explain the selected change");
  const output = feedback();
  const commitActions = append(element("div", "manager-actions"),
    commandButton("Review commit", "git.commit", () => repo.branch && checked(files).length && message.value.trim() &&
      {project:picker.value,branch:repo.branch,files:checked(files),message:message.value}, output));
  grid.append(panel("Commit selected files", repo.branch || "Detached HEAD",
    append(element("div", "panel-body stack"), repo.files.length ? files : note("No committable paths.", "muted"),
      labeled("Commit message", message), commitActions, output)));
  const pushBranch = input("push-branch", "Branch", "text", repo.branch || "");
  const target = input("push-target", "Same as source branch");
  const head = input("pr-head", "Remote review branch", "text", repo.branch || "");
  const base = input("pr-base", "Base branch", "text", "main");
  const title = input("pr-title", "Summarize the change");
  const body = textarea("pr-body", "Optional PR description");
  const actions = append(element("div","manager-actions"),
    commandButton("Review push", "git.push", () => pushBranch.value && ({project:picker.value,branch:pushBranch.value,
      ...(target.value ? {to:target.value} : {})}), viewOutput),
    commandButton("Review pull request", "git.pr", () => head.value && base.value && title.value &&
      ({project:picker.value,head:head.value,base:base.value,title:title.value,body:body.value}), viewOutput));
  if (data.projects.some(p => p.slug === picker.value && !p.active)) return grid;
  return append(grid, panel("Push and pull request", null,
    append(element("div", "panel-body"), append(element("div", "manager-form"),
      labeled("Source branch",pushBranch), labeled("Destination branch",target), labeled("PR head",head),
      labeled("PR base",base), labeled("PR title",title,true), labeled("Description",body,true)), actions)));
}

async function deployView(data, slug) {
  const picker = projectPicker(data, slug, "deploy", {beta:true});
  const output = feedback(), selection = element("div");
  const shown = data.rows.map(row => {
    const p = data.projects.find(item => item.slug === row.project);
    const selected = check(row.project, "", picker.value === row.project);
    selected.firstChild.setAttribute("aria-label","Select " + row.project);
    return [selected, link(p?.name || row.project, "#deploy/" + row.project), p?.active ? "Active" : "Beta",
      badge(row.status), row.deployment?.source?.kind ? words(row.deployment.source.kind) : "—",
      row.target?.split(/[\\/]/).pop() || "—", time(row.deployment?.deployed_at), row.rollback_available ? "Available" : "—",
      blockerText(row.blockers) || "—"];
  });
  for (const beta of data.projects.filter(p => !p.active && !data.rows.some(r => r.project === p.slug))) {
    shown.push(["—", beta.name, "Beta", badge(beta.deployment), "—", "—", "—", "—",
      beta.registered ? "Deployment unavailable" : "Local project registration required"]);
  }
  selection.append(searchable(managerTable("Installations", ["Select","Project","Lifecycle","Status","Last source","Target","Last deployment","Rollback","Blockers"],
    shown, "No installation records."), "Filter installations"));
  const overview = data.overview;
  const deployButtons = append(element("div", "manager-toolbar"), labeled("Project",picker));
  if (data.configured) append(deployButtons,
    commandButton("Update selected", "deploy.update", () => checked(selection).length && {projects:checked(selection)}, output),
    commandButton("Update all", "deploy.update", () => ({all:true}), output),
    data.reload_mode === "rcon" && commandButton("Review reload", "deploy.reload", () => ({}), output));
  const grid = append(element("div","manager-layout"),
    intro("Deploy Manager", data.world || "Configure a test-world profile to enable deployment."),
    deployButtons, output,
    panel("Test world", null, statusRows([["Server", overview.running === null ? "Unknown" : overview.running ? "Running" : "Stopped"],
      ["Managed", overview.managed], ["Unmanaged", overview.unmanaged],
      ["Reload", data.reload_mode === "rcon" ? "RCON configured" : "Manual reload from the Minecraft console"]]), overview.error?.message),
    selection);
  if (!picker.value || !data.configured) return grid;
  let refs = [];
  try { refs = (await request("/api/refs/" + picker.value)).refs; }
  catch (error) { if (!data.projects.some(p => p.slug === picker.value)) return grid; }
  const source = select("deploy-source", [["","Working tree"], ...refs.map(r => [r.commit, r.label + " · " + r.commit.slice(0,12)])]);
  const params = useRef => ({project:picker.value, ...(useRef && source.value ? {ref:source.value} : {})});
  const actions = element("div", "manager-actions");
  for (const [command,title] of Object.entries({install:"Install",adopt:"Adopt",update:"Update",rollback:"Rollback",recover:"Recover"})) {
    actions.append(commandButton("Review " + title.toLowerCase(), "deploy." + command,
      () => params(["install","update"].includes(command)), output));
  }
  return append(grid, panel("Selected target", "Preview shows exact source, target, and added, changed and removed file counts.",
    append(element("div","panel-body"), labeled("Deployment source",source), actions,
      element("p","muted","Rollback restores datapack files. In-game data needs a separate world backup."))));
}

async function releaseView(data, slug) {
  const picker = projectPicker(data, slug, "release");
  const project = data.projects.find(p => p.active && p.slug === picker.value);
  const grid = append(element("div","manager-layout"), intro("Release Manager", "Plan, verify and resume a release."),
    append(element("div","manager-toolbar"), labeled("Project",picker)));
  const notes = textarea("release-notes", "Describe the release");
  const output = feedback();
  let availableRefs = [];
  if (project) {
    const modEnabled = Boolean(project.mod_targets?.length);
    const version = input("release-version", "Example 1.2.0");
    const bump = check("bump","Bump patch version");
    bump.firstChild.addEventListener("change", () => { version.disabled = bump.firstChild.checked; });
    const mc = checks("Minecraft versions", data.minecraft, project.minecraft);
    const type = select("release-kind", [["datapack","Datapack"],["mod","Mod",!modEnabled],["all","Datapack and mod",!modEnabled]]);
    const target = element("fieldset", "wide");
    target.append(element("legend", "", "Publication platforms"));
    const platformNames = {github:"GitHub", modrinth:"Modrinth", curseforge:"CurseForge"};
    for (const platform of Object.keys(platformNames)) target.append(check(platform, platformNames[platform]));
    function updateTargets() {
      const allowed = new Set([...(type.value !== "mod" ? project.targets : []),
        ...(type.value !== "datapack" ? project.mod_targets : [])]);
      for (const item of target.querySelectorAll("input")) {
        item.disabled = !allowed.has(item.value);
        item.checked = !item.disabled;
      }
    }
    updateTargets();
    type.addEventListener("change", updateTargets);
    const loaders = checks("Mod loaders", project.loaders || []);
    loaders.hidden = type.value === "datapack";
    type.addEventListener("change", () => { loaders.hidden = type.value === "datapack"; });
    const form = append(element("div","manager-form"),
      labeled("Current version", element("strong","",project.version || "Unknown")), labeled("New version",version), bump,
      labeled("Artifact type",type), target, mc, loaders, labeled("Release notes",notes,true));
    const params = () => checked(target).length && ({project:project.slug,targets:checked(target),type:type.value,
      ...(version.value && !bump.firstChild.checked ? {version:version.value} : {}),
      ...(bump.firstChild.checked ? {bump:true} : {}), ...(checked(mc).length ? {minecraft:checked(mc)} : {}),
      ...(notes.value.trim() ? {notes:notes.value} : {}),
      ...(type.value !== "datapack" && checked(loaders).length ? {loaders:checked(loaders)} : {})});
    const choices = await request("/api/refs/" + project.slug).catch(() => ({refs:[]}));
    availableRefs = choices.refs;
    const ref = select("release-ref", [["","Select a commit"], ...availableRefs.map(r => [r.commit, r.label + " · " + r.commit.slice(0,12)])]);
    const build = () => ref.value && checked(target).length && ({project:project.slug,ref:ref.value,targets:checked(target),type:type.value,
      ...(type.value !== "datapack" && checked(loaders).length ? {loaders:checked(loaders)} : {})});
    const actions = append(element("div","manager-actions"),
      commandButton("Preview plan", "release.plan", params, output),
      commandButton("Review metadata preparation", "release.prepare", () => {
        const p=params();return p && p.notes && (p.version || p.bump) && p;
      }, output));
    const prepare = panel("Release configuration", modEnabled ? null : "Mod distribution requires an approved mod identity and platform mapping.",
      append(element("div","panel-body"),form,actions));
    const buildStep = panel("Commit and build", "Use Git Manager to commit prepared metadata and review the push.",
      append(element("div","panel-body"),link("Open Git Manager", "#git/"+project.slug),
        append(element("div","manager-actions"), labeled("Source commit",ref),
          commandButton("Review build from commit", "release.build", build, output))));
    grid.append(append(element("div","grid"),prepare,buildStep));
  }
  const recent = data.releases.filter(r => !project || r.project === project.slug);
  const runId = select("release-run", [["","Select a run"], ...recent.map(r => [r.id,
    (r.project || "Unknown") + " · " + (r.version || "—") + " · " + r.id.slice(-8)])]);
  const resumeRef = select("resume-ref", [["","Use the pinned commit"]]);
  if (project) {
    for (const ref of availableRefs) {
      const option=element("option","",ref.label + " · " + ref.commit.slice(0,12));
      option.value=ref.commit;resumeRef.append(option);
    }
  }
  const record = element("div","stack");
  runId.addEventListener("change", () => {
    const r = recent.find(row => row.id === runId.value);
    if (!r) { record.replaceChildren();return; }
    const stages = Object.entries(r.stages || {}).map(([name,state]) => [words(name),badge(state)]);
    const artifactRows = (r.artifacts || []).map(v => [
      v.name, words(v.type), element("span","mono",v.sha256 || "—"), badge(v.verification_status),
      v.type === "mod" ? badge(v.runtime_status) : "—"]);
    const receipts = new Map((r.publications || []).map(v => [v.platform + ":" + v.artifact,v]));
    for (const key of Object.keys(r.targets || {})) {
      const separator = key.indexOf(":");
      if (separator > 0 && !receipts.has(key)) {
        receipts.set(key, {platform:key.slice(0,separator),artifact:key.slice(separator+1),status:"pending"});
      }
    }
    const publications = [...receipts.values()].map(v => [
      v.artifact || "?", words(v.platform), badge(v.status), blockerText(v.blockers) || "?"]);
    record.replaceChildren(statusRows([["Commit",r.commit],["Product tag",r.tag],["Next action",words(r.next_action)],...stages]),
      managerTable("Artifacts", ["Artifact","Type","SHA-256","Static verification","Runtime acceptance"],
        artifactRows,"No artifacts yet."),
      managerTable("Publication status", ["Artifact","Platform","Status","Blockers"],publications,
        "No attempts recorded. Use preflight to inspect the required targets."),
      ...(r.blockers?.length ? [note(blockerText(r.blockers), "errors")] : []));
  });
  const runParams = () => runId.value && ({run_id:runId.value});
  const discord = check("announce","Request Discord after all targets are verified");
  const tools = append(element("div","manager-actions"),
    commandButton("Read status", "release.status", runParams, output),
    commandButton("Resume local build", "release.resume", () => runParams() &&
      ({...runParams(),...(resumeRef.value ? {ref:resumeRef.value} : {})}), output),
    commandButton("Verify artifacts", "release.verify", runParams, output),
    commandButton("Review local tag", "release.tag", runParams, output),
    commandButton("Review tag push", "release.push-tag", runParams, output),
    commandButton("Run preflight", "release.preflight", runParams, output),
    commandButton("Review publication / resume", "release.publish", () => runParams() &&
      ({...runParams(),...(discord.firstChild.checked ? {announce:true} : {})}), output,"primary"),
    commandButton("Review cleanup", "release.clean", runParams, output),
    button("Reload local records", () => render()));
  grid.append(panel("Release runs", "Confirmed uploads are reconciled by Release Manager. Runtime acceptance must match each JAR hash.",
    append(element("div","panel-body"), append(element("div","manager-form"),
      labeled("Run",runId),labeled("Commit for an unpinned run",resumeRef),discord),
      tools, output, record)));
  const runtimeArtifact = select("runtime-artifact", [["","Select a JAR"]]);
  const runtimePair = select("runtime-pair", [["","Select loader and Minecraft"]]);
  const historical = select("runtime-historical", [["","Fresh instance"],["1.0.0","Upgrade from 1.0.0"],["1.0.1","Upgrade from 1.0.1"]]);
  const eula = check("accept-eula","I accept the Minecraft EULA for this isolated test");
  const runtimeOut = feedback();
  const selectedRecord = () => recent.find(r => r.id === runId.value);
  function pairs() {
    const artifact = selectedRecord()?.artifacts?.find(a => a.name === runtimeArtifact.value);
    runtimePair.replaceChildren(...[["","Select loader and Minecraft"],
      ...Object.entries(artifact?.loader_minecraft || {}).flatMap(([loader,versions]) => versions.map(mc => [
        loader + ":" + mc, words(loader) + " ? " + mc
      ]))].map(([value,label]) => {const option=element("option","",label);option.value=value;return option;}));
  }
  runtimeArtifact.addEventListener("change", pairs);
  runId.addEventListener("change", () => {
    const current = selectedRecord();
    runtimeArtifact.replaceChildren(...[["","Select a JAR"],...(current?.artifacts || [])
      .filter(a => a.type === "mod").map(a => [a.name,a.name])]
      .map(([value,label]) => {const option=element("option","",label);option.value=value;return option;}));
    historical.hidden = current?.project !== "expanded-villager-trades";
    historical.value = "";
    eula.firstChild.checked = false;
    pairs();
  });
  const runtimeParams = () => {
    if (!runId.value || !runtimeArtifact.value || !runtimePair.value) return null;
    const [loader,minecraft] = runtimePair.value.split(":");
    return {run_id:runId.value,artifact:runtimeArtifact.value,loader,minecraft,
            ...(historical.value ? {historical:historical.value} : {})};
  };
  grid.append(panel("Isolated runtime acceptance", "Use the selected release run. Logs and evidence are returned with the tested SHA-256.",
    append(element("div","panel-body"), append(element("div","manager-form"),
       labeled("Artifact",runtimeArtifact),labeled("Loader and Minecraft",runtimePair),labeled("Historical test",historical),
       append(element("div","wide"),eula,link("Read the Minecraft EULA", "https://www.minecraft.net/eula"))),
       append(element("div","manager-actions"),
        commandButton("Check test environment", "release.runtime-plan",runtimeParams,runtimeOut),
        commandButton("Review runtime test", "release.runtime", () => {
          const params=runtimeParams();return params && eula.firstChild.checked && {...params,accept_eula:true};
        },runtimeOut)),runtimeOut)));
  return grid;
}

function generatorView(data, slug) {
  const picker = projectPicker(data,slug,"new",{beta:true});
  const output=feedback();
  const name=input("new-name","New Datapack");
  const slugInput=input("new-slug","Derived from name");
  const namespace=input("new-namespace","Derived from slug");
  const description=input("new-description","Optional short description");
  const version=input("new-version","0.1.0");
  const license=select("new-license",["MIT","0BSD"]);
  const status=select("new-status",["development","beta"]);
  const tags=input("new-tags","utility, storage");
  const mc=checks("Minecraft versions",data.minecraft);
  const mod=check("mod","Request mod distribution");
  const params=() => {
    const out={minecraft:checked(mc),license:license.value,status:status.value,mod:mod.firstChild.checked};
    for (const [key,field] of Object.entries({name,slug:slugInput,namespace,description,version})) {
      if (field.value) out[key]=field.value;
    }
    if (tags.value.trim()) out.tags=tags.value.split(",").map(t=>t.trim()).filter(Boolean);
    return out.minecraft.length && out;
  };
  const form=append(element("div","manager-form"),labeled("Project name",name),labeled("Slug",slugInput),
    labeled("Namespace",namespace),labeled("Description",description),labeled("Initial version",version),
    labeled("License",license),labeled("Development status",status),labeled("Tags",tags),mc,mod);
  const suggestions=element("span","muted");
  const controls=append(element("div","manager-actions"),
    commandButton("Suggest identity", "project.suggest", params, output, job => {
      if (job.state === "completed") {
        const r=job.output.result;
        suggestions.textContent="Suggested slug " + r.project + " · namespace " + r.namespace;
      }
    }),
    commandButton("Preview project files", "project.create",params,output,null,"primary"));
  const project=data.projects.find(p=>p.slug===picker.value);
  const lifecycle=append(element("div","panel-body"), labeled("Existing project",picker));
  if (project) {
    const selected=() => ({project:project.slug});
    const buttons=append(element("div","manager-actions"),commandButton("Validate", "project.validate",selected,output));
    if (!project.active) {
      if (!project.registered) buttons.append(commandButton("Review registration", "project.register",selected,output));
      else append(buttons,
        commandButton("Review beta installation", "deploy.install",selected,output),
        commandButton("Review activation", "project.activate",selected,output),
        managerLink("Commit initial files", "#git/"+project.slug));
    } else append(buttons,
      commandButton("Review GitHub repository creation", "project.remote",selected,output),
      commandButton("Review initial push", "git.push", () => ({project:project.slug,branch:"main",bootstrap:true}),output),
      commandButton("Review repository protection", "project.protect",selected,output));
    lifecycle.append(statusRows([["Lifecycle",badge(project.status)],["Mod distribution",words(project.mod)],
      ["Platforms",platforms(project)]]),buttons);
  }
  return append(element("div","manager-layout"),intro("Project Generator", "Create and register a local datapack project."),
    append(element("div","grid"),panel("New project",null,
      append(element("div","panel-body"),form,controls,suggestions)),
      panel("Project lifecycle",null,lifecycle)), output);
}

async function activityView() {
  const local = await request("/api/dashboard");
  const body = element("div","stack");
  async function refresh() {
    if (!location.hash.startsWith("#activity") || !body.isConnected) return;
    try {
      const data=await request("/api/activity");
      const jobs=data.jobs.map(job=>{
        const out=feedback();updateOutput(out,job);
        return append(element("div","line-item"),append(element("div","event-main"),
          element("strong","",words(job.operation)),element("span","",time(job.at)),out));
      });
      body.replaceChildren(panel("Studio jobs",null, jobs.length ? append(element("div","panel-body line-items"),...jobs) :
        note("No jobs in this session.")),panel("Persistent Manager evidence",null,activityRows(local.activity)));
    } catch (error) { body.replaceChildren(note(error.message)); }
    setTimeout(refresh,2200);
  }
  setTimeout(refresh,50);
  return append(element("div","manager-layout"),intro("Activity","Inspect operations and recorded Manager state."),
    body);
}

async function settingsView() {
  const data=await request("/api/settings"),out=feedback();
  const items=Object.entries(data.services).map(([service,value])=>[
    ({github:"GitHub",modrinth:"Modrinth",curseforge:"CurseForge",discord:"Discord"})[service],
    badge(data.checks[service]?.status || value),time(data.checks[service]?.at),
    commandButton("Check connection","settings.check",()=>({service}),out,job=>{
      if (job.state==="completed") render();
    })]);
  return append(element("div","manager-layout"),intro("Settings","Local workspace and service connections."),
    panel("Workspace",null,statusRows([["Workspace",data.workspace],["Minecraft world",data.world || "Unconfigured"],
      ["Minecraft server",data.server?.running === null ? "Unknown" : data.server?.running ? "Running" : "Stopped"],
      ["Color theme",button("Toggle theme",changeTheme)]])),
    managerTable("Connections",["Service","Status","Checked",""],items,"No service configuration was available."),out);
}

async function managerView(view, slug) {
  if (view === "activity") return activityView();
  if (view === "settings") return settingsView();
  const data = await request("/api/managers/" + view);
  return {git:gitView,deploy:deployView,release:releaseView,new:generatorView}[view](data,slug);
}
