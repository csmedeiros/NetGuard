#!/bin/bash
exec python3 /opt/eval/check.py --require codegraph-ui --expect 'RegenerateKeyModal' --expect 'KeysPanel' --expect '/regenerate'
