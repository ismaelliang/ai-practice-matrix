"""Minimal JSON Patch subset (add/replace/remove on objects)."""

import copy


class PatchError(ValueError):
    """Raised when a patch cannot be applied."""


def _parse_pointer(pointer):
    if not isinstance(pointer, str):
        raise PatchError("pointer must be a string")
    if pointer == "":
        return []
    if not pointer.startswith("/"):
        raise PatchError("pointer must start with '/': %r" % (pointer,))
    tokens = []
    for raw in pointer.split("/")[1:]:
        tokens.append(raw.replace("~0", "~").replace("~1", "/"))
    return tokens


def _apply_one(document, operation):
    if not isinstance(operation, dict):
        raise PatchError("operation must be an object")
    kind = operation.get("op")
    tokens = _parse_pointer(operation.get("path"))
    if kind in ("add", "replace"):
        if "value" not in operation:
            raise PatchError("%s requires a value" % kind)
        value = copy.deepcopy(operation["value"])
        if not tokens:
            return value
        parent = document
        for token in tokens[:-1]:
            if not isinstance(parent, dict) or token not in parent:
                raise PatchError("missing parent path for %r" % (operation.get("path"),))
            parent = parent[token]
        if not isinstance(parent, dict):
            raise PatchError("parent is not an object for %r" % (operation.get("path"),))
        if kind == "replace" and tokens[-1] not in parent:
            raise PatchError("replace target does not exist: %r" % (operation.get("path"),))
        parent[tokens[-1]] = value
        return document
    if kind == "remove":
        if not tokens:
            raise PatchError("cannot remove the document root")
        parent = document
        for token in tokens[:-1]:
            if not isinstance(parent, dict) or token not in parent:
                raise PatchError("missing parent path for %r" % (operation.get("path"),))
            parent = parent[token]
        if not isinstance(parent, dict) or tokens[-1] not in parent:
            raise PatchError("remove target does not exist: %r" % (operation.get("path"),))
        del parent[tokens[-1]]
        return document
    raise PatchError("unsupported operation: %r" % (kind,))


def apply(document, operations):
    """Apply JSON Patch operations and return a new document."""
    if not isinstance(operations, list):
        raise PatchError("operations must be a list")
    result = copy.deepcopy(document)
    for operation in operations:
        result = _apply_one(result, operation)
    return result
