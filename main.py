import os
from pathlib import Path
from typing import Optional

import psycopg2
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

load_dotenv(Path(__file__).resolve().parent / ".env")

app = FastAPI(title="Student Management System API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_connection():
    """Create and return a PostgreSQL connection from environment settings."""
    connect_timeout = max(1, int(os.getenv("DB_CONNECT_TIMEOUT", "10")))
    database_url = os.getenv("DATABASE_URL", "").strip()
    if database_url:
        return psycopg2.connect(database_url, connect_timeout=connect_timeout)

    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost").strip() or "localhost",
        port=os.getenv("DB_PORT", "5432").strip() or "5432",
        database=os.getenv("DB_NAME", "postgres").strip() or "postgres",
        user=os.getenv("DB_USER", "postgres").strip() or "postgres",
        password=os.getenv("DB_PASSWORD", ""),
        connect_timeout=connect_timeout,
    )


def ensure_students_table():
    connection = get_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS students (
                    id INTEGER PRIMARY KEY,
                    name VARCHAR(255),
                    course VARCHAR(255)
                )
                """
            )
        connection.commit()
    finally:
        connection.close()


ensure_students_table()


class StudentCreate(BaseModel):
    id: int
    name: str
    course: str


class StudentUpdate(BaseModel):
    id: Optional[int] = None
    name: Optional[str] = None
    course: Optional[str] = None


def row_to_student(row):
    return {
        "id": row[0],
        "name": row[1],
        "course": row[2],
    }


@app.get("/")
def root():
    return {"message": "Student Management System API is running"}


# Get All Students
@app.get("/students")
def get_all_students():
    connection = None
    try:
        connection = get_connection()
        with connection.cursor() as cursor:
            cursor.execute("SELECT id, name, course FROM students ORDER BY id")
            rows = cursor.fetchall()
        return [row_to_student(row) for row in rows]
    except psycopg2.Error as exc:
        if connection:
            connection.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {exc}")
    finally:
        if connection:
            connection.close()


# Get Single Student
@app.get("/students/{id}")
def get_single_student(id: int):
    connection = None
    try:
        connection = get_connection()
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, name, course FROM students WHERE id = %s", (id,)
            )
            row = cursor.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Student ID not found!")
        return row_to_student(row)
    except HTTPException:
        raise
    except psycopg2.Error as exc:
        if connection:
            connection.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {exc}")
    finally:
        if connection:
            connection.close()


# Create Student Record
@app.post("/students")
def create_student_record(student: StudentCreate):
    name = student.name.strip()
    course = student.course.strip()
    if not name or not course:
        raise HTTPException(
            status_code=400, detail="Name and course cannot be empty!"
        )

    connection = None
    try:
        connection = get_connection()
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO students (id, name, course) VALUES (%s, %s, %s) RETURNING id, name, course",
                (student.id, name, course),
            )
            row = cursor.fetchone()
        connection.commit()
        return JSONResponse(
            status_code=201,
            content={
                "detail": "Student record created successfully!",
                "student": row_to_student(row),
            },
        )
    except psycopg2.errors.UniqueViolation:
        if connection:
            connection.rollback()
        raise HTTPException(status_code=400, detail="Student ID already exists!")
    except psycopg2.IntegrityError:
        if connection:
            connection.rollback()
        raise HTTPException(status_code=400, detail="Invalid student data!")
    except psycopg2.Error as exc:
        if connection:
            connection.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {exc}")
    finally:
        if connection:
            connection.close()


# Update Student Record
@app.put("/students/{id}")
def update_student_record(id: int, student: StudentUpdate):
    if student.name is None or student.course is None:
        raise HTTPException(
            status_code=400, detail="Name and course are required for update!"
        )

    updated_id = student.id if student.id is not None else id
    updated_name = student.name.strip()
    updated_course = student.course.strip()
    if not updated_name or not updated_course:
        raise HTTPException(
            status_code=400, detail="Name and course cannot be empty!"
        )

    connection = None
    try:
        connection = get_connection()
        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE students SET id = %s, name = %s, course = %s WHERE id = %s RETURNING id, name, course",
                (updated_id, updated_name, updated_course, id),
            )
            row = cursor.fetchone()
        if row is None:
            connection.rollback()
            raise HTTPException(status_code=404, detail="Student ID not found!")
        connection.commit()
        return JSONResponse(
            status_code=200,
            content={
                "detail": "Student record updated successfully!",
                "student": row_to_student(row),
            },
        )
    except HTTPException:
        raise
    except psycopg2.errors.UniqueViolation:
        if connection:
            connection.rollback()
        raise HTTPException(status_code=400, detail="New ID already exists!")
    except psycopg2.IntegrityError:
        if connection:
            connection.rollback()
        raise HTTPException(status_code=400, detail="Invalid student data!")
    except psycopg2.Error as exc:
        if connection:
            connection.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {exc}")
    finally:
        if connection:
            connection.close()


# Partial Update Student Record
@app.patch("/students/{id}")
def partial_update_student_record(id: int, student: StudentUpdate):
    connection = None
    try:
        connection = get_connection()
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, name, course FROM students WHERE id = %s", (id,)
            )
            existing = cursor.fetchone()
            if existing is None:
                raise HTTPException(status_code=404, detail="Student ID not found!")

            updated_id = student.id if student.id is not None else existing[0]
            updated_name = (
                student.name.strip() if student.name is not None else existing[1]
            )
            updated_course = (
                student.course.strip()
                if student.course is not None
                else existing[2]
            )
            if not updated_name or not updated_course:
                raise HTTPException(
                    status_code=400, detail="Name and course cannot be empty!"
                )

            cursor.execute(
                "UPDATE students SET id = %s, name = %s, course = %s WHERE id = %s RETURNING id, name, course",
                (updated_id, updated_name, updated_course, id),
            )
            row = cursor.fetchone()
        connection.commit()
        return JSONResponse(
            status_code=200,
            content={
                "detail": "Student record partially updated successfully!",
                "student": row_to_student(row),
            },
        )
    except HTTPException:
        raise
    except psycopg2.errors.UniqueViolation:
        if connection:
            connection.rollback()
        raise HTTPException(status_code=400, detail="New ID already exists!")
    except psycopg2.IntegrityError:
        if connection:
            connection.rollback()
        raise HTTPException(status_code=400, detail="Invalid student data!")
    except psycopg2.Error as exc:
        if connection:
            connection.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {exc}")
    finally:
        if connection:
            connection.close()


# Delete Student Record
@app.delete("/students/{id}")
def delete_student_record(id: int):
    connection = None
    try:
        connection = get_connection()
        with connection.cursor() as cursor:
            cursor.execute("DELETE FROM students WHERE id = %s", (id,))
            deleted_count = cursor.rowcount
        if deleted_count == 0:
            connection.rollback()
            raise HTTPException(status_code=404, detail="Student ID not found!")
        connection.commit()
        return JSONResponse(
            status_code=200,
            content={"detail": "Student record deleted successfully!"},
        )
    except HTTPException:
        raise
    except psycopg2.Error as exc:
        if connection:
            connection.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {exc}")
    finally:
        if connection:
            connection.close()
