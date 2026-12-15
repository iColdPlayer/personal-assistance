# a django style safeguard that asking user confirmation for any destructive actions.
import functools


def user_confirmation_required(func):
    """
    Block the tool until the agent passes confirmed=True.
    First call → preview only, nothing runs.
    Second call with confirmed=True → executes.
    """
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        if not kwargs.pop("confirmed", False):
            return (
                f"⚠️  `{func.__name__}` was NOT executed.\n"
                f"Show the user this plan and ask for confirmation:\n"
                f"  args: {kwargs}\n"
                f"Only after the user explicitly says yes, call "
                f"`{func.__name__}` again with confirmed=True."
            )
        return func(*args, **kwargs)
    return wrapper