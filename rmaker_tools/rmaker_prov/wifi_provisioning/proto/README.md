# Wi-Fi provisioning protobuf sources

Regenerate the Python modules in `../python/` with:

```bash
tools/gen_protos.sh
```

(from the repository root). That script runs `protoc` and rewrites the
generated imports so the modules load as part of `rmaker_tools`. Do not commit
the top-level `import *_pb2` lines that a plain `protoc` run writes.
