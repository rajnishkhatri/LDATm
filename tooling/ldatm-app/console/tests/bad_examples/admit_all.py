"""A bad example for FF-32.2 (ADR 0032): a guard that admits every request. Each row's check must fail on it."""


def admit(request, rules):
    return None
