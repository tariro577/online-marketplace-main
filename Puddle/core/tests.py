from django.template.loader import render_to_string
from django.test import TestCase
from django.urls import reverse


class ErrorPageTests(TestCase):
    def test_unknown_url_renders_branded_404(self):
        response = self.client.get("/missing/")

        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")
        self.assertContains(response, "Page not found", status_code=404)
        self.assertContains(
            response,
            "This page doesn't exist or isn't available to you.",
            status_code=404,
        )
        self.assertContains(response, f'href="{reverse("core:index")}"', status_code=404)
        self.assertContains(response, f'href="{reverse("item:items")}"', status_code=404)

    def test_500_renders_without_request_or_context(self):
        html = render_to_string("500.html")

        self.assertIn("Something went wrong on our end.", html)
        self.assertIn("Try again in a moment.", html)
        self.assertIn('href="/"', html)
        self.assertIn("css/app.css", html)
        self.assertNotIn('aria-label="Primary"', html)
        self.assertNotIn(reverse("item:items"), html)
