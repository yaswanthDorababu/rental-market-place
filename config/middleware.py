from uuid import UUID, uuid4


class RequestContextMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        supplied_id = request.headers.get("X-Correlation-ID")
        try:
            correlation_id = str(UUID(supplied_id)) if supplied_id else str(uuid4())
        except ValueError:
            correlation_id = str(uuid4())
        request.correlation_id = correlation_id
        response = self.get_response(request)
        response["X-Correlation-ID"] = correlation_id
        return response
