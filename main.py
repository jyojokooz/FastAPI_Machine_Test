from __future__ import annotations
from datetime import datetime, date
from typing import List, Optional
from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, Integer, String, Float, Date, func
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from passlib.context import CryptContext
from jose import JWTError, jwt

# --- Configurations ---
SQLALCHEMY_DATABASE_URL = "sqlite:///./expenses.db"
SECRET_KEY = "supersecretkey"  
ALGORITHM = "HS256"

# --- Database Setup ---
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# --- Security Setup ---
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

app = FastAPI(title="Expense Management API")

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
    category = Column(String)
    date_recorded = Column(Date, default=date.today)

class Salary(Base):
    __tablename__ = "salary"
    id = Column(Integer, primary_key=True)
    total_salary = Column(Float)

Base.metadata.create_all(bind=engine)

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
        from_attributes = True  # Pydantic V2 compliant

# --- Helpers ---
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    return pwd_context.hash(password)

async def get_current_user(db: Session = Depends(get_db), token: str = Depends(oauth2_scheme)):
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
    user = db.query(User).filter(User.username == username).first()
    if user is None:
        raise credentials_exception
    return user

# --- API Endpoints ---

# Land page to prevent standard 404 errors
@app.get("/")
def read_root():
    return {
        "message": "Welcome to the Expense Management API!",
        "documentation": "Go to http://127.0.0 to interact with and test the APIs."
    }

# Registration endpoint to create a user account for authentication testing
@app.post("/register/", status_code=status.HTTP_201_CREATED)
def register_user(user: UserCreate, db: Session = Depends(get_db)):
    existing_user = db.query(User).filter(User.username == user.username).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Username already registered")
    
    hashed_pw = get_password_hash(user.password)
    new_user = User(username=user.username, hashed_password=hashed_pw)
    db.add(new_user)
    db.commit()
    return {"message": "User created successfully. Go to /docs to log in!"}

# 1.2 Auth Token Endpoint
@app.post("/token")
def login_for_access_token(db: Session = Depends(get_db), form_data: OAuth2PasswordRequestForm = Depends()):
    user = db.query(User).filter(User.username == form_data.username).first()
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
def create_expense(expense: ExpenseCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    db_expense = Expense(
        name=expense.name, 
        amount=expense.amount, 
        category=expense.category,
        date_recorded=expense.date if expense.date else date.today()
    )
    db.add(db_expense)
    db.commit()
    db.refresh(db_expense)
    return db_expense

# 1.3 Get Expenses API (Protected)
@app.get("/expenses/", response_model=List[ExpenseResponse])
def read_expenses(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return db.query(Expense).all()

# 1.4 Filter Expenses by Month API
@app.get("/expenses/month/{year}/{month}/", response_model=List[ExpenseResponse])
def filter_expenses_by_month(year: int, month: int, db: Session = Depends(get_db)):
    results = db.query(Expense).filter(
        func.extract('year', Expense.date_recorded) == year,
        func.extract('month', Expense.date_recorded) == month
    ).all()
    return results

# 1.5 Total Expense, Total Salary, and Remaining Amount API
@app.get("/totals/")
def get_totals(db: Session = Depends(get_db)):
    total_expense_result = db.query(func.sum(Expense.amount)).scalar()
    total_expense = total_expense_result if total_expense_result else 0.0

    salary_record = db.query(Salary).first()
    total_salary = salary_record.total_salary if salary_record else 0.0
    remaining_amount = total_salary - total_expense

    return {
        "total_expense": total_expense,
        "total_salary": total_salary,
        "remaining_amount": remaining_amount
    }
