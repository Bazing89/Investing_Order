# a LIKE pattern matching q anywhere, for a search box: % and _ in it match themselves. use it
# with ilike(pattern, escape="\\")
def contains(q: str) -> str:
    term = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{term}%"
