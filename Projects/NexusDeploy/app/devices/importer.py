import csv
import ipaddress
from dataclasses import dataclass
from pathlib import Path

from app.database.db import SessionLocal
from app.devices.model import Device


HEADER_ALIASES = {
    "hostname": ("hostname", "host", "设备名称", "主机名", "计算机名"),
    "ip_address": (
        "ip_address",
        "ip",
        "address",
        "ip地址",
        "IP地址",
        "IP 地址",
    ),
    "username": ("username", "user", "用户名", "账号", "登录用户"),
    "password": ("password", "pass", "密码", "登录密码"),
    "drive": ("drive", "目标盘符", "盘符"),
    "remark": ("remark", "note", "备注", "说明"),
}


@dataclass
class DeviceImportResult:
    records: list
    errors: list
    total_rows: int


@dataclass
class DeviceImportSummary:
    created: int = 0
    updated: int = 0
    skipped: int = 0


def _normalize_header(value):
    return str(value or "").strip().lstrip("\ufeff")


def _build_header_map(fieldnames):
    normalized = {
        _normalize_header(name): name
        for name in fieldnames
        if name is not None
    }
    result = {}

    for canonical, aliases in HEADER_ALIASES.items():
        for alias in aliases:
            if alias in normalized:
                result[canonical] = normalized[alias]
                break

    return result


def _detect_delimiter(path, sample):
    suffix = Path(path).suffix.lower()
    if suffix == ".tsv":
        return "\t"

    try:
        return csv.Sniffer().sniff(sample, delimiters=",\t;").delimiter
    except csv.Error:
        return ","


def parse_device_file(
    path,
    default_username="",
    default_password="",
):
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(f"设备文件不存在: {path}")

    with file_path.open("r", encoding="utf-8-sig", newline="") as file:
        sample = file.read(8192)
        file.seek(0)
        delimiter = _detect_delimiter(file_path, sample)
        reader = csv.DictReader(file, delimiter=delimiter)
        header_map = _build_header_map(reader.fieldnames)

        required = {"hostname", "ip_address", "username", "password"}
        missing = required - header_map.keys()
        if missing:
            labels = {
                "hostname": "设备名称",
                "ip_address": "IP地址",
                "username": "用户名",
                "password": "密码",
            }
            missing_labels = "、".join(labels[item] for item in sorted(missing))
            raise ValueError(f"设备文件缺少必要列: {missing_labels}")

        records = []
        errors = []
        seen_ips = set()
        row_count = 0

        for row_number, row in enumerate(reader, start=2):
            if not any(str(value or "").strip() for value in row.values()):
                continue

            row_count += 1
            values = {}
            for key, column in header_map.items():
                value = str(row.get(column, "") or "")
                values[key] = value if key == "password" else value.strip()
            ip_address = values.get("ip_address", "")

            try:
                parsed = ipaddress.ip_address(ip_address)
                if parsed.version != 4:
                    raise ValueError("只支持 IPv4")
                ip_address = str(parsed)
            except ValueError as error:
                errors.append(f"第 {row_number} 行 IP 无效: {ip_address} ({error})")
                continue

            if ip_address in seen_ips:
                errors.append(f"第 {row_number} 行 IP 重复: {ip_address}")
                continue
            seen_ips.add(ip_address)

            hostname = values.get("hostname", "") or ip_address
            username = values.get("username", "") or str(default_username or "").strip()
            password = values.get("password", "") or str(default_password or "")

            if not username:
                errors.append(f"第 {row_number} 行缺少用户名: {ip_address}")
                continue
            if not password:
                errors.append(f"第 {row_number} 行缺少密码: {ip_address}")
                continue

            records.append(
                {
                    "hostname": hostname,
                    "ip_address": ip_address,
                    "username": username,
                    "password": password,
                    "drive": values.get("drive", ""),
                    "remark": values.get("remark", ""),
                }
            )

    return DeviceImportResult(
        records=records,
        errors=errors,
        total_rows=row_count,
    )


def save_imported_devices(records, update_existing=False):
    summary = DeviceImportSummary()
    db = SessionLocal()

    try:
        for record in records:
            existing = (
                db.query(Device)
                .filter(Device.ip_address == record["ip_address"])
                .first()
            )

            if existing:
                if not update_existing:
                    summary.skipped += 1
                    continue

                existing.hostname = record["hostname"]
                existing.username = record["username"]
                existing.password = record["password"]
                existing.drive = record.get("drive") or existing.drive
                existing.remark = record.get("remark") or existing.remark
                summary.updated += 1
                continue

            db.add(
                Device(
                    hostname=record["hostname"],
                    ip_address=record["ip_address"],
                    username=record["username"],
                    password=record["password"],
                    drive=record.get("drive", ""),
                    remark=record.get("remark", ""),
                    status="unknown",
                )
            )
            summary.created += 1

        db.commit()
        return summary
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def write_device_template(path):
    with Path(path).open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(
            ["设备名称", "IP地址", "用户名", "密码", "目标盘符", "备注"]
        )
        writer.writerow(
            ["车站-001", "10.20.1.11", "Administrator", "示例密码", "C", "1 号车站"]
        )
