SET LOCAL lock_timeout = '10s';

CREATE TABLE IF NOT EXISTS "LiteLLM_DLPEventLogs" (
    "id" TEXT NOT NULL,
    "request_id" TEXT NOT NULL,
    "startTime" TIMESTAMP(3) NOT NULL,
    "api_key" TEXT NOT NULL DEFAULT '',
    "team_id" TEXT,
    "guardrail_name" TEXT NOT NULL,
    "action" TEXT NOT NULL,
    "matched_rules" TEXT[] DEFAULT ARRAY[]::TEXT[],
    "model_group" TEXT NOT NULL DEFAULT '',
    "routed_model_group" TEXT,
    "masked_messages" JSONB NOT NULL DEFAULT '[]',

    CONSTRAINT "LiteLLM_DLPEventLogs_pkey" PRIMARY KEY ("id")
);

CREATE INDEX IF NOT EXISTS "LiteLLM_DLPEventLogs_startTime_idx" ON "LiteLLM_DLPEventLogs"("startTime");

CREATE INDEX IF NOT EXISTS "LiteLLM_DLPEventLogs_team_id_startTime_idx" ON "LiteLLM_DLPEventLogs"("team_id", "startTime");

CREATE INDEX IF NOT EXISTS "LiteLLM_DLPEventLogs_request_id_idx" ON "LiteLLM_DLPEventLogs"("request_id");
