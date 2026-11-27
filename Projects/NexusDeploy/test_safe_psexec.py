import unittest

from app.deployment.psexec import (
    build_psexec_command,
    format_command,
    masked_command_items,
    parse_windows_args,
)


class PsExecSafetyTests(unittest.TestCase):
    def test_password_is_masked_in_logged_command(self):
        command = build_psexec_command(
            "192.0.2.10",
            "Administrator",
            "do-not-log-this-password",
        )

        rendered = format_command(command)

        self.assertIn("********", rendered)
        self.assertNotIn("do-not-log-this-password", rendered)

        detailed = " ".join(masked_command_items(command))
        self.assertNotIn("do-not-log-this-password", detailed)

    def test_windows_arguments_keep_quoted_values(self):
        self.assertEqual(
            parse_windows_args(r'/S "/DIR=C:\Program Files\Nexus"'),
            ["/S", r"/DIR=C:\Program Files\Nexus"],
        )


if __name__ == "__main__":
    unittest.main()
