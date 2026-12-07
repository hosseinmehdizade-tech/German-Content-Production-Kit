#!/usr/bin/env python3
"""Resolve a new lexical candidate to an existing *canonical* family owner.

Route is a security/scope check, NOT content Stage4 or a substitute for exact
SOURCE_CURRENT verification. Unknown and unattributed families fail closed.
"""
from __future__ import annotations
import hashlib,json,re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
ROUTE="Optimization-Program/Control-Center/CANONICAL-FAMILY-WORKSPACE-ROUTING-v1.json"
NON_LEXICAL={"bildkarten-piloten","grammatik-aktiv-a1-b1","grammatik-aktiv-a1-c1",
 "grammatik-aktiv-b2-c1","lesen","schreiben"}

def sha(raw:bytes)->str:return hashlib.sha256(raw).hexdigest()


# The historical selected portfolio and an evidence-bound owner parent are
# distinct. The latter enables the quality gate, never certifies a release.
OWNER_PARENT_SCOPE="OWNER_ACCEPTED_PARENT_ONLY__NO_FORMAL_STAGE4_5_6_7"
OWNER_RECEIPT_STATUS="OWNER_DELIVERY_AND_IMPORT_CONFIRMED__CENTRAL_RELEASE_PROMOTION_BLOCKED"

def _hex64(value):
    return isinstance(value,str) and re.fullmatch(r"[a-f0-9]{64}",value) is not None

def owner_json(raw):
    def unique(pairs):
        obj={}
        for key,value in pairs:
            if key in obj:raise ValueError("DUPLICATE_OWNER_JSON_KEY")
            obj[key]=value
        return obj
    if not isinstance(raw,bytes):raise ValueError("OWNER_PARENT_EVIDENCE_MISSING")
    obj=json.loads(raw,object_pairs_hook=unique)
    if not isinstance(obj,dict):raise ValueError("OWNER_PARENT_EVIDENCE_NOT_OBJECT")
    return obj

def load_owner_bytes(root, relative):
    if not isinstance(relative,str) or "\\" in relative or any(x in ("",".","..") for x in relative.split("/")):
        raise ValueError("UNSAFE_OWNER_PARENT_PATH")
    root=Path(root).resolve()
    p=root/relative
    if not p.resolve().is_relative_to(root) or p.is_symlink() or not p.is_file():
        raise ValueError("OWNER_PARENT_EVIDENCE_MISSING")
    return p.read_bytes()

def resolve_owner_accepted_parent(family, load):
    """Check a non-selected lexical family's explicit owner receipt against its
    own LATEST, CHECKPOINT and recorded provider observation. No auto-enrollment
    from a bare SHA, filename, observation or an unverified working snapshot.
    This checks recorded evidence, not private provider access in CI.
    """
    def need(ok,code):
        if not ok:raise ValueError("OWNER_PARENT_"+code)
    pin=family.get("owner_accepted_parent")
    owner=family.get("canonical_git_workspace")
    fid=family.get("family_id")
    need(isinstance(fid,str) and re.fullmatch(r"family:[a-z0-9-]+",fid) is not None and
         fid.removeprefix("family:") not in NON_LEXICAL and
         isinstance(owner,str) and re.fullmatch(r"Workspaces/[a-zA-Z0-9_-]+",owner) is not None,"WRONG_FAMILY")
    need(isinstance(pin,dict) and pin.get("scope")==OWNER_PARENT_SCOPE,"SCOPE_REQUIRED")
    need(family.get("active_content_sha256") is None and family.get("canonical_source_owner_document") is None and
         family.get("route_state")=="CANONICAL_ROUTED__STAGE_AND_RELEASE_AUTHORITY_UNATTESTED","CONFLICTING_FORMAL_SELECTION")
    key=pin.get("receipt_key")
    need(isinstance(key,str) and re.fullmatch(r"[a-z][a-z0-9_]*owner_acceptance|owner_acceptance",key) is not None,"RECEIPT_KEY")
    digest=pin.get("archive_sha256");tsv=pin.get("import_sha256")
    need(_hex64(digest) and _hex64(tsv),"HASH_FORMAT")
    latest_path=owner+"/LATEST.json";checkpoint_path=owner+"/CHECKPOINT.json"
    latest=owner_json(load(latest_path));checkpoint=owner_json(load(checkpoint_path))
    a=latest.get(key)
    need(isinstance(a,dict) and checkpoint.get(key)==a,"OWNER_RECEIPT_MISMATCH")
    need(a.get("status")==OWNER_RECEIPT_STATUS and
         a.get("stage5")=="FORMAL_STAGE5_NOT_ATTESTED" and
         a.get("central_promotion")=="NOT_GRANTED" and
         a.get("central_formal_stage7")=="NOT_ATTESTED" and
         a.get("stage6")=="USER_REPORTED_IMPORT_SUCCESS__ASSISTANT_NATIVE_IMPORT_NOT_RUN" and
         a.get("library_readback")=="PASS_BYTE_EXACT_ZIP_AND_MASTER" and
         isinstance(a.get("user_acceptance"),str) and bool(a["user_acceptance"].strip()),"USER_OR_BYTE_EVIDENCE_MISSING")
    name=a.get("archive_name");lib=a.get("library_path");library_root=family.get("canonical_library_root")
    need(isinstance(name,str) and name.endswith(".zip") and "/" not in name and "\\" not in name and
         isinstance(library_root,str) and isinstance(lib,str) and lib==library_root+"/Current/"+name and
         isinstance(a.get("library_file_id"),str) and a["library_file_id"].startswith("libfile_") and
         a["library_file_id"]==pin.get("library_file_id") and
         type(a.get("archive_bytes")) is int and a["archive_bytes"]>0 and
         type(a.get("master_bytes")) is int and a["master_bytes"]>0 and
         type(a.get("cards")) is int and a["cards"]>0 and a.get("completed")==a["cards"] and a.get("remaining")==0,"ARTIFACT_METADATA")
    need(a.get("archive_sha256")==digest and a.get("master_sha256")==tsv and
         latest.get("latest_archive_sha256")==digest and latest.get("latest_archive")==name and
         latest.get("current_master_sha256")==tsv and latest.get("current_master_library_id")==a["library_file_id"],"CURRENT_IDENTITY_MISMATCH")
    observed=owner_json(load("Optimization-Program/Control-Center/COP-CURRENTNESS-OBSERVATIONS-v1.json"))
    matches=[x for x in observed.get("items",[]) if x.get("family_id")==fid]
    need(len(matches)==1,"OBSERVATION_MISSING_OR_DUPLICATED")
    obs=matches[0]
    need(observed.get("data_edit_authorized") is False and obs.get("kind")=="working" and
         obs.get("provider")=="library" and obs.get("accepted_successor_decision") is False and
         obs.get("sha256")==digest and obs.get("name")==name and obs.get("locator")==lib and
         obs.get("evidence_path")==latest_path and obs.get("evidence_json_pointer")=="/"+key+"/archive_sha256" and
         str(obs.get("evidence_scope","")).startswith("SOURCE_OWNER_USER_ACCEPTED_CONTENT_ARCHIVE__EXACT_LIBRARY_READBACK_REHASHED") and
         "FORMAL_CENTRAL_RELEASE_NOT_ATTESTED" in obs.get("evidence_scope",""),"PROVIDER_EVIDENCE_MISMATCH")
    return digest


