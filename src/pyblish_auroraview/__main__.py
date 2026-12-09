"""Standalone entry point; an embedded host uses show() directly."""


def main():
    import argparse
    import sys

    parser = argparse.ArgumentParser(description="Pyblish AuroraView publisher")
    parser.add_argument("--demo", action="store_true", help="Publish real temporary sample files")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    from qtpy.QtWidgets import QApplication

    from . import show
    from .demo import plugins

    app = QApplication.instance() or QApplication(sys.argv[:1])
    show(plugins=plugins() if args.demo else None, workers=args.workers)
    return app.exec_()


if __name__ == "__main__":
    raise SystemExit(main())
