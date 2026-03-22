from django.test import TestCase


class AssetsSmokeTests(TestCase):
    def test_assets_index_ok(self):
        response = self.client.get("/assets/")
        self.assertEqual(response.status_code, 200)
