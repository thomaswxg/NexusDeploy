import tempfile
import unittest
from pathlib import Path

from app.devices.importer import (
    parse_device_file,
    write_device_template,
)
from app.security.credentials import (
    is_protected_secret,
    protect_secret,
    unprotect_secret,
)


class CredentialProtectionTests(unittest.TestCase):
    def test_dpapi_round_trip(self):
        value = "车站密码-Secret-42"
        protected = protect_secret(value)

        self.assertTrue(is_protected_secret(protected))
        self.assertNotIn(value, protected)
        self.assertEqual(unprotect_secret(protected), value)

    def test_legacy_plaintext_remains_readable(self):
        self.assertEqual(unprotect_secret("legacy-password"), "legacy-password")


class DeviceImporterTests(unittest.TestCase):
    def test_chinese_csv_and_row_validation(self):
        content = (
            "设备名称,IP地址,用户名,密码,目标盘符,备注\n"
            "车站-001,10.20.1.11,user-a,pass-a,C,1号站\n"
            "车站-002,10.20.2.12,user-b,pass-b,D,2号站\n"
            "错误车站,not-an-ip,user-c,pass-c,C,错误\n"
            "重复车站,10.20.1.11,user-d,pass-d,C,重复\n"
        )

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "devices.csv"
            path.write_text(content, encoding="utf-8-sig")
            result = parse_device_file(path)

        self.assertEqual(result.total_rows, 4)
        self.assertEqual(len(result.records), 2)
        self.assertEqual(len(result.errors), 2)
        self.assertEqual(result.records[0]["ip_address"], "10.20.1.11")
        self.assertEqual(result.records[1]["username"], "user-b")

    def test_default_credentials_fill_blank_columns(self):
        content = (
            "hostname\tip\tusername\tpassword\n"
            "station-a\t10.0.0.10\t\t\n"
        )

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "devices.tsv"
            path.write_text(content, encoding="utf-8")
            result = parse_device_file(
                path,
                default_username="shared-user",
                default_password="shared-password",
            )

        self.assertEqual(len(result.records), 1)
        self.assertEqual(result.records[0]["username"], "shared-user")
        self.assertEqual(result.records[0]["password"], "shared-password")

    def test_template_contains_required_headers(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "template.csv"
            write_device_template(path)
            header = path.read_text(encoding="utf-8-sig").splitlines()[0]

        self.assertEqual(
            header,
            "设备名称,IP地址,用户名,密码,目标盘符,备注",
        )

    def test_parses_500_device_rows(self):
        lines = ["设备名称,IP地址,用户名,密码"]
        for index in range(500):
            lines.append(
                f"车站-{index + 1},10.20.{index // 200 + 1}.{index % 200 + 1},user,password"
            )

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "stations-500.csv"
            path.write_text("\n".join(lines), encoding="utf-8-sig")
            result = parse_device_file(path)

        self.assertEqual(result.total_rows, 500)
        self.assertEqual(len(result.records), 500)
        self.assertEqual(result.errors, [])


if __name__ == "__main__":
    unittest.main()
