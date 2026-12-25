from sending_app.cli import build_parser
from sending_app.core.cli_settings import build_settings
from sending_app.main_dump_service import MainDumpService


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    selected = (
        [args.services] if isinstance(args.services, str) else args.services
    )
    settings = build_settings(args)
    service = MainDumpService(*selected, settings=settings)
    service.run_upload(args.dump_file, newest_dump=args.newest_dump)


if __name__ == "__main__":
    main()
