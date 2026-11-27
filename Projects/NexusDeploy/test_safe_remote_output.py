import unittest

from app.deployment.executor import (
    _marker_value,
    _parse_driver_state,
    _parse_file_state,
)


class RemoteMarkerParsingTests(unittest.TestCase):
    def test_file_marker_survives_psexec_banner_concatenation(self):
        output = (
            "__NEXUS_FILE_EXISTS__:YESConnecting to 192.0.2.10...\n"
            "powershell.exe exited with error code 0."
        )

        state = _parse_file_state(
            output,
            "__NEXUS_FILE_EXISTS__",
            "__NEXUS_FILE_SIZE__",
            "__NEXUS_FILE_LASTWRITE__",
        )

        self.assertTrue(state["exists"])

    def test_driver_marker_is_accepted_without_wrapper_end_marker(self):
        output = (
            "__NEXUS_DRIVER_FOUND__:YESConnecting to 192.0.2.10...\n"
            "powershell.exe exited with error code 0."
        )

        state = _parse_driver_state(output)

        self.assertTrue(state["query_success"])
        self.assertTrue(state["exists"])

    def test_marker_values_stop_before_next_marker(self):
        output = (
            "__NEXUS_DRIVER_PUBLISHED__:oem10.inf"
            "__NEXUS_DRIVER_ORIGINAL__:device.inf"
        )

        self.assertEqual(
            _marker_value(output, "__NEXUS_DRIVER_PUBLISHED__"),
            "oem10.inf",
        )


if __name__ == "__main__":
    unittest.main()
