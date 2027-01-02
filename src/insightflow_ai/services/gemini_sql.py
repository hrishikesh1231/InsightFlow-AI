"""Gemini-powered SQL drafting. Generated SQL is not executed by this service."""

import json

from google import genai
from google.genai import types

from insightflow_ai.config import get_settings


SQL_RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "sql": {"type": "STRING"},
        "explanation": {"type": "STRING"},
        "assumptions": {"type": "ARRAY", "items": {"type": "STRING"}},
    },
    "required": ["sql", "explanation", "assumptions"],
}


async def generate_sql_draft(question: str, workspace_context: dict) -> dict:
    """Ask Gemini for a read-only SQL draft using only supplied workspace metadata."""
    settings = get_settings()
    if not settings.gemini_api_key:
        raise RuntimeError("Gemini is not configured. Add GEMINI_API_KEY to your backend .env file.")

    prompt = f"""
You are the SQL-drafting component of InsightFlow AI.
Create one PostgreSQL SELECT query that answers the user's question using ONLY the
tables and columns in the workspace context below.

Rules:
- Return a single read-only SELECT statement. A WITH clause is allowed only when
  the final statement is SELECT.
- Never produce INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, TRUNCATE, or other writes.
- Use exact physical table and column names from the context.
- CSV-imported columns may physically be TEXT even when their inferred logical type
  is numeric/date. Use guarded PostgreSQL casts only when needed; do not assume
  malformed values are valid.
- Do not invent tables, columns, metrics, or relationships.
- If the question cannot be answered from the supplied context, return an empty
  SQL string and explain what information is missing.
- Do not execute the SQL and do not claim that it has been validated.

WORKSPACE CONTEXT:
{json.dumps(workspace_context, ensure_ascii=False, default=str)}

USER QUESTION:
{question}
"""
    client = genai.Client(api_key=settings.gemini_api_key)
    try:
        response = await client.aio.models.generate_content(
            model=settings.gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=SQL_RESPONSE_SCHEMA,
                temperature=0.1,
            ),
        )
        if not response.text:
            raise RuntimeError("Gemini returned an empty response.")
        payload = json.loads(response.text)
        sql = payload.get("sql", "").strip()
        return {
            "sql": sql,
            "explanation": payload.get("explanation", ""),
            "assumptions": payload.get("assumptions", []),
            "model": settings.gemini_model,
            "status": "draft",
            "execution_enabled": False,
        }
    finally:
        await client.aio.aclose()
