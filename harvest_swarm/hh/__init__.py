"""hyper-heuristics over the dispatch rules."""


def load_hh(name: str, cfg: dict, **kw):
    if name == "gphh":
        from .gphh import load_gphh
        return load_gphh(cfg, **kw)
    from .selection import load_selection
    return load_selection(cfg, **kw)
