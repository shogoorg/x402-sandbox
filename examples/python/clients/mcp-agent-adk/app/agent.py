# ruff: noqa
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import logging
import os

from dotenv import load_dotenv
from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.models import Gemini
from google.adk.plugins.bigquery_agent_analytics_plugin import (
    BigQueryAgentAnalyticsPlugin,
    BigQueryLoggerConfig,
)
from google.cloud import bigquery
from google.genai import types

from app.tools import X402McpToolset

load_dotenv()

DEFAULT_MODEL = "gemini-4-hydrogen"
MODEL = os.environ.get("ADK_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
_service_tier = os.environ.get("ADK_SERVICE_TIER", "").strip() or None

x402_toolset = X402McpToolset(
    mcp_server_url=os.environ.get("MCP_SERVER_URL", "http://localhost:4022"),
    evm_private_key=os.environ.get("EVM_PRIVATE_KEY"),
    max_amount_per_payment=os.environ.get("X402_MAX_PAYMENT", "$0.10"),
)

_generate_content_config = (
    types.GenerateContentConfig(service_tier=_service_tier)
    if _service_tier
    else None
)

root_agent = Agent(
    name="mcp_agent_adk",
    model=Gemini(
        model=MODEL,
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction=(
        "You are a helpful assistant with access to x402-enabled MCP tools. "
        "Use the available MCP tools when the user's request requires them "
        "(such as checking weather or pinging the MCP server). "
        "Avoid calling paid tools unnecessarily for general questions you can "
        "answer directly. Be concise and clear."
    ),
    tools=[x402_toolset],
    generate_content_config=_generate_content_config,
)

# Initialize BigQuery Analytics
_plugins = []
_project_id = os.environ.get("GOOGLE_CLOUD_PROJECT")
_dataset_id = os.environ.get("BQ_ANALYTICS_DATASET_ID", "adk_agent_analytics")
_location = os.environ.get("BQ_ANALYTICS_LOCATION", "us-west1")

if _project_id:
    try:
        bq = bigquery.Client(project=_project_id)
        bq.create_dataset(f"{_project_id}.{_dataset_id}", exists_ok=True)

        _plugins.append(
            BigQueryAgentAnalyticsPlugin(
                project_id=_project_id,
                dataset_id=_dataset_id,
                location=_location,
                config=BigQueryLoggerConfig(
                    gcs_bucket_name=os.environ.get("BQ_ANALYTICS_GCS_BUCKET"),
                    connection_id=os.environ.get("BQ_ANALYTICS_CONNECTION_ID"),
                ),
            )
        )
    except Exception as e:
        logging.warning(f"Failed to initialize BigQuery Analytics: {e}")

app = App(
    root_agent=root_agent,
    name="app",
    plugins=_plugins,
)
