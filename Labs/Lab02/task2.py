import csv
import json
import logging
import re
from collections import Counter
from datetime import datetime
from pathlib import Path


def analyze_certificates(
    certs_file: str,
    days_warning: int = 30,
    output_file: str = "ssl_expiry_report.csv",
    output_format: str = "csv",
):
    # Налаштування базового логування
    logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")

    file_path = Path(certs_file)
    if not file_path.exists():
        logging.error(f"Файл бази сертифікатів не знайдено: {certs_file}")  # noqa: LOG015
        return

    logging.info(f"Loading SSL certificates data from {certs_file}...")  # noqa: LOG015

    try:
        with file_path.open("r", encoding="utf-8") as f:
            certificates = json.load(f)
    except json.JSONDecodeError:
        logging.error("Помилка читання JSON файлу. Перевірте формат.")  # noqa: LOG015
        return

    logging.info(f"Audited {len(certificates)} domain certificates.\n")  # noqa: LOG015

    current_date = datetime.now()  # noqa: DTZ005
    issuer_stats = Counter()
    report_data = []

    expired_count = 0
    warning_count = 0

    print("=== Certificate Expiry & Safety Status ===")
    print(
        f"{'Domain':<25} {'Issuer':<20} {'Days Left':<10} {'Status':<10} {'Signature Alg'}"
    )
    print("-" * 85)

    for cert in certificates:
        domain = cert.get("domain", "Unknown")
        issuer = cert.get("issuer", "Unknown")
        valid_to_str = cert.get("validTo", "")
        sig_alg = cert.get("signatureAlgorithm", "Unknown")

        # Підрахунок статистики за видавцем
        issuer_stats[issuer] += 1

        try:
            # Парсинг дати (беремо перші 10 символів для формату YYYY-MM-DD)
            valid_to = datetime.strptime(valid_to_str[:10], "%Y-%m-%d")  # noqa: DTZ007
            days_left = (valid_to - current_date).days
        except ValueError:
            days_left = 999  # Якщо дата відсутня або пошкоджена

        status = "OK"
        # Пошук слабких алгоритмів (MD5 або SHA1) через регулярні вирази
        is_weak = bool(re.search(r"(MD5|SHA1)", sig_alg, re.IGNORECASE))

        if days_left < 0:
            status = "EXPIRED"
            expired_count += 1
        elif days_left <= days_warning:
            status = "WARNING"
            warning_count += 1

        if is_weak and status == "OK":
            status = "WARNING"

        display_alg = f"{sig_alg} (WEAK)" if is_weak else sig_alg

        print(f"{domain:<25} {issuer:<20} {days_left:<10} {status:<10} {display_alg}")

        report_data.append(
            {
                "domain": domain,
                "issuer": issuer,
                "daysLeft": days_left,
                "status": status,
                "signatureAlgorithm": sig_alg,
            }
        )

    print("\n=== Issuer Statistics ===")
    for issuer_name, count in issuer_stats.most_common():
        print(f"{issuer_name:<20} : {count}")
    print()

    # Логування тривог
    if expired_count > 0 or warning_count > 0:
        logging.warning(  # noqa: LOG015
            f"{expired_count} certificate(s) EXPIRED! {warning_count} certificate(s) expiring within {days_warning} days or using weak algorithms!"
        )

    # Експорт результатів
    out_path = Path(output_file)
    if output_format.lower() == "csv":
        with out_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(
                f, fieldnames=["Domain", "Issuer", "DaysLeft", "Status", "SignatureAlg"]
            )
            writer.writeheader()
            writer.writerows(report_data)
    else:
        with out_path.open("w", encoding="utf-8") as f:
            json.dump(report_data, f, indent=4)

    logging.info(f"Report saved to {output_file}")  # noqa: LOG015
