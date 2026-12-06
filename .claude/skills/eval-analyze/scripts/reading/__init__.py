"""The reading page's builder for open-coding mode: core.py plus one host profile."""

PROFILES = ("generic", "ldatm")


def load_profile(name: str):
    if name == "ldatm":
        from . import profile_ldatm as mod
    elif name == "generic":
        from . import profile_generic as mod
    else:
        raise ValueError(f"unknown profile {name!r}; known: {', '.join(PROFILES)}")
    return mod.Profile
