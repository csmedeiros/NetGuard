#!/bin/bash
exec python3 /opt/eval/check.py --require codegraph-ui --expect 'RegenerateKeyModal' --file-contains '/app/litellm/ui/litellm-dashboard/src/components/organisms/RegenerateKeyModal.tsx:regenerate-key-submit'
