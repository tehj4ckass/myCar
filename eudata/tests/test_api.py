import pytest
from eudata.api import _extract_csrf

def test_extract_csrf_with_colon():
    html = "var csrf_token: 'abc123_token';"
    assert _extract_csrf(html) == "abc123_token"

def test_extract_csrf_with_equals():
    html = "csrf_token = 'def456_token';"
    assert _extract_csrf(html) == "def456_token"

def test_extract_csrf_double_quotes():
    html = 'var csrf_token: "double_quote_token";'
    assert _extract_csrf(html) == "double_quote_token"

def test_extract_csrf_whitespace():
    html = "  csrf_token   :   'spaced_token'  ;"
    assert _extract_csrf(html) == "spaced_token"

def test_extract_csrf_equals_double_quotes_whitespace():
    html = '   csrf_token=   "mix_token"'
    assert _extract_csrf(html) == "mix_token"

def test_extract_csrf_no_token():
    html = "<html><body><h1>No token here</h1></body></html>"
    assert _extract_csrf(html) is None

def test_extract_csrf_empty_string():
    assert _extract_csrf("") is None

def test_extract_csrf_embedded_in_large_html():
    html = """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <title>Login</title>
        <script>
            window.config = {
                api_url: "https://api.example.com",
                csrf_token: 'secret-token-xyz-789'
            };
        </script>
    </head>
    <body>
        <form action="/login" method="POST">
            <!-- some other stuff -->
        </form>
    </body>
    </html>
    """
    assert _extract_csrf(html) == "secret-token-xyz-789"

def test_extract_csrf_malformed_but_matching():
    html = "csrf_token: 'unterminated"
    assert _extract_csrf(html) is None

    html = "csrf_token: \"unterminated_double"
    assert _extract_csrf(html) is None
