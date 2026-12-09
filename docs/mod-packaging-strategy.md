# Mod packaging and publishing strategy

This document records the current direction for publishing datapacks as mods. Build tooling and hybrid mod architecture will be defined as the work develops.

## Separate platform releases

- Keep existing Modrinth mod IDs and releases unchanged. Modrinth-generated packages use `mr_` IDs.
- Publish separate CurseForge mod artifacts using `cf_` IDs. Derive these from Modrinth-generated JARs when that packaging is suitable, and keep the original JARs intact.
- Platform-specific metadata, project links and update information should point to the artifact's own platform. Remove a Modrinth update URL from a CurseForge artifact unless a suitable CurseForge-oriented replacement is available.
- A mod ID must agree across all loader metadata and any compiled wrapper classes that reference it. Renaming metadata alone is insufficient when a class embeds the original ID. Preserve necessary loader and wrapper functionality when changing platform-specific references.
- Mod and datapack projects have separate CurseForge project IDs. Keep both mappings distinct; do not overwrite the existing datapack IDs in `projects.json`.
- The two platform artifacts represent alternatives, not packages to install together. Explain this on their project pages, including that the datapack and mod variants should not both be installed for the same world.

## Packaging approaches

Some projects only need the existing datapack bundled as a mod. Continue using Modrinth's packaging for those, then derive the CurseForge version. Packaging does not turn datapack commands into Java functionality.

For future hybrid projects requiring functionality such as custom GUIs or raycasting, maintain our own mod implementation and produce separate `mr_` and `cf_` artifacts. Loader support, build layout, migration and release automation are not yet standardized.

## Initial CurseForge mod projects

These mappings come from the provided Authors dashboard links; project names have not yet been independently verified through CurseForge.

| Project | Mod project ID | Authors dashboard |
| --- | --- | --- |
| Quick Silk & Fortune | 1862401 | [Files](https://authors.curseforge.com/#/projects/1862401/files) |
| Better Cauldrons | 1862390 | [Files](https://authors.curseforge.com/#/projects/1862390/files) |
| Expanded Villager Trades | 1862394 | [Files](https://authors.curseforge.com/#/projects/1862394/files) |
| Better Hanging Signs | 1862392 | [Files](https://authors.curseforge.com/#/projects/1862392/files) |

The Better Cauldrons JAR currently contains nine `data/minecraft/recipe/stack_*.json` files absent from the local Better Cauldron datapack. Investigate and resolve these with the related datapack version before preparing its release. The other three pilot JARs' `data/` files matched their local datapacks byte for byte when inspected.

The pilot CurseForge artifacts are generated with `python upload/build_curseforge_mods.py` from the original files in `.jar_versions`, and written to `.jar_versions/curseforge`. The builder uses the public project URLs supplied by the author, replaces the platform-specific IDs in loader metadata and wrapper classes, updates reload-message links, removes Modrinth update URLs, and excludes those nine unrelated Cauldrons recipes. It does not change the source datapacks or original JARs. Confirm the public URLs and project mappings when CurseForge makes the new projects accessible.

Before publication, verify the artifact's contents, loader metadata, dependencies, Minecraft version and platform project mapping. Establish the exact automation and verification process during implementation.
