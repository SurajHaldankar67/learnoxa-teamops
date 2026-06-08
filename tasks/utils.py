import re

def normalize_seed_title(title):
    if not title:
        return title
    # Match "Seed CEO Task <number>" or "Seed Self Task <name> <number>" case-insensitively
    if re.match(r"^Seed\s+(CEO\s+Task\s+\d+|Self\s+Task\s+\w+\s+\d+)$", title, re.IGNORECASE):
        return re.sub(r"^Seed\s+", "", title, flags=re.IGNORECASE)
    return title
