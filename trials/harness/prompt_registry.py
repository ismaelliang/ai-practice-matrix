"""Prompt registry: hash-pinned prompts and method-card addendum generation.

The baseline and sham addenda are ordinary files under
`trials/harness/prompts/`. The method addendum is generated deterministically
from a method card (`data/method_cards/<id>.yaml`) so the trial tests the
card's actionable entries. Both the card bytes and the generated addendum are
pinned by SHA-256 in `trials/harness/prompt_registry.json`. If the card changes
without refreshing the registry, loading the method prompt is rejected.

CLI:
    python3 trials/harness/prompt_registry.py check
    python3 trials/harness/prompt_registry.py refresh
    python3 trials/harness/prompt_registry.py show-addendum
"""

import argparse
import hashlib
import json
import os
import sys
from typing import Dict, List, Optional, Tuple

import yaml

HARNESS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HARNESS_DIR))
DEFAULT_REGISTRY_PATH = os.path.join(HARNESS_DIR, "prompt_registry.json")

BASE_TEMPLATE_REL = "trials/harness/prompts/base_task.txt"
SHAM_ADDENDUM_REL = "trials/harness/prompts/sham_addendum.txt"
METHOD_CARD_REL = "data/method_cards/verify-inside-loop.yaml"
METHOD_ID = "verify-inside-loop"
ADDENDUM_GENERATOR = "method-card-addendum-v1"
PROMPT_REGISTRY_SCHEMA_VERSION = 1

_KIND_ORDER = (
    ("step", "Steps"),
    ("prompt", "Prompts"),
    ("template", "Templates"),
    ("check", "Checks"),
    ("failure_signal", "Failure signals"),
    ("applies_when", "Applies when"),
    ("limit", "Limits"),
)
_KNOWN_KINDS = {kind for kind, _ in _KIND_ORDER}


