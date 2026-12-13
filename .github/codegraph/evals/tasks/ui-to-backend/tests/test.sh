#!/bin/bash
exec python3 /opt/eval/check.py --require codegraph --require codegraph-ui --expect 'teamDeleteCall' --expect '/team/delete' --expect 'delete_team'
