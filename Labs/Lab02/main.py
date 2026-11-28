import argparse

from Labs.Lab02.task1 import Admin, AuditLog, User, UserAccount
from Labs.Lab02.task2 import analyze_certificates


def run_demo():
    print("=== Демонстрація Завдання 1 (ООП) ===")

    # Створюємо адміністратора
    admin = Admin("vladyslav_admin", "vlad_shtelma@example.com")
    admin.set_password("StrongPassword123")
    admin.grant_permission("read_logs")
    print(admin)

    # Створюємо звичайного користувача з помилковим email для демонстрації валідації
    print("\nСпроба створення юзера з неправильним email:")
    user = User("guest", "test@domain.com")
    try:
        user.email = "bad-email"
    except ValueError as e:
        print(f"Помилка: {e}")

    # Створюємо систему аудиту та акаунт
    audit = AuditLog()
    account = UserAccount(admin, audit)

    print("\nСпроба входу (неправильний пароль):")
    account.login("vladyslav_admin", "WrongPass!", "192.168.1.5")

    print("\nСпроба входу (правильний пароль):")
    account.login("vladyslav_admin", "StrongPassword123", "192.168.1.5")
    print(f"Авторизовано: {account.is_authenticated()}")

    print("\nВихід із системи...")
    account.logout()

    print("\n=== Журнал аудиту ===")
    audit.show_all()


def main():
    parser = argparse.ArgumentParser(description="Утиліта кібербезпеки (Лабораторна 2)")
    subparsers = parser.add_subparsers(dest="command", help="Доступні команди")

    # Підкоманда для Завдання 1
    demo_parser = subparsers.add_parser(  # noqa: F841
        "demo", help="Запуск демонстрації Завдання 1 (ООП)"
    )

    # Підкоманда для Завдання 2 (Варіант 10)
    analyze_parser = subparsers.add_parser(
        "analyze", help="Запуск моніторингу SSL-сертифікатів"
    )
    analyze_parser.add_argument(
        "--certs-data", required=True, help="Шлях до файлу certificates.json"
    )
    analyze_parser.add_argument(
        "--days-warning",
        type=int,
        default=30,
        help="Днів до попередження про закінчення терміну дії",
    )
    analyze_parser.add_argument(
        "--output-report",
        default="Labs/Lab02/data/ssl_expiry_report.csv",
        help="Шлях до файлу звіту",
    )
    analyze_parser.add_argument(
        "--format",
        choices=["csv", "json"],
        default="csv",
        help="Формат збереження звіту",
    )

    args = parser.parse_args()

    if args.command == "demo":
        run_demo()
    elif args.command == "analyze":
        analyze_certificates(
            args.certs_data, args.days_warning, args.output_report, args.format
        )
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
