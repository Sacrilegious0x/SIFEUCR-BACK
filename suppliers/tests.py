from django.test import TestCase

from suppliers.serializers import SupplierCreateRequestSerializer


class SupplierCreateRequestSerializerTests(TestCase):
	def test_validate_id_number_returns_normalized_value(self):
		serializer = SupplierCreateRequestSerializer(
			data={
				"id_number": "  123456789  ",
				"legal_name": "Proveedor Test S.A.",
				"trade_name": "",
				"email": "proveedor@test.com",
				"phone_number": "",
				"province": "SAN JOSÉ",
				"iban": "CR00000000000000000000000000",
				"category_ids": [1],
			}
		)

		# Serializer validation shouldn't drop id_number.
		serializer.is_valid(raise_exception=True)
		self.assertEqual(serializer.validated_data["id_number"], "123456789")
