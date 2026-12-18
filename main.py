from fastapi import FastAPI, HTTPException
import psycopg2
from pydantic import BaseModel

app = FastAPI()
connection = psycopg2.connect(
    host='localhost',
    port='5432',
    database='postgres',
    user='postgres',
    password='prissha05'
)

class Student(BaseModel):
    id: int
    name: str
    course: str

# Get All Students
@app.get('/students')
def get_all_students():
    cursor = connection.cursor()
    cursor.execute("SELECT * FROM students")
    rows = cursor.fetchall()
    print(rows) 
    result = []

    for row in rows:
        result.append({
            'id': row[0],
            'name': row[1],
            'course': row[2],
            })
    cursor.close()    
    return result
    

#Get single student
@app.get('/students/{id}')
def get_single_student(id):
  try:  
        cursor = connection.cursor()
        cursor.execute("SELECT * FROM students WHERE id = %s", (id,))
        row = cursor.fetchone()
        cursor.close()
        return {
            'id': row[0],
            'name': row[1],
            'course': row[2]
        }
  except:
        cursor.close()
        raise HTTPException(status_code=404, detail='ID not found')

# Create Student Record
@app.post('/students')
def create_student_record(student: Student):
   
    try:
        cursor = connection.cursor()
        cursor.execute(
            "INSERT INTO students (id, name, course) VALUES (%s, %s, %s)",
            (student.id, student.name, student.course)
        )
        connection.commit()
        cursor.close()
        raise HTTPException(status_code=201, detail='Student record created successfully!')
    except psycopg2.IntegrityError:
        connection.rollback()
        cursor.close()
        raise HTTPException(status_code=400, detail='Student ID already exists!')

#Update Student Record
@app.put('/students/{id}')
def update_student_record(id: int, student: Student):
  try:  
    cursor = connection.cursor()
    cursor.execute("UPDATE students SET id = %s, name = %s, course = %s WHERE id = %s", (student.id, student.name, student.course, id))
    if cursor.rowcount == 0:
        cursor.close()
        raise HTTPException(status_code=404, detail='Student ID not found!')
    connection.commit()
    cursor.close()
    raise HTTPException(status_code=200, detail='Student record updated successfully!')
  except psycopg2.IntegrityError:
    connection.rollback()
    cursor.close()
    raise HTTPException(status_code=400, detail='New ID already exists!')