# Project 3: Real-time Group Chat API

A premium, high-performance **WhatsApp/Telegram-style Real-time Group Chat REST API** built with **FastAPI**, **SQLAlchemy 2.0 (using 100% Async/Await)**, and **WebSockets**.

This project implements:
- Async database persistence (supporting both local SQLite development and production PostgreSQL).
- In-memory WebSocket broadcasting with multi-connection safety.
- Dynamic online presence tracking based on active WebSocket subscriptions.
- Advanced message history searching with keyword matching and date-range filters.
- Real-time typing indicators ("user is typing...") and membership join/leave events.
- Secure JWT Bearer authentication.

---

## 🛠️ Tech Stack

- **Framework**: FastAPI (async/await, WebSockets)
- **Database ORM**: SQLAlchemy 2.0 (Async Extension)
- **Database Engines**:
  - **SQLite** via `aiosqlite` (frictionless local development)
  - **PostgreSQL** via `asyncpg` (production ready with GIN full-text index support)
- **Migrations**: Alembic (synchronous CLI migration pipeline)
- **Security**: JWT (`python-jose`) & Password Hashing (`passlib[bcrypt]`)
- **Validation**: Pydantic v2

---

## 📁 Folder Structure

```
chat_api/
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── database.py
│   ├── models/
│   │   ├── __init__.py
│   │   ├── user.py
│   │   ├── group.py
│   │   ├── group_member.py
│   │   └── message.py
│   ├── schemas/
│   │   ├── __init__.py
│   │   ├── user.py
│   │   ├── group.py
│   │   ├── message.py
│   │   └── ws.py
│   ├── routers/
│   │   ├── __init__.py
│   │   ├── auth.py
│   │   ├── groups.py
│   │   ├── messages.py
│   │   └── ws.py
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── security.py
│   │   ├── dependencies.py
│   │   └── connection_manager.py
├── alembic/
├── alembic.ini
├── requirements.txt
├── .env.example
├── .env
└── README.md
```

---

## 🚀 Getting Started

### 1. Installation

Clone this project folder and install the required dependencies:

```bash
pip install -r requirements.txt
```

### 2. Configure Environment

Create a `.env` file in the root directory (or modify the pre-loaded one):

```env
DATABASE_URL=sqlite:///./chat_api.db
SECRET_KEY=9a7c36e4f3da2b8c9d0e1f7a4b6c8d2e0f1a3b5c7d9e2f4a6b8c0d2e4f6a8b0c
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

> 💡 **PostgreSQL Note**: If you set `DATABASE_URL` to a PostgreSQL engine (e.g. `postgresql://user:password@localhost:5432/chat_api`), the database layer will automatically upgrade itself to use the non-blocking `asyncpg` driver (`postgresql+asyncpg://...`) and compile GIN full-text indexes for search!

### 3. Database Migrations

Initialize database migrations using **Alembic**:

```bash
# Generate the initial migration revision
alembic revision --autogenerate -m "Initial schema setup"

# Apply migrations to create database tables
alembic upgrade head
```

### 4. Running the Server

Start the development server using `uvicorn`:

```bash
uvicorn app.main:app --reload
```

The API documentation will be available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

---

## 🧪 Testing WebSockets using `wscat`

WebSockets are extremely easy to test using the standard `wscat` command-line utility.

### 1. Install `wscat`

Requires Node.js:
```bash
npm install -g wscat
```

### 2. Test Connection

First, obtain a JWT access token by registering a user and calling the `/auth/login` endpoint.

Connect to the group chat WebSocket by supplying the Group UUID and your JWT token in the query params:

```bash
wscat -c "ws://localhost:8000/ws/groups/{group_id}?token={jwt_token}"
```

### 3. Real-Time Interactions (JSON Frames)

Once connected, you can send various events by typing JSON frames directly into your terminal.

#### Send a Message
```json
{
  "type": "message",
  "content": "Hello everyone!"
}
```
*Broadcast received by all subscribers:*
```json
{
  "type": "message",
  "id": "5f1b1c20-a6e5-4fbb-8d6a-8b1e10deab2c",
  "sender_id": "aa123b45-1234-5678-abcd-ef0123456789",
  "sender_username": "alice",
  "content": "Hello everyone!",
  "created_at": "2026-05-27T12:30:00Z"
}
```

#### Trigger a Typing Indicator
Send `is_typing: true` when starting to type, and `is_typing: false` when stopping:
```json
{
  "type": "typing",
  "is_typing": true
}
```
*Broadcast received by all other subscribers:*
```json
{
  "type": "typing",
  "username": "alice",
  "is_typing": true
}
```

#### Member Presence Notifications
When a user connects, all active subscribers receive:
```json
{
  "type": "user_joined",
  "username": "alice",
  "timestamp": "2026-05-27T12:30:00Z"
}
```
When a user disconnects, all active subscribers receive:
```json
{
  "type": "user_left",
  "username": "alice"
}
```

---

## 🛡️ REST API Endpoint Summary

### Auth
- `POST /auth/register` - Create a new user profile.
- `POST /auth/login` - Authenticate credentials and get JWT token.
- `GET /auth/me` - Fetch profile details of current authenticated user.

### Groups (prefix: `/groups`)
- `POST /groups` - Create a group (creator joins automatically).
- `GET /groups` - List all groups the current user is a member of.
- `GET /groups/{id}` - Show group details, including complete list of members and their **dynamic online presence status** (online/offline).
- `POST /groups/{id}/join` - Join an existing open group.
- `DELETE /groups/{id}/leave` - Leave a group.

### Messages (prefix: `/groups/{group_id}/messages`)
- `GET /groups/{group_id}/messages` - Fetch recent group history. Supports time-based cursor pagination (`before` ISO timestamp), `limit` constraint, and fast text matching (`search`).
- `POST /groups/{group_id}/messages/search` - Advanced history search by `keyword`, `date_from`, and `date_to`.
- `DELETE /groups/{group_id}/messages/{message_id}` - Soft-delete a message (only sender is authorized).
