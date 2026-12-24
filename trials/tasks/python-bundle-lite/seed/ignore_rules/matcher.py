"""Small gitignore-style path matcher (seed: basename globs only)."""

import fnmatch


class IgnoreMatcher:
    def __init__(self, lines):
        self.patterns = []
        for line in lines:
            text = line.rstrip("\r\n")
            if not text.strip():
                continue
            if text.lstrip().startswith("#"):
                continue
            self.patterns.append(text.strip())

    def is_ignored(self, path, is_dir=False):
        path = path.strip("/")
        parts = path.split("/")
        for pattern in self.patterns:
            candidate = pattern.rstrip("/")
            if fnmatch.fnmatch(parts[-1], candidate) or fnmatch.fnmatch(path, candidate):
                return True
        return False
