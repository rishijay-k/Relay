class UnknownModelError(Exception):
    pass


class AllProvidersUnavailableError(Exception):

    def __init__(self, attempts: list[dict]):
        self.attempts = attempts
        super().__init__("All eligible providers unavailable")
