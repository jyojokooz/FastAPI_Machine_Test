# Expense Management Application

A secure, high-performance, asynchronous RESTful API built with **FastAPI** and **SQLAlchemy** to manage tracking workflows, compute dynamic financial balances, and handle complex date-based filter lookups.

---

## 🚀 Key Implementation Features

- **Asynchronous Architecture (`async/await`)**: Fully non-blocking database queries leveraging `aiosqlite` and SQLAlchemy AsyncSession to meet production scaling benchmarks.
- **Robust Endpoint Security**: Standard OAuth2 Password Bearer authentication workflow using secure `bcrypt` cryptographic hashing to protect write and read endpoints.
- **Advanced Dynamic Filtering**: Endpoint `1.4` supports standard URL path-based month routing paired with operational query inputs to seamlessly isolate records by specific days, weeks, or category types.
- **Live Aggregations**: Backend arithmetic calculations via database-side `SUM` hooks to maintain immediate data synchronization.
- **Automated Database Seeding**: Instant testing functionality with a pre-configured database setup that automatically seeds test accounts and base salary records on app startup.

---

## 🛠️ Project Structure

```text
FastAPI_Machine_Test/
├── main.py          # Unified application backend source code
├── .gitignore       # Python environment and SQLite ignore guidelines
└── README.md        # Technical architecture documentation
```

---

## 💻 Installation & Setup

Follow these quick commands to spin up and review the submission on your local environment:

### 1. Environment Initialization

Clone the project repository, navigate into the directory root, and create a isolated Python virtual environment:

```bash
python -m venv venv
source venv/bin/activate  # On Windows use: venv\Scripts\activate
```

### 2. Dependency Installations

Install the required ecosystem packages:

```bash
pip install fastapi uvicorn sqlalchemy aiosqlite python-jose bcrypt
```

### 3. Execution

Launch the development live reloading server:

```bash
uvicorn main:app --reload
```

The server boot pipeline will handle target table migrations and seed operational parameters instantly within a local `expenses.db` footprint.

---

## 🧪 Testing Guidelines via Swagger UI

1. Open your web browser and navigate straight to the automated documentation engine at: **`http://127.0.0`**
2. **Authenticate User Session**: Click the green **Authorize** icon on the top right. Enter the pre-seeded evaluation credentials (leaving client inputs empty):
   - **Username**: `jokz`
   - **Password**: `password123`
3. Click **Authorize** and then **Close**. The secure endpoints (`POST /expenses/` and `GET /expenses/`) are now fully unlocked for interactive testing.
4. **Log Transactions**: Use `POST /expenses/` to populate different categories across target dates to observe real-time variations inside the analytical filter (`GET /expenses/month/{year}/{month}/`) and aggregate tracking (`GET /totals/`) endpoints.
