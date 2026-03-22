from django.contrib.auth import get_user_model
from django.test import TestCase

from core.models import Affiliation, ExecutingUnit, Membership
from core.services import get_distinct_active_units_for_user, is_member_of_unit, resolve_home


class ExecutingUnitSelectionServicesTests(TestCase):
	def setUp(self):
		user = get_user_model()
		self.user = user.objects.create_user(username="u1", password="pw")
		self.other_user = user.objects.create_user(username="u2", password="pw")

		self.affiliation = Affiliation.objects.create(name="Aff 1", is_active=True)

		self.unit_a = ExecutingUnit.objects.create(
			name="A Unit",
			code="A01",
			affiliation=self.affiliation,
			is_active=True,
		)
		self.unit_b = ExecutingUnit.objects.create(
			name="B Unit",
			code="B01",
			affiliation=self.affiliation,
			is_active=True,
		)
		self.unit_inactive = ExecutingUnit.objects.create(
			name="Z Inactive",
			code="Z01",
			affiliation=self.affiliation,
			is_active=False,
		)

		Membership.objects.create(user=self.user, executing_unit=self.unit_b, is_active=True)
		Membership.objects.create(user=self.user, executing_unit=self.unit_a, is_active=True)
		Membership.objects.create(user=self.user, executing_unit=self.unit_inactive, is_active=True)
		Membership.objects.create(user=self.other_user, executing_unit=self.unit_a, is_active=True)

	def test_get_distinct_active_units_for_user_filters_and_orders(self):
		units = list(get_distinct_active_units_for_user(self.user))
		self.assertEqual(units, [self.unit_a, self.unit_b])

	def test_is_member_of_unit_only_for_active_membership(self):
		self.assertTrue(is_member_of_unit(self.user, self.unit_a))

		Membership.objects.filter(user=self.user, executing_unit=self.unit_a).update(is_active=False)
		self.assertFalse(is_member_of_unit(self.user, self.unit_a))


class HomeServicesTests(TestCase):
	def setUp(self):
		user = get_user_model()
		self.user = user.objects.create_user(username="u1", password="pw")
		self.affiliation = Affiliation.objects.create(name="Aff 1", is_active=True)
		self.unit = ExecutingUnit.objects.create(
			name="A Unit",
			code="A01",
			affiliation=self.affiliation,
			is_active=True,
		)

	def test_resolve_home_without_active_unit_redirects(self):
		result = resolve_home(user=self.user, active_executing_unit_id=None)
		self.assertEqual(result.redirect_to, "select_unit")
		self.assertFalse(result.pop_active_executing_unit_id)

	def test_resolve_home_with_invalid_unit_pops_and_redirects(self):
		result = resolve_home(user=self.user, active_executing_unit_id=999999)
		self.assertEqual(result.redirect_to, "select_unit")
		self.assertTrue(result.pop_active_executing_unit_id)

	def test_resolve_home_with_membership_builds_context(self):
		Membership.objects.create(user=self.user, executing_unit=self.unit, is_active=True)
		result = resolve_home(user=self.user, active_executing_unit_id=self.unit.id)
		self.assertIsNone(result.redirect_to)
		self.assertFalse(result.pop_active_executing_unit_id)
		self.assertIsNotNone(result.context)
		self.assertEqual(result.context["unit"], self.unit)
		self.assertIn("memberships", result.context)