class PromptRegistryError(Exception):
    """Raised when prompt hashes or the method card do not match the registry."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_card(card_path: str) -> Dict[str, object]:
    if not os.path.isfile(card_path):
        raise PromptRegistryError("method card not found: %s" % card_path)
    try:
        with open(card_path, "r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle)
    except (OSError, yaml.YAMLError) as exc:
        raise PromptRegistryError("failed to parse method card %s: %s" % (card_path, exc))
    if not isinstance(data, dict):
        raise PromptRegistryError("method card top level must be a mapping: %s" % card_path)
    method_id = data.get("method_id")
    if not isinstance(method_id, str) or not method_id.strip():
        raise PromptRegistryError("method card has no method_id: %s" % card_path)
    entries = data.get("entries")
    if not isinstance(entries, list) or not entries:
        raise PromptRegistryError("method card has no entries: %s" % card_path)
    seen_ids = set()
    for index, entry in enumerate(entries, 1):
        if not isinstance(entry, dict):
            raise PromptRegistryError("method card entry %d is not a mapping" % index)
        for field in ("id", "claim_id", "kind", "text"):
            value = entry.get(field)
            if not isinstance(value, str) or not value.strip():
                raise PromptRegistryError(
                    "method card entry %d field %s is empty or missing" % (index, field)
                )
        if entry["kind"] not in _KNOWN_KINDS:
            raise PromptRegistryError(
                "method card entry %s has unknown kind %r" % (entry["id"], entry["kind"])
            )
        if entry["id"] in seen_ids:
            raise PromptRegistryError("method card has duplicate entry id %r" % entry["id"])
        seen_ids.add(entry["id"])
    return data


def render_method_addendum(card_path: str) -> Tuple[str, Dict[str, object]]:
    """Generate the method addendum text from a method card.

    Returns (addendum_text, card_metadata). The output depends only on the card
    bytes (through the header hash) and the card entries in file order.
    """
    card = _load_card(card_path)
    card_sha = sha256_file(card_path)
    method_id = card["method_id"].strip()
    lines = [
        "Additional instructions — apply the %s method "
        "(method card %s, card sha256: %s):" % (method_id, method_id, card_sha),
    ]
    entries = card["entries"]
    for kind, heading in _KIND_ORDER:
        selected = [entry for entry in entries if entry["kind"] == kind]
        if not selected:
            continue
        lines.append("")
        lines.append("%s:" % heading)
        for number, entry in enumerate(selected, 1):
            text = " ".join(entry["text"].strip().split())
            lines.append(
                "%d. [%s] %s (claim: %s)" % (number, entry["id"].strip(), text, entry["claim_id"].strip())
            )
    addendum = "\n".join(lines).rstrip("\n") + "\n"
    metadata = {
        "method_id": method_id,
        "card_sha256": card_sha,
        "generator": ADDENDUM_GENERATOR,
        "entry_count": len(entries),
        "chars": len(addendum),
        "sha256": sha256_text(addendum),
    }
    return addendum, metadata


def compute_registry(repo_root: str = REPO_ROOT) -> Dict[str, object]:
    repo_root = os.path.abspath(repo_root)
    base_path = os.path.join(repo_root, BASE_TEMPLATE_REL)
    sham_path = os.path.join(repo_root, SHAM_ADDENDUM_REL)
    card_path = os.path.join(repo_root, METHOD_CARD_REL)
    for path in (base_path, sham_path, card_path):
        if not os.path.isfile(path):
            raise PromptRegistryError("registry input missing: %s" % path)
    addendum, metadata = render_method_addendum(card_path)
    return {
        "schema_version": PROMPT_REGISTRY_SCHEMA_VERSION,
        "base_template": {
            "path": BASE_TEMPLATE_REL,
            "sha256": sha256_file(base_path),
        },
        "arms": {
            "baseline": {"kind": "none"},
            "sham": {
                "kind": "sham_file",
                "path": SHAM_ADDENDUM_REL,
                "sha256": sha256_file(sham_path),
            },
            "method": {
                "kind": "method_card",
                "card_path": METHOD_CARD_REL,
                "card_sha256": metadata["card_sha256"],
                "method_id": metadata["method_id"],
                "generator": metadata["generator"],
                "addendum_sha256": sha256_text(addendum),
                "addendum_chars": len(addendum),
            },
        },
    }


def refresh_registry(repo_root: str = REPO_ROOT, registry_path: Optional[str] = None) -> Dict[str, object]:
    registry = compute_registry(repo_root)
    path = os.path.abspath(registry_path or os.path.join(repo_root, "trials/harness/prompt_registry.json"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(registry, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    return registry


def _load_registry_file(registry_path: str) -> Dict[str, object]:
    if not os.path.isfile(registry_path):
        raise PromptRegistryError(
            "prompt registry missing: %s (run prompt_registry.py refresh)" % registry_path
        )
    try:
        with open(registry_path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as exc:
        raise PromptRegistryError("failed to read prompt registry %s: %s" % (registry_path, exc))
    if not isinstance(data, dict) or data.get("schema_version") != PROMPT_REGISTRY_SCHEMA_VERSION:
        raise PromptRegistryError("prompt registry has unsupported schema_version")
    return data


def check_registry(
    repo_root: str = REPO_ROOT, registry_path: Optional[str] = None
) -> List[str]:
    """Return a list of mismatch descriptions; empty means the registry is pinned."""
    repo_root = os.path.abspath(repo_root)
    path = os.path.abspath(
        registry_path or os.path.join(repo_root, "trials/harness/prompt_registry.json")
    )
    errors: List[str] = []
    try:
        pinned = _load_registry_file(path)
    except PromptRegistryError as exc:
        return [str(exc)]
    try:
        current = compute_registry(repo_root)
    except PromptRegistryError as exc:
        return [str(exc)]

    def compare(label, pinned_value, current_value):
        if pinned_value != current_value:
            errors.append(
                "%s mismatch: registry has %r, current is %r; run "
                "`python3 trials/harness/prompt_registry.py refresh` after reviewing the change"
                % (label, pinned_value, current_value)
            )

    compare(
        "base_template.sha256",
        (pinned.get("base_template") or {}).get("sha256"),
        current["base_template"]["sha256"],
    )
    pinned_arms = pinned.get("arms") or {}
    current_arms = current["arms"]
    compare("arms.baseline.kind", (pinned_arms.get("baseline") or {}).get("kind"), "none")
    compare(
        "arms.sham.sha256",
        (pinned_arms.get("sham") or {}).get("sha256"),
        current_arms["sham"]["sha256"],
    )
    pinned_method = pinned_arms.get("method") or {}
    current_method = current_arms["method"]
    compare(
        "arms.method.card_sha256 (method card changed; method prompt not refreshed)",
        pinned_method.get("card_sha256"),
        current_method["card_sha256"],
    )
    compare(
        "arms.method.addendum_sha256 (generated method addendum changed)",
        pinned_method.get("addendum_sha256"),
        current_method["addendum_sha256"],
    )
    compare(
        "arms.method.card_path",
        pinned_method.get("card_path"),
        current_method["card_path"],
    )
    compare(
        "arms.method.method_id",
        pinned_method.get("method_id"),
        current_method["method_id"],
    )
    compare(
        "arms.method.generator",
        pinned_method.get("generator"),
        current_method["generator"],
    )
    return errors


def _render_base(base_template: str, task_text: str) -> str:
    if "{{TASK}}" not in base_template:
        raise PromptRegistryError("base_task.txt template has no {{TASK}} placeholder")
    return base_template.replace("{{TASK}}", task_text.strip()).strip() + "\n"


def build_prompt(
    arm: str,
    task_dir: str,
    repo_root: str = REPO_ROOT,
    registry_path: Optional[str] = None,
) -> Dict[str, object]:
    """Render the exact prompt for one arm and return text plus hash metadata.

    Raises PromptRegistryError when the method arm's card or addendum does not
    match the pinned registry entry.
    """
    repo_root = os.path.abspath(repo_root)
    task_dir = os.path.abspath(task_dir)
    base_path = os.path.join(repo_root, BASE_TEMPLATE_REL)
    if not os.path.isfile(base_path):
        raise PromptRegistryError("base template missing: %s" % base_path)
    with open(base_path, "r", encoding="utf-8") as handle:
        base_template = handle.read()
    task_prompt_path = os.path.join(task_dir, "task.md")
    if not os.path.isfile(task_prompt_path):
        raise PromptRegistryError("task prompt missing: %s" % task_prompt_path)
    with open(task_prompt_path, "r", encoding="utf-8") as handle:
        task_text = handle.read()
    base = _render_base(base_template, task_text)
    metadata: Dict[str, object] = {
        "base_template": {
            "path": BASE_TEMPLATE_REL,
            "sha256": sha256_text(base_template),
        },
        "task_prompt": {
            "path": "task.md",
            "sha256": sha256_text(task_text),
        },
    }
    if arm == "baseline":
        text = base
        metadata["addendum"] = {"kind": "none"}
    elif arm == "sham":
        sham_path = os.path.join(repo_root, SHAM_ADDENDUM_REL)
        if not os.path.isfile(sham_path):
            raise PromptRegistryError("sham addendum missing: %s" % sham_path)
        with open(sham_path, "r", encoding="utf-8") as handle:
            addendum = handle.read()
        text = base.rstrip("\n") + "\n\n" + addendum.strip() + "\n"
        metadata["addendum"] = {
            "kind": "sham_file",
            "path": SHAM_ADDENDUM_REL,
            "sha256": sha256_text(addendum),
        }
    elif arm == "method":
        registry_file = os.path.abspath(
            registry_path or os.path.join(repo_root, "trials/harness/prompt_registry.json")
        )
        errors = check_registry(repo_root, registry_file)
        if errors:
            raise PromptRegistryError(
                "method prompt is not pinned to the current method card: " + "; ".join(errors)
            )
        pinned = _load_registry_file(registry_file)
        pinned_method = pinned["arms"]["method"]
        card_rel = pinned_method["card_path"]
        card_path = os.path.join(repo_root, card_rel)
        addendum, card_meta = render_method_addendum(card_path)
        if card_meta["card_sha256"] != pinned_method["card_sha256"]:
            raise PromptRegistryError("method card sha256 does not match prompt registry")
        if card_meta["sha256"] != pinned_method["addendum_sha256"]:
            raise PromptRegistryError("generated method addendum sha256 does not match prompt registry")
        text = base.rstrip("\n") + "\n\n" + addendum.strip() + "\n"
        metadata["addendum"] = {
            "kind": "method_card",
            "card": {
                "path": card_rel,
                "method_id": card_meta["method_id"],
                "sha256": card_meta["card_sha256"],
                "generator": card_meta["generator"],
                "registry_card_sha256": pinned_method["card_sha256"],
                "registry_addendum_sha256": pinned_method["addendum_sha256"],
                "registry_status": "pinned",
            },
            "sha256": card_meta["sha256"],
            "chars": card_meta["chars"],
        }
    else:
        raise PromptRegistryError("unsupported arm: %r" % arm)

    metadata["chars"] = len(text)
    metadata["sha256"] = sha256_text(text)
    return {"text": text, "metadata": metadata}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", default=REPO_ROOT)
    parser.add_argument("--registry", default=None)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="verify pinned hashes against the working tree")
    sub.add_parser("refresh", help="rewrite pinned hashes from the working tree")
    sub.add_parser("show-addendum", help="print the generated method addendum")
    args = parser.parse_args(argv)
    if args.command == "check":
        errors = check_registry(args.repo_root, args.registry)
        if errors:
            for error in errors:
                print("FAIL: " + error, file=sys.stderr)
            return 1
        print("OK: prompt registry matches working tree")
        return 0
    if args.command == "refresh":
        registry = refresh_registry(args.repo_root, args.registry)
        print(
            "OK: refreshed prompt registry; method card sha256=%s addendum sha256=%s"
            % (
                registry["arms"]["method"]["card_sha256"],
                registry["arms"]["method"]["addendum_sha256"],
            )
        )
        return 0
    card_path = os.path.join(args.repo_root, METHOD_CARD_REL)
    addendum, _ = render_method_addendum(card_path)
    sys.stdout.write(addendum)
    return 0


if __name__ == "__main__":
    sys.exit(main())
