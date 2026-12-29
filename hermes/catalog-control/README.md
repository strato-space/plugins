# catalog-control for Hermes Agent

Portable Agent Plugins v1 package exposing the Codex catalog manager skill and its deterministic CLI.

Install from this subdirectory in `strato-space/plugins`:

```sh
hermes plugins install strato-space/plugins/hermes/catalog-control --no-enable
hermes plugins enable catalog-control
```

The first catalog generation can be created with `bin/catalog-control sync --import` when Codex CLI is installed. This runs `codex debug models --bundled`. Later `bin/catalog-control sync` rebuilds from the imported source snapshot.

This package carries the CLI, authored configuration, patch instructions and skill. Generated catalog generations are created locally after import.
