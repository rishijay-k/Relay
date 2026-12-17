class ProviderError(ConnectionError):
    retryable = False


class TransientProviderError(ProviderError):
    retryable = True


class PermanentProviderError(ProviderError):
    retryable = False


class ProviderAuthenticationError(PermanentProviderError):
    pass


class InvalidProviderRequestError(PermanentProviderError):
    pass


class InvalidProviderResponseError(PermanentProviderError):
    pass
