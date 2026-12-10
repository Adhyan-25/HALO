# Local Projects: read-only preview

Start the local Workbench on a supported POSIX machine and approve a specific folder manually:

```sh
python app.py --project-root /absolute/path/to/repo
```

Repeat `--project-root` for each folder (up to eight). HALO accepts roots only when the local process starts. Stop and restart without that root to remove access. Approve only directories you trust, stored on a local disk. Use a specific repository folder, not an entire personal directory or drive. Hosted HALO and the packaged Windows app do not expose project contents; a Windows folder picker and safe Windows file handling are not implemented.

The local API uses same-origin GETs and the explicit `X-HALO-Project: read-only` request header. Routes:

- `/api/projects`: approved IDs and display names, plus local branch and commit ID when available.
- `/api/projects/files?project=p1`: bounded relative paths and sizes (up to 200 files and eight folder levels). Some listed files with text-like filenames may still be unreadable if not UTF-8 text.
- `/api/projects/read?project=p1&path=src%2Fexample.py`: read one approved relative UTF-8 text file by explicit request, up to 128 KiB.

Use **Filter filenames** after opening a folder. It filters the already-listed relative paths in the browser; it does not search file contents or make another request. To read a file, explicitly select its preview.

HALO skips hidden files, common generated folders, sensitive-looking names, links, and items on another filesystem beneath the root. This is a filename filter, not secret scanning. Files with ordinary names can still contain private information. The endpoint doesn't execute commands or send files to any model. Git data is limited to branch and commit IDs from ordinary local `.git` metadata; no worktree indirection, remotes, hooks, repository writes, or version-control commands. No absolute paths are included in responses.
