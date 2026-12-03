"""GitDone worker contract prototype: trusted, locally authored learner code only."""

__all__ = ["HostWorker", "Result", "Status"]


def __getattr__(name):
    # Android service entry does not import desktop-only subprocess machinery.
    if name in __all__:
        from . import host
        return getattr(host, name)
    raise AttributeError(name)
