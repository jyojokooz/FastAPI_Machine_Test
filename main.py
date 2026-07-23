from __future__ import annotations
from datetime import datetime, date
from typing import List, Optional
import bcrypt  # Native implementation without passlib bugs
from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, Integer, String, Float, Date, func
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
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

# --- Helpers for Passlib Replacement ---
def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))
    except Exception:
        return False

def get_password_hash(password: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')

# --- AUTOMATED DATABASE SEEDING ON STARTUP ---
db = SessionLocal()
try:
    user_exists = db.query(User).filter(User.username == "jokz").first()
    if not user_exists:
        # Uses the secure crash-free hash function
        hashed_pw = get_password_hash("password123")
        test_user = User(username="jokz", hashed_password=hashed_pw)
        db.add(test_user)
    
    salary_exists = db.query(Salary).first()
    if not salary_exists:
        default_salary = Salary(total_salary=10000.0)
        db.add(default_salary)
        
    db.commit()
finally:
    db.close()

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

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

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

@app.get("/")
def read_root():
    return {
        "message": "Welcome to the Expense Management API!",
        "documentation": "Go to http://127.0.0 to interact with and test the APIs."
    }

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

@app.get("/expenses/", response_model=List[ExpenseResponse])
def read_expenses(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return db.query(Expense).all()

@app.get("/expenses/month/{year}/{month}/", response_model=List[ExpenseResponse])
def filter_expenses_by_month(year: int, month: int, db: Session = Depends(get_db)):
    results = db.query(Expense).filter(
        func.extract('year', Expense.date_recorded) == year,
        func.extract('month', Expense.date_recorded) == month
    ).all()
    return results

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
