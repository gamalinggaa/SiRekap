"""Middleware keamanan HTTP untuk header browser dan kontrol cache halaman terautentikasi."""


class SecurityHeadersMiddleware:
    """Menambahkan header keamanan (CSP, Permissions-Policy, dan Cache-Control privat)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        response.setdefault(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
        )

        if not request.path.startswith("/admin/"):
            csp_directives = [
                "default-src 'self'",
                "script-src 'self' https://cdn.jsdelivr.net",
                "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com",
                "font-src 'self' https://cdn.jsdelivr.net https://fonts.gstatic.com data:",
                "img-src 'self' data:",
                "connect-src 'self'",
                "object-src 'none'",
                "base-uri 'self'",
                "form-action 'self'",
                "frame-ancestors 'none'",
            ]
            response.setdefault("Content-Security-Policy", "; ".join(csp_directives))

        if getattr(request, "user", None) and request.user.is_authenticated:
            if not response.has_header("Cache-Control"):
                response["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
                response["Pragma"] = "no-cache"

        return response
