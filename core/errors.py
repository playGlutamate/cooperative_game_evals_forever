"""The two kinds of failure that are nobody's result."""


class InfraError(RuntimeError):
    """The harness failed, not the agent. Such runs are never scored."""


class UsageError(ValueError):
    """Something the person typed. The command line shows the message without a traceback."""
