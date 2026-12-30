# Interactive case experiences

A case can offer one browser experience in addition to its introduction and native project. The guided 3D labs use this contract. A case in any catalog can opt in.

## Case layout

Store the static site in a dedicated `experience/` directory. Every experience must include `index.html` and its dependencies. Each 3D Lab also includes a `lab.json` descriptor, a screenshot and three browser entries.

| Entry | Where it opens | Playback |
| --- | --- | --- |
| `video.html` | Website case gallery | Play the full captioned film and hold the credits. Seeking dismisses the watch prompt and keeps the current playback state. |
| `ipad.html` | Opening guide in the native `.science` package | Play the complete introduction and enter the scene with a tablet that reads the project. |
| `index.html` | Direct scene link | Enter the scene at the production credit cue, without the tablet. |

The film credits offer **Import & make it yours** to download the project and **Explore use cases** to open the gallery in a new tab. The standalone film never redirects to the scene.

Add an optional `experience` object to the case in the root manifest. For example, the Mendel case uses the repository path `3D Lab/Mendel Laboratory/experience`. Set `revision` to the full Git tree ID of that directory. To obtain it after staging the assets:

```sh
git add -- '3D Lab/Mendel Laboratory/experience'
staged_tree=$(git write-tree)
git rev-parse "$staged_tree:3D Lab/Mendel Laboratory/experience"
```

Refresh the revision after any change to the directory. CI compares the declared revision to the fixed checkout, including when only a scene file changed.

## Website entry

Use the public manifest to resolve 3D Lab links. The gallery uses `<case.name>/experience/<experience.revision>/video.html`. The native project uses `<case.name>/experience/<experience.revision>/ipad.html` at the same revision. For other experience types, keep the default `index.html` entry.

Generate the opening guide after staging the experience directory. Verify the package checksum and byte count after updating the guide. Publish the new directories before switching the gallery to a new entry filename.

The repository path locates the source. The URL uses the stable case name and the versioned prefix. The Action recursively prepares, uploads and verifies each dependency before committing the case's manifest checkpoint. Prior revisions remain available for previously loaded pages. An experience-only change does not select the native archive for extraction.

## Large page dependencies

To include a file hosted in an allowed upstream repository at a relative URL in the experience, declare it in `experience/.experience-sources.json`. Keys are paths relative to the entry directory. Each value contains a direct `release_url`, the actual `bytes` and the file's `sha256`. Use the same repository URL allowlist as the case resources. Local and remote paths must be distinct. The sources file is publication metadata and is omitted from the published site.

Both scene entries load `introduction.html` with edition-specific timing. The standalone `video.html` contains its own player and film assets. The preview file `introduction.mp4` remains part of the same revision. Separate video declarations follow the [case video contract](.github/VIDEOS.md).

The Pelican project exceeds GitHub's file size limit. Use the pinned package URL in the root manifest and verify its size and checksum against the published archive.

## Project dialog in a standalone lab

The scene sends `open-science:project` when its import button is clicked. An embedded scene delegates to its website host. A scene opened at its published URL uses the bundled Project dialog. On first use it reads the public case manifest relative to its entry URL and resolves the native package by case name. The dialog downloads and verifies the archive before caching it in the browser. Visitors can save the verified file to their device after a refresh or copy the case-specific instructions to import it with an agent.

The source entry is `scripts/standalone-lab/project-dialog.tsx` in `aipoch-web`. To refresh the standalone assets, run the following in that repository with its locked dependencies installed. Copy both output files next to each participating scene entry, refresh their size and SHA-256 in `lab.json`, then update the experience tree revisions as described above.

```sh
bun build scripts/standalone-lab/project-dialog.tsx --target=browser --format=iife --minify --production --outdir /tmp/lab-project-dialog
```
