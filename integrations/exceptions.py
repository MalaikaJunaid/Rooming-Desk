class IntegrationError(ValueError):
    """Only safe, operator-facing messages. Never include a response body or secret."""
