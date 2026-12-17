import json
import os
from datetime import datetime

import pg8000.native

VALID_PRIORITIES = {"low", "medium", "high"}
VALID_STATUSES = {"todo", "in-progress", "done"}

_TABLE_READY = False


def get_connection():
    return pg8000.native.Connection(
        host=os.environ["PG_HOST"],
        port=int(os.environ.get("PG_PORT", 5432)),
        database=os.environ.get("PG_DATABASE", "tasktracker"),
        user=os.environ["PG_USER"],
        password=os.environ["PG_PASSWORD"],
        timeout=5,
    )


def ensure_table(conn):
    global _TABLE_READY
    if _TABLE_READY:
        return
    conn.run("""
        CREATE TABLE IF NOT EXISTS tasks (
            id SERIAL PRIMARY KEY,
            title TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            priority TEXT NOT NULL DEFAULT 'medium',
            status TEXT NOT NULL DEFAULT 'todo',
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    _TABLE_READY = True


def parse_body(event):
    raw = event.get("body")
    if not raw:
        return {}
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object")
    return data


def extract_task_id(path):
    parts = path.split("/")
    if len(parts) == 3 and parts[0] == "" and parts[1] == "tasks" and parts[2]:
        return parts[2]
    return None


def lambda_handler(event, context):
    method = event.get("requestContext", {}).get("http", {}).get("method", "GET")
    path = event.get("rawPath", "/")

    print(f"Request: {method} {path}")

    # Handle CORS preflight
    if method == "OPTIONS":
        return {
            "statusCode": 200,
            "headers": {
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Methods": "GET,POST,PUT,DELETE,OPTIONS",
                "Access-Control-Allow-Headers": "Content-Type",
            },
            "body": "",
        }

    conn = None
    try:
        conn = get_connection()
        ensure_table(conn)

        if method == "GET" and path == "/tasks":
            return get_tasks(conn)

        if method == "POST" and path == "/tasks":
            try:
                body = parse_body(event)
            except (json.JSONDecodeError, ValueError):
                return response(400, {"error": "Invalid JSON body"})
            return create_task(conn, body)

        task_id = extract_task_id(path)
        if method == "PUT" and task_id is not None:
            try:
                body = parse_body(event)
            except (json.JSONDecodeError, ValueError):
                return response(400, {"error": "Invalid JSON body"})
            return update_task(conn, task_id, body)

        if method == "DELETE" and task_id is not None:
            return delete_task(conn, task_id)

        return response(404, {"error": f"Route not found: {method} {path}"})

    except Exception as e:
        print(f"Error: {e}")
        return response(500, {"error": "Internal server error"})
    finally:
        if conn is not None:
            conn.close()


def get_tasks(conn):
    rows = conn.run(
        "SELECT id, title, description, priority, status, created_at FROM tasks ORDER BY id"
    )
    tasks = [row_to_task(row) for row in rows]
    return response(200, {"tasks": tasks})


def create_task(conn, body):
    raw_title = body.get("title")
    if not isinstance(raw_title, str) or not raw_title.strip():
        return response(400, {"error": "title is required"})
    title = raw_title.strip()

    description = body.get("description", "")
    if not isinstance(description, str):
        return response(400, {"error": "description must be a string"})

    priority = body.get("priority", "medium")
    if priority not in VALID_PRIORITIES:
        return response(400, {"error": "priority must be one of: low, medium, high"})

    rows = conn.run(
        """
        INSERT INTO tasks (title, description, priority, status)
        VALUES (:title, :description, :priority, 'todo')
        RETURNING id, title, description, priority, status, created_at
        """,
        title=title,
        description=description,
        priority=priority,
    )
    return response(201, {"task": row_to_task(rows[0])})


def update_task(conn, task_id, body):
    allowed = {"title", "description", "priority", "status"}
    updates = {k: v for k, v in body.items() if k in allowed}
    if not updates:
        return response(400, {"error": "No valid fields to update"})

    if "title" in updates:
        if not isinstance(updates["title"], str) or not updates["title"].strip():
            return response(400, {"error": "title must be a non-empty string"})
        updates["title"] = updates["title"].strip()

    if "description" in updates and not isinstance(updates["description"], str):
        return response(400, {"error": "description must be a string"})

    if "priority" in updates and updates["priority"] not in VALID_PRIORITIES:
        return response(400, {"error": "priority must be one of: low, medium, high"})

    if "status" in updates and updates["status"] not in VALID_STATUSES:
        return response(400, {"error": "status must be one of: todo, in-progress, done"})

    try:
        task_id_int = int(task_id)
    except ValueError:
        return response(404, {"error": "Task not found"})

    set_clause = ", ".join(f"{col} = :{col}" for col in updates)
    rows = conn.run(
        f"UPDATE tasks SET {set_clause} WHERE id = :id RETURNING id",
        id=task_id_int,
        **updates,
    )
    if not rows:
        return response(404, {"error": "Task not found"})
    return response(200, {"updated": task_id})


def delete_task(conn, task_id):
    try:
        task_id_int = int(task_id)
    except ValueError:
        return response(404, {"error": "Task not found"})

    rows = conn.run("DELETE FROM tasks WHERE id = :id RETURNING id", id=task_id_int)
    if not rows:
        return response(404, {"error": "Task not found"})
    return response(200, {"deleted": task_id})


def row_to_task(row):
    task_id, title, description, priority, status, created_at = row
    return {
        "id": str(task_id),
        "title": title,
        "description": description,
        "priority": priority,
        "status": status,
        "created_at": created_at.isoformat() if isinstance(created_at, datetime) else created_at,
    }


def response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
        },
        "body": json.dumps(body),
    }
