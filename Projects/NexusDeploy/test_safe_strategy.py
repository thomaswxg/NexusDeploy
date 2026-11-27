import unittest
from types import SimpleNamespace

from app.deployment.strategy import resolve_install_strategy


class InstallStrategyTests(unittest.TestCase):
    def test_gui_multi_strategy_is_preserved(self):
        package = SimpleNamespace(
            install_strategy="gui",
            wait_strategy="auto",
            verify_strategy="multi",
            install_type="GUI",
            install_wait_type="manual",
            verify_type="file",
        )

        self.assertEqual(
            resolve_install_strategy(package),
            {
                "install": "gui",
                "wait": "auto",
                "verify": "multi",
            },
        )

    def test_unknown_verify_strategy_falls_back_to_none(self):
        package = SimpleNamespace(
            install_strategy="silent",
            wait_strategy="process",
            verify_strategy="unknown",
        )

        self.assertEqual(
            resolve_install_strategy(package)["verify"],
            "none",
        )

    def test_auto_install_inherits_legacy_silent_type(self):
        package = SimpleNamespace(
            install_strategy="auto",
            install_type="silent",
            wait_strategy="auto",
            verify_strategy="file",
        )

        self.assertEqual(
            resolve_install_strategy(package)["install"],
            "silent",
        )

    def test_auto_install_defaults_to_gui_without_legacy_type(self):
        package = SimpleNamespace(
            install_strategy="auto",
            install_type="",
            wait_strategy="auto",
            verify_strategy="file",
        )

        self.assertEqual(
            resolve_install_strategy(package)["install"],
            "gui",
        )


if __name__ == "__main__":
    unittest.main()