def verify_family(family_id:str,review_path:Path,root:Path=ROOT)->dict:
    if not isinstance(family_id,str) or not re.fullmatch(r"family:[a-z0-9-]+",family_id):
        raise ValueError("INVALID_FAMILY_ID")
    reg_path=root/ROUTE
    if not reg_path.is_file() or reg_path.is_symlink():raise ValueError("MISSING_CANONICAL_FAMILY_ROUTER")
    reg=json.loads(reg_path.read_text(encoding="utf-8"))
    if reg.get("schema")!="gcpk-canonical-family-workspace-routing@1.0.0":
        raise ValueError("UNEXPECTED_FAMILY_ROUTER_VERSION")
    matches=[f for f in reg["families"] if f.get("family_id")==family_id]
    if len(matches)!=1:raise ValueError("UNKNOWN_OR_DUPLICATED_FAMILY")
    family=matches[0]
    if family_id.removeprefix("family:") in NON_LEXICAL:
        raise ValueError("NOT_STANDARD_LEXICAL_FAMILY")
    owner=family.get("canonical_git_workspace")
    if not isinstance(owner,str) or not owner.startswith("Workspaces/"):
        raise ValueError("LEXICAL_FAMILY_HAS_NO_ATTESTED_GIT_OWNER")
    supplemental="owner_accepted_parent" in family
    parent=(resolve_owner_accepted_parent(family,lambda p:load_owner_bytes(root,p))
            if supplemental else family.get("active_content_sha256"))
    if not _hex64(parent):
        raise ValueError("LEXICAL_FAMILY_CURATED_CURRENT_UNATTESTED")
    if not review_path.is_file() or review_path.is_symlink():
        raise ValueError("CROSS_TILE_REVIEW_MISSING_FOR_FAMILY")
    evidence=json.loads(review_path.read_text(encoding="utf-8"))
    if evidence.get("workstream") not in (owner,owner.removeprefix("Workspaces/")):
        raise ValueError("CROSS_TILE_WRONG_CANONICAL_OWNER")
    if evidence.get("curated_current_parent_sha256")!=parent:
        raise ValueError("CROSS_TILE_PARENT_IS_NOT_ATTESTED_CURRENT")
    if not supplemental and not family.get("route_state","").startswith("CANONICAL_ROUTED__USER_ACCEPTED_CURATED_OWNER_PIN"):
        raise ValueError("FAMILY_ROUTE_NOT_USER_ACCEPTED_CURATED_OWNER")
    return {"family_id":family_id,"canonical_git_workspace":owner,
        "parent_sha256":parent,"route_file_sha256":sha(reg_path.read_bytes()),
        "verified_scope":(OWNER_PARENT_SCOPE if supplemental else "FAMILY_OWNER_PIN_ONLY_NOT_STAGE4_OR_STAGE6")}

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("family_id");p.add_argument("cross_tile_review",type=Path)
    a=p.parse_args()
    try:print(json.dumps(verify_family(a.family_id,a.cross_tile_review),ensure_ascii=False))
    except (ValueError,OSError,TypeError) as e:
        p.exit(2,"FAMILY_RELEASE_ROUTE_BLOCKED:"+str(e)+"\n")
