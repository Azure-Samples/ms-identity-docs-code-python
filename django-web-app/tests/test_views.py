from unittest.mock import patch

from django.test import TestCase
from django.template.exceptions import TemplateDoesNotExist


class TemplateAccessibilityTest(TestCase):
    def test_login_attempt_should_render_its_template(self):
        try:
            response = self.client.get("/")  # It will trigger the login attempt
            self.assertLess(response.status_code, 400)
            # The response could be rendered by login.html if .env is complete,
            # or by auth_error.html otherwise.
            # I haven't figured out how to mock the .env to test it decisively.
        except TemplateDoesNotExist:
            self.fail(
                "Template should be accessible, "
                "typically came from inside the Identity package.")

    @patch("mysite.views.requests.get")
    def test_anonymous_call_api_does_not_forward_to_graph(self, get):
        response = self.client.get("/call_api")
        self.assertLess(response.status_code, 400)
        self.assertNotContains(response, "Result of API call", status_code=response.status_code)
        get.assert_not_called()

