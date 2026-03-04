"""Entry point for nhanes-mcp server."""

from .server import mcp_server


def main() -> None:
    mcp_server.run()


if __name__ == "__main__":
    main()
