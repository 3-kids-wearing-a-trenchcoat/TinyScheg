"""Run TinyScheg from the command line: python src/main.py INPUT [-o OUTPUT]."""

if __name__ == "__main__":
    # Imported here rather than at the top: where the parallel search spawns its processes (Windows, macOS), each one
    # starts by importing this file under another name, and would otherwise load the whole command line (the output
    # writers, YAML) for nothing, slowing the search's start-up
    from tinyscheg.cli import main
    raise SystemExit(main())
