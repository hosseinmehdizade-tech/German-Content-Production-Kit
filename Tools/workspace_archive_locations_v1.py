#!/usr/bin/env python3
"""Read-only, fail-closed resolution of exact historical Git Workspace archives.

Logical IDs/catalog/policy pins remain immutable. Only an explicit, same-family
archive entry with a proven ancestor tree and an exact Git index match can
replace a physical legacy directory. This is path/byte evidence, not provider,
user acceptance, deletion or content quality certification.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess

MANIFEST = "Optimization-Program/Control-Center/Legacy-Dependencies/LEGACY-ARCHIVE-LOCATIONS-v1.json"
ROUTING = "Optimization-Program/Control-Center/CANONICAL-FAMILY-WORKSPACE-ROUTING-v1.json"
SCHEMA = "gcpk-legacy-archive-locations@1.0.0"
HEX40 = re.compile(r"^[0-9a-f]{40}$")


def git(root, *args):
    try:
        return subprocess.run(["git", *args], cwd=root, check=True,
                              capture_output=True).stdout
    except subprocess.CalledProcessError as exc:
        raise ValueError("Archive Git evidence unavailable: " + " ".join(args[:3])) from exc


def index_entries(root, prefix):
    rows = {}
    for entry in git(root, "ls-files", "--stage", "-z", "--", prefix + "/").split(b"\0"):
        if not entry:
            continue
        meta, name = entry.split(b"\t", 1)
        mode, sha, stage = meta.decode("ascii").split()
        path = name.decode("utf8")
        if stage != "0" or mode not in ("100644", "100755") or not path.startswith(prefix + "/"):
            raise ValueError("Unsafe or unmerged archive index entry")
        suffix = path[len(prefix) + 1:]
        if suffix in rows:
            raise ValueError("Duplicate archive entry")
        rows[suffix] = (mode, sha)
    return rows


def source_entries(root, commit, prefix):
    rows = {}
    for entry in git(root, "ls-tree", "-r", "-z", commit, "--", prefix + "/").split(b"\0"):
        if not entry:
            continue
        meta, name = entry.split(b"\t", 1)
        mode, typ, sha = meta.decode("ascii").split()
        path = name.decode("utf8")
        if typ != "blob" or mode not in ("100644", "100755") or not path.startswith(prefix + "/"):
            raise ValueError("Unsafe historical source tree")
        suffix = path[len(prefix) + 1:]
        if suffix in rows:
            raise ValueError("Duplicate historical source entry")
        rows[suffix] = (mode, sha)
    return rows


def resolve(root, routing=None):
    root = Path(root).resolve()
    mp = root / MANIFEST
    # Keep pre-existing behavior for checkouts/test fixtures without the registry.
    if not mp.exists() and not mp.is_symlink():
        return {}
    if not mp.is_file() or mp.is_symlink() or not mp.resolve().is_relative_to(root):
        raise ValueError("Unsafe archive registry")
    raw = git(root, "show", ":" + MANIFEST)
    data = json.loads(raw)
    if data.get("schema") != SCHEMA or data.get("automatic_move_or_delete") is not False:
        raise ValueError("Invalid archive registry contract")
    entries = data.get("entries")
    if not isinstance(entries, list) or not entries:
        raise ValueError("Missing explicit archive entries")
    if routing is None:
        routing = json.loads(git(root, "show", ":" + ROUTING))
    roles = {x["git_dir"]: x for x in routing["workspaces"]}
    families = {x["family_id"]: x for x in routing["families"]}
    result = {}
    for row in entries:
        old, dest = row.get("legacy_git_dir"), row.get("archive_git_dir")
        role = roles.get(old, {})
        fid = role.get("family_id")
        canonical = families.get(fid, {}).get("canonical_git_workspace")
        if (role.get("role") != "COMPATIBILITY_LEGACY" or not canonical
                or roles.get(canonical, {}).get("role") != "CANONICAL"
                or roles[canonical].get("family_id") != fid
                or role.get("future_accepted_current_pointer_location") != canonical
                or row.get("workspace_id") != role.get("workspace_id")
                or row.get("family_id") != fid
                or row.get("approval_scope") != "EXACT_ARCHIVE_RELOCATION_PILOT_REVIEW"
                or not isinstance(old, str) or old.count("/") != 1
                or not old.startswith("Workspaces/")
                or dest != canonical + "/Archive/" + old.rsplit("/", 1)[-1]):
            raise ValueError("Archive not bound to exact same-family legacy identity")
        if old in result or dest in result.values():
            raise ValueError("Duplicate archive identity or target")
        for path in (old, dest):
            if "\\" in path or any(p in ("", ".", "..") for p in path.split("/")):
                raise ValueError("Unsafe archive path")
            cur = root
            for part in path.split("/"):
                cur = cur / part
                if cur.is_symlink():
                    raise ValueError("Symlink in archive path")
            if not cur.resolve().is_relative_to(root):
                raise ValueError("Archive path escapes root")
        commit, tree = row.get("source_commit"), row.get("source_tree_sha")
        if not all(isinstance(s, str) and HEX40.fullmatch(s) for s in (commit, tree)):
            raise ValueError("Missing exact historical Git hashes")
        if git(root, "rev-parse", commit + "^{commit}").decode().strip() != commit:
            raise ValueError("Historical source must be an exact commit")
        git(root, "merge-base", "--is-ancestor", commit, "HEAD")
        if git(root, "rev-parse", commit + ":" + old).decode().strip() != tree:
            raise ValueError("Historical source tree drift")
        source = source_entries(root, commit, old)
        archived = index_entries(root, dest)
        if not source or source != archived or row.get("file_count") != len(source):
            raise ValueError("Archive is incomplete, modified or contains extra files")
        if (root / old).exists() or index_entries(root, old) or not (root / dest).is_dir():
            raise ValueError("Old physical path still exists or archive not checked out")
        result[old] = dest
    return result


def logical_index(index, locations):
    """Expose historical logical paths in read-only metadata views only."""
    projected = {}
    for path, sha in index.items():
        key = path
        for old, dest in locations.items():
            if path.startswith(dest + "/"):
                key = old + path[len(dest):]
                break
        if key in projected:
            raise ValueError("Duplicate logical archive index path")
        projected[key] = sha
    return projected
