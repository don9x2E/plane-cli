class PlaneCLIError(Exception):
    def __init__(self, message: str = "Plane CLI에서 오류가 발생했습니다.") -> None:
        super().__init__(message)


class ConfigurationError(PlaneCLIError):
    def __init__(self, message: str = "설정 파일이 올바르지 않거나 누락되었습니다.") -> None:
        super().__init__(message)


class AuthenticationError(PlaneCLIError):
    def __init__(self, message: str = "인증에 실패했습니다. API 키를 확인해 주세요.") -> None:
        super().__init__(message)


class APIError(PlaneCLIError):
    def __init__(self, message: str = "Plane API 요청 중 오류가 발생했습니다.") -> None:
        super().__init__(message)


class NLUError(PlaneCLIError):
    def __init__(self, message: str = "자연어 해석 중 오류가 발생했습니다.") -> None:
        super().__init__(message)


class ValidationError(PlaneCLIError):
    def __init__(self, message: str = "입력값 검증에 실패했습니다.") -> None:
        super().__init__(message)


class NotFoundError(PlaneCLIError):
    def __init__(self, message: str = "요청한 항목을 찾을 수 없습니다.") -> None:
        super().__init__(message)


class PermissionError(PlaneCLIError):
    def __init__(self, message: str = "요청을 수행할 권한이 없습니다.") -> None:
        super().__init__(message)
