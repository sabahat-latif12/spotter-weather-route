class TripError(Exception):
    """A problem we can explain to the user. Carries the HTTP status to return."""

    status = 400


class ServiceDown(TripError):
    """The routing or weather service failed."""

    status = 502


class ServiceBusy(ServiceDown):
    """We hit a free service's rate limit."""

    status = 503
