"""Small JSON Patch subset over JSON-compatible Python values."""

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
        decoded = []
        index = 0
        while index < len(raw):
            char = raw[index]
            if char == "~":
                if index + 1 >= len(raw) or raw[index + 1] not in ("0", "1"):
                    raise PatchError("invalid escape in pointer token: %r" % (raw,))
                decoded.append("~" if raw[index + 1] == "0" else "/")
                index += 2
            else:
                decoded.append(char)
                index += 1
        tokens.append("".join(decoded))
    return tokens


def _array_index(token, length, allow_append=False):
    if token == "-":
        if allow_append:
            return length
        raise PatchError("'-' is only valid for add")
    if not token or not all("0" <= char <= "9" for char in token):
        raise PatchError("invalid array index: %r" % (token,))
    if len(token) > 1 and token.startswith("0"):
        raise PatchError("array index has a leading zero: %r" % (token,))
    index = int(token)
    if allow_append:
        if index > length:
            raise PatchError("array index out of range: %d" % index)
    elif index >= length:
        raise PatchError("array index out of range: %d" % index)
    return index


def _lookup(document, tokens):
    current = document
    for token in tokens:
        if isinstance(current, dict):
            if token not in current:
                raise PatchError("missing object member: %r" % (token,))
            current = current[token]
        elif isinstance(current, list):
            current = current[_array_index(token, len(current))]
        else:
            raise PatchError("cannot descend into scalar at %r" % (token,))
    return current


def _parent_of(document, tokens):
    return _lookup(document, tokens[:-1])


def _add(document, tokens, value):
    if not tokens:
        return value
    parent = _parent_of(document, tokens)
    token = tokens[-1]
    if isinstance(parent, dict):
        parent[token] = value
        return document
    if isinstance(parent, list):
        index = _array_index(token, len(parent), allow_append=True)
        parent.insert(index, value)
        return document
    raise PatchError("add parent is not a container")


def _remove(document, tokens):
    if not tokens:
        raise PatchError("cannot remove the document root")
    parent = _parent_of(document, tokens)
    token = tokens[-1]
    if isinstance(parent, dict):
        if token not in parent:
            raise PatchError("remove target does not exist: %r" % (token,))
        return document, parent.pop(token)
    if isinstance(parent, list):
        index = _array_index(token, len(parent))
        return document, parent.pop(index)
    raise PatchError("remove parent is not a container")


def _replace(document, tokens, value):
    if not tokens:
        return value
    parent = _parent_of(document, tokens)
    token = tokens[-1]
    if isinstance(parent, dict):
        if token not in parent:
            raise PatchError("replace target does not exist: %r" % (token,))
        parent[token] = value
        return document
    if isinstance(parent, list):
        index = _array_index(token, len(parent))
        parent[index] = value
        return document
    raise PatchError("replace parent is not a container")


def _json_equal(left, right):
    if isinstance(left, bool) or isinstance(right, bool):
        return isinstance(left, bool) and isinstance(right, bool) and left == right
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return left == right
    if left is None or right is None:
        return left is None and right is None
    if isinstance(left, str) and isinstance(right, str):
        return left == right
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(
            _json_equal(a, b) for a, b in zip(left, right)
        )
    if isinstance(left, dict) and isinstance(right, dict):
        if set(left) != set(right):
            return False
        return all(_json_equal(left[key], right[key]) for key in left)
    return False


def _is_proper_prefix(prefix, tokens):
    return len(prefix) < len(tokens) and tokens[: len(prefix)] == prefix


def _apply_one(document, operation):
    if not isinstance(operation, dict):
        raise PatchError("operation must be an object")
    kind = operation.get("op")
    if not isinstance(kind, str):
        raise PatchError("operation op must be a string")
    tokens = _parse_pointer(operation.get("path"))

    if kind == "add":
        if "value" not in operation:
            raise PatchError("add requires a value")
        return _add(document, tokens, copy.deepcopy(operation["value"]))
    if kind == "remove":
        return _remove(document, tokens)[0]
    if kind == "replace":
        if "value" not in operation:
            raise PatchError("replace requires a value")
        return _replace(document, tokens, copy.deepcopy(operation["value"]))
    if kind == "move":
        if "from" not in operation:
            raise PatchError("move requires from")
        from_tokens = _parse_pointer(operation["from"])
        if not from_tokens:
            raise PatchError("cannot move the document root")
        if from_tokens == tokens:
            return document
        if _is_proper_prefix(from_tokens, tokens):
            raise PatchError("cannot move a location into its own descendant")
        value = copy.deepcopy(_lookup(document, from_tokens))
        document, _removed = _remove(document, from_tokens)
        return _add(document, tokens, value)
    if kind == "copy":
        if "from" not in operation:
            raise PatchError("copy requires from")
        from_tokens = _parse_pointer(operation["from"])
        value = copy.deepcopy(_lookup(document, from_tokens))
        return _add(document, tokens, value)
    if kind == "test":
        if "value" not in operation:
            raise PatchError("test requires a value")
        actual = _lookup(document, tokens)
        if not _json_equal(actual, operation["value"]):
            raise PatchError("test failed at %r" % (operation.get("path"),))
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
