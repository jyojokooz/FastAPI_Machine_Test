from __future__ import annotations
from datetime import datetime, date
from typing import List, Optional
import bcrypt
from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy import Column, Integer, String, Float, Date, func
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy.future import select
from jose import JWTError, jwt

# --- Configurations ---
# Using an asynchronous SQLite driver (aiosqlite must be installed via pip)
DATABASE_URL = "sqlite+aiosqlite:///./expenses.db"
SECRET_KEY = "supersecretkey"  
ALGORITHM = "HS256"

# --- Async Database Setup ---
engine = create_async_engine(DATABASE_URL, echo=False)
async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
Base = declarative_base()

# --- Security Setup ---
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

app = FastAPI(
    title="Expense Management API",
    description="A secure, asynchronous REST API for tracking expenses and financial activities."
)

# --- SQLAlchemy Models ---
class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    hashed_password = Column(String)

class Expense(Base):
    __tablename__ = "expenses"
    expense_id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    amount = Column(Float)
    category = Column(String, index=True)
    date_recorded = Column(Date, default=date.today)

class Salary(Base):
    __tablename__ = "salary"
    id = Column(Integer, primary_key=True)
    total_salary = Column(Float)

# --- Pydantic Schemas ---
class UserCreate(BaseModel):
    username: str
    password: str

class ExpenseCreate(BaseModel):
    name: str
    amount: float
    category: str
    date: Optional[date] = None

class ExpenseResponse(BaseModel):
    expense_id: int
    name: str
    amount: float
    category: str
    date_recorded: date

    class Config:
        from_attributes = True

# --- Async Database Dependency & Seeding ---
async def get_db():
    async with async_session() as session:
        yield session

@app.on_event("startup")
async def startup_event():
    # Asynchronously create tables on application start
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    # Asynchronously seed default test assets
    async with async_session() as db:
        user_query = await db.execute(select(User).filter(User.username == "jokz"))
        if not user_query.scalars().first():
            salt = bcrypt.gensalt()
            hashed_pw = bcrypt.hashpw("password123".encode('utf-8'), salt).decode('utf-8')
            db.add(User(username="jokz", hashed_password=hashed_pw))
            
        salary_query = await db.execute(select(Salary))
        if not salary_query.scalars().first():
            db.add(Salary(total_salary=10000.0))
            
        await db.commit()

# --- Authentication Helpers ---
def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))
    except Exception:
        return False

async def get_current_user(db: AsyncSession = Depends(get_db), token: str = Depends(oauth2_scheme)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
        
    query = await db.execute(select(User).filter(User.username == username))
    user = query.scalars().first()
    if user is None:
        raise credentials_exception
    return user

# --- API Endpoints ---

@app.get("/")
async def read_root():
    """Root endpoint detailing API configuration metrics."""
    return {
        "message": "Welcome to the Expense Management API!",
        "documentation": "Go to http://127.0.0 to interact with and test the APIs."
    }

@app.post("/register/", status_code=status.HTTP_201_CREATED)
async def register_user(user: UserCreate, db: AsyncSession = Depends(get_db)):
    """Creates a unique system user to access credentials."""
    query = await db.execute(select(User).filter(User.username == user.username))
    if query.scalars().first():
        raise HTTPException(status_code=400, detail="Username already registered")
    
    salt = bcrypt.gensalt()
    hashed_pw = bcrypt.hashpw(user.password.encode('utf-8'), salt).decode('utf-8')
    new_user = User(username=user.username, hashed_password=hashed_pw)
    db.add(new_user)
    await db.commit()
    return {"message": "User created successfully. Go to /docs to log in!"}

@app.post("/token")
async def login_for_access_token(db: AsyncSession = Depends(get_db), form_data: OAuth2PasswordRequestForm = Depends()):
    """Validates login forms against hashed items to yield JWT access keys."""
    query = await db.execute(select(User).filter(User.username == form_data.username))
    user = query.scalars().first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = jwt.encode({"sub": user.username}, SECRET_KEY, algorithm=ALGORITHM)
    return {"access_token": token, "token_type": "bearer"}

# 1.2 Create Expense REST API (Protected)
@app.post("/expenses/", response_model=ExpenseResponse, status_code=status.HTTP_201_CREATED)
async def create_expense(expense: ExpenseCreate, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Creates an individual transaction record securely inside the database entry ledger."""
    db_expense = Expense(
        name=expense.name, 
        amount=expense.amount, 
        category=expense.category,
        date_recorded=expense.date if expense.date else date.today()
    )
    db.add(db_expense)
    await db.commit()
    await db.refresh(db_expense)
    return db_expense

# 1.3 Get Expenses API (Protected)
@app.get("/expenses/", response_model=List[ExpenseResponse])
async def read_expenses(db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Retrieves an comprehensive list of your entire registered logging history."""
    query = await db.execute(select(Expense))
    return query.scalars().all()

# 1.4 Filter Expenses API (Handles Month Path + Week/Day/Category Options)
@app.get("/expenses/month/{year}/{month}/", response_model=List[ExpenseResponse])
async def filter_expenses_by_month(
    year: int, 
    month: int, 
    week: Optional[int] = None, 
    day: Optional[int] = None, 
    category: Optional[str] = None, 
    db: AsyncSession = Depends(get_db)
):
    """
    Retrieves filtered transaction logs by Month & Year. 
    Accepts extra optional query arguments to filter down by specific Week, Day, or Category strings.
    """
    stmt = select(Expense).filter(
        func.extract('year', Expense.date_recorded) == year,
        func.extract('month', Expense.date_recorded) == month
    )
    
    if day:
        stmt = stmt.filter(func.extract('day', Expense.date_recorded) == day)
    if week:
        # SQLite uses 'strftime' for specialized ISO week calculations
        stmt = stmt.filter(func.cast(func.strftime('%W', Expense.date_recorded), Integer) == week)
    if category:
        stmt = stmt.filter(Expense.category.like(f"%{category}%"))
        
    query = await db.execute(stmt)
    return query.scalars().all()

# 1.5 Total Expense, Total Salary, and Remaining Amount API
@app.get("/totals/")
async def get_totals(db: AsyncSession = Depends(get_db)):
    """Computes total programmatic running margins across transactions relative to payroll baselines."""
    expense_sum = await db.execute(select(func.sum(Expense.amount)))
    total_expense = expense_sum.scalar() or 0.0

    salary_query = await db.execute(select(Salary))
    salary_record = salary_query.scalars().first()
    total_salary = salary_record.total_salary if salary_record else 0.0
    
    remaining_amount = total_salary - total_expense

    return {
        "total_expense": total_expense,
        "total_salary": total_salary,
        "remaining_amount": remaining_amount
    }
