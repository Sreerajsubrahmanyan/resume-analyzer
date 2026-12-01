from django.test import TestCase


class HomePageTests(TestCase):
    def test_home_page_renders_upload_form(self):
        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Resume Analyzer')
        self.assertContains(response, 'Analyze resume')
        self.assertContains(response, 'application/pdf')
        self.assertContains(response, 'Job description')

    def test_post_explains_analysis_is_not_available(self):
        response = self.client.post('/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Analysis is coming soon.')
