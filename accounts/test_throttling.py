"""
Rate limits: sign-in and token refresh share the `auth` budget per client address, everything else counts per
anonymous address or per signed-in user, and a forged X-Forwarded-For does not buy a fresh budget.

Development and test settings leave every rate at None (unthrottled), so each test sets small rates on DRF's
SimpleRateThrottle for its own duration and starts from an empty cache.
"""

from unittest import mock

from django.core.cache import cache
from django.test import override_settings
from django.urls import path, reverse
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.test import APITestCase
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView

from .test_helpers import create_user

RATES = {'anon': '3/minute', 'user': '4/minute', 'auth': '2/minute'}


class OpenView(APIView):
    """An endpoint anyone may call, like the API schema: DRF checks permissions before throttles, so anonymous
    requests to a protected endpoint are refused with 401 before they count."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return Response({'ok': True})


urlpatterns = [path('open/', OpenView.as_view())]


class ThrottledTestCase(APITestCase):
    def setUp(self):
        patcher = mock.patch.object(SimpleRateThrottle, 'THROTTLE_RATES', RATES)
        patcher.start()
        self.addCleanup(patcher.stop)
        cache.clear()
        self.addCleanup(cache.clear)


class RateLimitTests(ThrottledTestCase):
    def setUp(self):
        super().setUp()
        self.user = create_user('limited', password='testpass123', role='accountant')

    def sign_in(self, password='wrong', **headers):
        return self.client.post(
            reverse('token_obtain_pair'), {'username': 'limited', 'password': password}, **headers
        )

    def test_sign_in_is_refused_with_429_and_retry_after_once_the_auth_budget_is_spent(self):
        self.assertEqual(self.sign_in().status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.sign_in().status_code, status.HTTP_401_UNAUTHORIZED)
        refused = self.sign_in(password='testpass123')
        self.assertEqual(refused.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertGreater(int(refused['Retry-After']), 0)

    def test_a_rotated_x_forwarded_for_does_not_reset_the_count(self):
        self.sign_in(HTTP_X_FORWARDED_FOR='203.0.113.1')
        self.sign_in(HTTP_X_FORWARDED_FOR='203.0.113.2')
        refused = self.sign_in(HTTP_X_FORWARDED_FOR='203.0.113.3')
        self.assertEqual(refused.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_token_refresh_spends_the_same_auth_budget(self):
        refresh = self.sign_in(password='testpass123').data['refresh']
        self.assertEqual(
            self.client.post(reverse('token_refresh'), {'refresh': refresh}).status_code, status.HTTP_200_OK
        )
        refused = self.client.post(reverse('token_refresh'), {'refresh': refresh})
        self.assertEqual(refused.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_a_signed_in_user_is_limited_per_user(self):
        self.client.force_authenticate(self.user)
        url = reverse('company-list')
        codes = [self.client.get(url).status_code for _ in range(5)]
        self.assertEqual(codes, [200, 200, 200, 200, 429])


@override_settings(ROOT_URLCONF=__name__)
class AnonymousRateLimitTests(ThrottledTestCase):
    def test_anonymous_requests_are_limited_per_address(self):
        codes = [self.client.get('/open/').status_code for _ in range(4)]
        self.assertEqual(codes, [200, 200, 200, 429])

    def test_a_forged_x_forwarded_for_does_not_buy_a_fresh_budget(self):
        codes = [self.client.get('/open/', HTTP_X_FORWARDED_FOR=f'198.51.100.{n}').status_code for n in range(4)]
        self.assertEqual(codes, [200, 200, 200, 429])
