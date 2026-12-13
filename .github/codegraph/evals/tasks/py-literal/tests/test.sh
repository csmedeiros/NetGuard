#!/bin/bash
exec python3 /opt/eval/check.py --require codegraph --expect '_state_error' --expect 'open_continuation' --expect 'seal_continuation'
