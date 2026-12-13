#!/bin/bash
exec python3 /opt/eval/check.py --require codegraph --expect 'CustomBatchLogger' --expect 'DataDogLogger' --expect 'LangsmithLogger' --expect 'SQSLogger'
