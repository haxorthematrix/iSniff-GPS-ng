# Ported from original color.py — Python 3 (print statements → functions)
def great_success(s: str) -> str:
    return f"\033[92m{s}\033[0m"

def warning(s: str) -> str:
    return f"\033[93m{s}\033[0m"

def fail(s: str) -> str:
    return f"\033[91m{s}\033[0m"
