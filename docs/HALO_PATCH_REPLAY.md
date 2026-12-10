# Offline patch replay

HALO can preview and apply one operator-supplied Git text diff in a new scratch working tree. There is no model call, network request, shell tool, or test runner in this command. An agent may propose a patch; it cannot provide the operator's approval.

Use Python 3.10+ and Git on a supported POSIX host. Select a specific **trusted** local Git repository with its own object store and a committed `HEAD`:

```sh
python -m halo_replay --project-root /absolute/path/to/project --patch /absolute/path/to/proposal.diff preview
```

Review the exact diff, committed base, and per-file SHA-256 preimages. The preview uses committed blobs, not any edits in the working tree. If you intend to approve that exact change, copy the displayed approval value:

```sh
python -m halo_replay --project-root /absolute/path/to/project --patch /absolute/path/to/proposal.diff apply --approve <approval-sha256>
```

Approval is tied to the source project identity, committed base, exact patch bytes, and affected preimages. A changed input requires another preview. The command prints a new scratch path with the staged diff to inspect. The scratch working tree contains only the affected files plus a synthetic Git baseline commit. It is not a full clone. HALO does not apply back to the original directory, and it does not run tests. Remove the scratch directory when finished.

The first version supports only existing, tracked, non-executable UTF-8 text files: at most 16 paths, a 64 KiB diff, and 128 KiB per file. No adds, deletes, moves, permission changes, symlink targets, binaries, or sensitive-looking paths. This filename filter is not a secret scanner; do not supply patches containing secrets. Source objects are read without using its Git configuration, and the scratch repository uses no hooks, configuration includes, or filters from the source. If setting `TMPDIR`, choose an absolute path outside the original checkout.

This is a HALO permission boundary, not a coding-agent engine. Integrating a model harness and approved, sandboxed named project tests are separate next steps. An approval value is a review checksum for the local operator, not an authorization credential to expose to an agent or remote service.
