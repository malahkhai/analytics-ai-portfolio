import unittest

from src.flavie_retry_policy import is_retryable_flavie_error, safe_error_label


class FlavieRetryPolicyTests(unittest.TestCase):
    def test_validation_failure_can_retry_once(self):
        self.assertTrue(is_retryable_flavie_error(ValueError("Flavie returned an invalid narrative")))

    def test_timeout_can_retry(self):
        self.assertTrue(is_retryable_flavie_error(TimeoutError("request timed out")))

    def test_quota_auth_permission_not_retried(self):
        for message in ("429 RESOURCE_EXHAUSTED", "403 PERMISSION_DENIED", "401 UNAUTHENTICATED", "400 invalid argument"):
            with self.subTest(message=message):
                self.assertFalse(is_retryable_flavie_error(RuntimeError(message)))

    def test_permanent_unclassified_error_not_retried(self):
        self.assertFalse(is_retryable_flavie_error(RuntimeError("missing configuration")))

    def test_safe_error_exposes_only_validation_details(self):
        self.assertIn("invalid narrative", safe_error_label(ValueError("invalid narrative")))
        self.assertEqual(safe_error_label(RuntimeError("sensitive SDK response")), "RuntimeError")


if __name__ == "__main__":
    unittest.main()
